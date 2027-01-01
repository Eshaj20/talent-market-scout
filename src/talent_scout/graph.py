import atexit
import json
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from typing import Any, Literal

import requests
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send, interrupt

from talent_scout.analysis import build_insights, compute_metrics, deduplicate_postings
from talent_scout.config import get_settings
from talent_scout.models import (
    BatchAnalysis,
    ClarityAssessment,
    HiringOutlook,
    HiringRequest,
    MarketBrief,
    MarketMetrics,
    NarrativeDraft,
    Recommendations,
    RunNotes,
    SalaryBand,
    SearchPlan,
)
from talent_scout.render import brief_to_markdown
from talent_scout.state import ScoutState
from talent_scout.tools import JobsAPIError, search_jobs, tool_result_to_postings

_CHECKPOINTER: Any | None = None
_POSTGRES_CONTEXT: Any | None = None


def _close_postgres_context() -> None:
    if _POSTGRES_CONTEXT is not None:
        try:
            _POSTGRES_CONTEXT.__exit__(None, None, None)
        except Exception:
            pass


atexit.register(_close_postgres_context)


def _model() -> ChatGoogleGenerativeAI:
    settings = get_settings()
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is required. Copy .env.example to .env and add a key.")
    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.gemini_api_key,
        max_retries=settings.gemini_max_retries,
    )


def _request_context(state: ScoutState) -> str:
    request = HiringRequest.model_validate(state["request"])
    history = state.get("clarification_history", [])
    return json.dumps(
        {"request": request.model_dump(), "clarifications": history},
        ensure_ascii=False,
    )


def assess_request(state: ScoutState) -> dict[str, Any]:
    rounds = state.get("clarification_rounds", 0)
    if rounds >= 2:
        return {
            "clarification_questions": [],
            "clarity_rationale": "Proceeding after two clarification rounds with documented assumptions.",
        }
    try:
        assessor = _model().with_structured_output(ClarityAssessment, method="json_schema")
        result = assessor.invoke(
            [
            SystemMessage(
                content=(
                    "Decide whether a talent-market request is specific enough to search. Role family and "
                    "geography must be unambiguous. Seniority, work arrangement, and currency are optional; "
                    "ask only when their absence materially changes the search. Return at most three short, "
                    "targeted questions. If prior answers are vague, ask one sharper follow-up."
                )
            ),
            HumanMessage(content=_request_context(state)),
            ]
        )
    except Exception as exc:
        request = state.get("request", {})
        questions = []
        if len(str(request.get("role", "")).strip()) < 2:
            questions.append("What role or job family should I search for?")
        if len(str(request.get("location", "")).strip()) < 2:
            questions.append("Which city, region, or country should I search?")
        return {
            "clarification_questions": questions[:3],
            "clarity_rationale": f"Clarity model unavailable; used local validation fallback ({exc}).",
        }
    return {
        "clarification_questions": [] if result.is_clear else result.questions,
        "clarity_rationale": result.rationale,
    }


def route_clarity(state: ScoutState) -> Literal["clarify", "plan_search"]:
    return "clarify" if state.get("clarification_questions") else "plan_search"


def clarify(state: ScoutState) -> dict[str, Any]:
    questions = state.get("clarification_questions", [])
    answer = interrupt(
        {
            "kind": "clarification",
            "questions": questions,
            "message": "Please answer these questions so I can target the market search.",
        }
    )
    if isinstance(answer, dict):
        answers = [str(answer.get(question, answer.get(str(index), ""))) for index, question in enumerate(questions)]
    elif isinstance(answer, list):
        answers = [str(value) for value in answer]
    else:
        answers = [str(answer)]
    answers.extend([""] * max(0, len(questions) - len(answers)))
    exchanges = [{"question": question, "answer": answers[index].strip()} for index, question in enumerate(questions)]
    return {
        "clarification_rounds": state.get("clarification_rounds", 0) + 1,
        "clarification_history": state.get("clarification_history", []) + exchanges,
        "clarification_questions": [],
    }


def plan_search(state: ScoutState) -> dict[str, Any]:
    settings = get_settings()
    try:
        planner = _model().with_structured_output(SearchPlan, method="json_schema")
        plan = planner.invoke(
            [
            SystemMessage(
                content=(
                    "Create a conservative job-posting search plan. Produce 2-4 common title variants, "
                    "preserve the requested geography, infer the two-letter Adzuna country code, use a "
                    "30-day window by default, and target enough postings for defensible evidence. Do not "
                    "insert skills into title variants."
                )
            ),
            HumanMessage(content=_request_context(state)),
            ]
        )
    except Exception:
        request = HiringRequest.model_validate(state["request"])
        plan = SearchPlan(
            title_variants=[request.role],
            location=request.location,
            country_code=settings.adzuna_country,
            broadening_notes=["Used a conservative local plan because the planning model was unavailable."],
        )
    if not plan.country_code:
        plan.country_code = settings.adzuna_country
    return {
        "search_plan": plan.model_dump(),
        "search_plan_approved": False,
        "fetch_attempts": 0,
        "postings": [],
        "fetch_warnings": [],
    }


def approve_search_plan(state: ScoutState) -> dict[str, Any]:
    """Pause once so a user can approve or edit the proposed search before paid API calls."""
    plan = SearchPlan.model_validate(state["search_plan"])
    answer = interrupt(
        {
            "kind": "search_plan_approval",
            "message": "Review the proposed search plan before I fetch job postings.",
            "search_plan": plan.model_dump(),
        }
    )
    if isinstance(answer, dict):
        edited = answer.get("search_plan")
        if edited and not answer.get("approved", False):
            try:
                plan = SearchPlan.model_validate(edited)
            except Exception:
                pass
    return {"search_plan": plan.model_dump(), "search_plan_approved": True}


def fetch_postings(state: ScoutState) -> dict[str, Any]:
    plan = SearchPlan.model_validate(state["search_plan"])
    attempts = state.get("fetch_attempts", 0) + 1
    try:
        chooser = _model().bind_tools([search_jobs], tool_choice="required")
        response = chooser.invoke(
            [
            SystemMessage(
                content=(
                    "You gather job-market evidence. Call search_jobs one to four times using the supplied "
                    "plan. Choose the most useful title variants and distribute the target across calls. "
                    "On later attempts, use the broadened plan. Never exceed 50 results per call."
                )
            ),
            HumanMessage(
                content=json.dumps(
                    {
                        "plan": plan.model_dump(),
                        "attempt": attempts,
                        "already_fetched": len(state.get("postings", [])),
                    }
                )
            ),
            ]
        )
    except Exception as exc:
        return {
            "postings": deduplicate_postings(state.get("postings", [])),
            "fetch_attempts": attempts,
            "fetch_warnings": [*state.get("fetch_warnings", []), f"Fetch planner unavailable: {exc}"],
        }
    collected = list(state.get("postings", []))
    warnings = list(state.get("fetch_warnings", []))
    calls = response.tool_calls[: get_settings().max_tool_calls_per_attempt]
    if not calls:
        warnings.append("The model produced no jobs tool call for this attempt.")
    def run_call(call: dict[str, Any]) -> tuple[list[dict[str, Any]], str | None]:
        args = dict(call.get("args", {}))
        args["results_per_page"] = min(int(args.get("results_per_page", 50)), 50)
        args["country"] = str(args.get("country") or plan.country_code).lower()
        args["location"] = str(args.get("location") or plan.location)
        args["max_days_old"] = min(int(args.get("max_days_old", plan.max_days_old)), 90)
        try:
            result = search_jobs.invoke(args)
            return tool_result_to_postings(result), None
        except (
            JobsAPIError,
            ValueError,
            json.JSONDecodeError,
            TimeoutError,
            requests.RequestException,
        ) as exc:
            return [], f"Fetch attempt {attempts}: {exc}"
    # Adzuna requests are independent within one attempt; fetch them concurrently.
    if calls:
        with ThreadPoolExecutor(max_workers=min(len(calls), 4)) as pool:
            futures = [pool.submit(run_call, call) for call in calls]
            for future in as_completed(futures):
                rows, warning = future.result()
                collected.extend(rows)
                if warning:
                    warnings.append(warning)
    return {
        "postings": deduplicate_postings(collected),
        "fetch_attempts": attempts,
        "fetch_warnings": warnings,
    }


def route_after_fetch(state: ScoutState) -> Literal["broaden_search", "prepare_batches"]:
    settings = get_settings()
    too_few = len(state.get("postings", [])) < settings.min_relevant_postings
    retries_remain = state.get("fetch_attempts", 0) <= settings.max_fetch_retries
    return "broaden_search" if too_few and retries_remain else "prepare_batches"


def broaden_search(state: ScoutState) -> dict[str, Any]:
    old = SearchPlan.model_validate(state["search_plan"])
    try:
        replanner = _model().with_structured_output(SearchPlan, method="json_schema")
        broadened = replanner.invoke(
            [
                SystemMessage(
                    content=(
                        "Broaden a job search without changing the intended role. Add adjacent title "
                        "variants, expand the date window or geography slightly, and document each change. "
                        "Do not exceed 90 days or six title variants."
                    )
                ),
                HumanMessage(
                    content=json.dumps(
                        {
                            "request": state["request"],
                            "previous_plan": old.model_dump(),
                            "postings_so_far": len(state.get("postings", [])),
                        }
                    )
                ),
            ]
        )
    except Exception:
        broadened = old.model_copy(deep=True)
        broadened.max_days_old = min(90, max(old.max_days_old + 15, old.max_days_old * 2))
        broadened.broadening_notes.append(f"Expanded date window to {broadened.max_days_old} days.")
    return {"search_plan": broadened.model_dump()}


def prepare_batches(state: ScoutState) -> dict[str, Any]:
    return {}


def dispatch_batches(state: ScoutState) -> list[Send] | Literal["merge_analysis"]:
    analyzed_ids = {str(value) for value in state.get("analyzed_posting_ids", [])}
    postings = [posting for posting in state.get("postings", []) if str(posting.get("id")) not in analyzed_ids]
    if not postings:
        return "merge_analysis"
    size = get_settings().analysis_batch_size
    return [
        Send(
            "analyze_batch",
            {
                "batch": postings[start : start + size],
                "batch_index": start // size,
                "request": state.get("request", {}),
            },
        )
        for start in range(0, len(postings), size)
    ]


def _clean_description(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", value)).strip()[:1200]


def _entry_level_requested(request: dict[str, Any]) -> bool:
    text = f"{request.get('role', '')} {request.get('details', '')}".lower()
    return bool(re.search(r"\b(entry[- ]level|junior|graduate|new grad|early career|associate)\b", text))


def _seniority_conflict(title: str) -> bool:
    return bool(
        re.search(
            r"\b(senior|sr\.?|lead|staff|principal|manager|director|architect|head|vp|chief)\b",
            title.lower(),
        )
    )


def _conflicting_posting_ids(request: dict[str, Any], postings: list[dict[str, Any]]) -> set[str]:
    if not _entry_level_requested(request):
        return set()
    return {
        str(item.get("id"))
        for item in postings
        if _seniority_conflict(str(item.get("title", "")))
    }


def analyze_batch(state: ScoutState) -> dict[str, Any]:
    compact = [
        {
            "id": posting.get("id"),
            "title": posting.get("title"),
            "company": posting.get("company"),
            "location": posting.get("location"),
            "description": _clean_description(str(posting.get("description", ""))),
        }
        for posting in state.get("batch", [])
    ]
    try:
        analyzer = _model().with_structured_output(BatchAnalysis, method="json_schema")
        result = analyzer.invoke(
            [
            SystemMessage(
                content=(
                    "Analyse job ads for the requested role. Mark only genuinely relevant posting IDs. "
                    "Extract concrete skills requested by employers, count each skill at most once per "
                    "posting, merge spelling aliases (for example Postgres/PostgreSQL), and exclude generic "
                    "traits such as communication. Counts must never exceed the relevant posting count. "
                    "Respect the requested seniority; do not mark senior, lead, staff, principal, manager, "
                    "director, architect, head, VP, or chief roles relevant to an entry-level request."
                )
            ),
            HumanMessage(
                content=json.dumps(
                    {
                        "request": state.get("request", {}),
                        "postings": compact,
                    },
                    ensure_ascii=False,
                )
            ),
            ]
        )
    except Exception:
        return {
            "batch_analyses": [
                {
                    "relevant_posting_ids": [str(item["id"]) for item in compact],
                    "skills": [],
                    "caveats": ["Batch model unavailable; postings were retained without skill extraction."],
                }
            ],
            "analyzed_posting_ids": [str(item["id"]) for item in compact],
        }
    valid_ids = {str(item["id"]) for item in compact}
    result.relevant_posting_ids = [value for value in result.relevant_posting_ids if value in valid_ids]
    if _entry_level_requested(state.get("request", {})):
        conflicting_ids = _conflicting_posting_ids(state.get("request", {}), compact)
        result.relevant_posting_ids = [
            value for value in result.relevant_posting_ids if value not in conflicting_ids
        ]
    for skill in result.skills:
        skill.posting_count = min(skill.posting_count, len(result.relevant_posting_ids))
    result.skills = [skill for skill in result.skills if skill.posting_count > 0]
    return {
        "batch_analyses": [result.model_dump()],
        "analyzed_posting_ids": [str(item["id"]) for item in compact],
    }


def merge_analysis(state: ScoutState) -> dict[str, Any]:
    conflicting_ids = _conflicting_posting_ids(state.get("request", {}), state.get("postings", []))
    batches = []
    for batch in state.get("batch_analyses", []):
        filtered = dict(batch)
        filtered["relevant_posting_ids"] = [
            posting_id for posting_id in batch.get("relevant_posting_ids", []) if str(posting_id) not in conflicting_ids
        ]
        batches.append(filtered)
    metrics = compute_metrics(state.get("postings", []), batches)
    return {"metrics": metrics.model_dump()}


def route_after_analysis(state: ScoutState) -> Literal["broaden_search", "write_brief"]:
    """Broaden when the analyzed, relevant sample—not merely raw API rows—is thin."""
    settings = get_settings()
    metrics = state.get("metrics", {})
    relevant = int(metrics.get("relevant_postings", 0))
    retries_remain = state.get("fetch_attempts", 0) <= settings.max_fetch_retries
    return "broaden_search" if relevant < settings.min_relevant_postings and retries_remain else "write_brief"


def _fallback_narrative(request: HiringRequest, metrics: MarketMetrics) -> NarrativeDraft:
    if metrics.relevant_postings < 15:
        outlook = HiringOutlook.HARD_TO_FILL
        reason = "The available posting sample is thin, indicating a niche or geographically constrained market."
    elif metrics.relevant_postings >= 50:
        outlook = HiringOutlook.COMPETITIVE
        reason = "Many active postings indicate that employers are competing for the same profile."
    else:
        outlook = HiringOutlook.FAVOURABLE
        reason = "Demand appears moderate, so a market-aligned offer should attract candidates."
    return NarrativeDraft(
        summary=(
            f"The search found {metrics.relevant_postings} relevant {request.role} postings in "
            f"{request.location}. Evidence quality varies by dimension and is labelled below. "
            "Use the findings directionally when the relevant sample is small."
        ),
        suggested_title=request.role,
        outlook=outlook,
        outlook_reason=reason,
    )


def write_brief(state: ScoutState) -> dict[str, Any]:
    request = HiringRequest.model_validate(state["request"])
    metrics = MarketMetrics.model_validate(state["metrics"])
    try:
        writer = _model().with_structured_output(NarrativeDraft, method="json_schema")
        narrative = writer.invoke(
            [
                SystemMessage(
                    content=(
                        "Write only conclusions supported by the supplied metrics. The summary must be two "
                        "or three sentences. Recommend a conventional, searchable job title. Choose exactly "
                        "one outlook: Favourable, Competitive, or Hard to fill. Do not invent numbers."
                    )
                ),
                HumanMessage(
                    content=json.dumps(
                        {
                            "request": request.model_dump(),
                            "metrics": metrics.model_dump(),
                            "clarifications": state.get("clarification_history", []),
                        },
                        default=str,
                    )
                ),
            ]
        )
    except Exception:
        narrative = _fallback_narrative(request, metrics)
    sentence_count = len(re.findall(r"[^.!?]+[.!?](?:\s|$)", narrative.summary.strip()))
    if sentence_count not in (2, 3):
        narrative.summary = _fallback_narrative(request, metrics).summary

    assumptions = [
        "Posting counts represent ads returned by the configured API, not the entire labour market.",
        "Salary figures use advertised range midpoints and are annualised before aggregation.",
    ]
    if metrics.salary_currency is None:
        assumptions.append("No currency conversion was attempted because comparable salary data was unavailable.")
    if get_settings().job_api_provider == "remotive":
        assumptions.append("Remotive contains remote roles only; findings are not a local-market estimate.")
    if state.get("clarification_rounds", 0) >= 2 and state.get("clarity_rationale"):
        assumptions.append(state["clarity_rationale"])
    salary_basis = (
        f"Middle 50% of {metrics.salary_disclosure_count} disclosed ranges"
        if metrics.salary_disclosure_count
        else "No disclosed salary evidence"
    )
    relevant_ids = {
        posting_id for batch in state.get("batch_analyses", []) for posting_id in batch.get("relevant_posting_ids", [])
    }
    relevant_ids -= _conflicting_posting_ids(state.get("request", {}), state.get("postings", []))
    evidence_postings = [
        {
            "id": str(posting["id"]),
            "title": str(posting.get("title", "Untitled role")),
            "company": str(posting.get("company", "Unknown employer")),
            "url": str(posting["source_url"]),
        }
        for posting in state.get("postings", [])
        if posting.get("id") in relevant_ids and posting.get("source_url")
    ][:25]
    source_urls = [
        posting["source_url"]
        for posting in state.get("postings", [])
        if posting.get("id") in relevant_ids and posting.get("source_url")
    ][:25]
    warnings = list(state.get("fetch_warnings", []))
    currencies = {
        str(posting.get("salary_currency"))
        for posting in state.get("postings", [])
        if posting.get("salary_min") is not None and posting.get("salary_currency")
    }
    if len(currencies) > 1:
        warnings.append(
            f"Multiple currencies found ({', '.join(sorted(currencies))}); "
            "only the dominant currency was aggregated."
        )
    known_periods = {"hour", "day", "week", "month", "year"}
    unknown_periods = {
        str(posting.get("salary_period"))
        for posting in state.get("postings", [])
        if (posting.get("salary_min") is not None or posting.get("salary_max") is not None)
        and str(posting.get("salary_period", "year")).lower() not in known_periods
    }
    if unknown_periods:
        warnings.append(f"Excluded salary postings with unknown periods: {', '.join(sorted(unknown_periods))}.")
    if metrics.relevant_postings < get_settings().min_relevant_postings:
        warnings.append(
            "The relevant sample remained below the target after allowed broadening; findings are directional."
        )
    brief = MarketBrief(
        role=request.role,
        location=request.location,
        generated_at=datetime.now(UTC),
        summary=narrative.summary,
        insights=build_insights(metrics),
        recommendations=Recommendations(
            suggested_title=narrative.suggested_title,
            salary_band=SalaryBand(
                minimum=metrics.salary_p25,
                maximum=metrics.salary_p75,
                currency=metrics.salary_currency,
                period="year",
                basis=salary_basis,
            ),
            lead_skills=[skill.name for skill in metrics.top_skills[:6]],
        ),
        hiring_outlook=narrative.outlook,
        hiring_outlook_reason=narrative.outlook_reason,
        run_notes=RunNotes(
            questions_and_answers=state.get("clarification_history", []),
            fetched_postings=metrics.fetched_postings,
            postings_analysed=metrics.relevant_postings,
            fetch_attempts=state.get("fetch_attempts", 0),
            assumptions=assumptions,
            warnings=warnings,
            source_urls=source_urls,
            evidence_postings=evidence_postings,
        ),
    )
    return {"brief": brief.model_dump(mode="json"), "brief_markdown": brief_to_markdown(brief)}


def build_graph(checkpointer: Any | None = None):
    global _CHECKPOINTER
    builder = StateGraph(ScoutState)
    builder.add_node("assess_request", assess_request)
    builder.add_node("clarify", clarify)
    builder.add_node("plan_search", plan_search)
    builder.add_node("approve_search_plan", approve_search_plan)
    builder.add_node("fetch_postings", fetch_postings)
    builder.add_node("broaden_search", broaden_search)
    builder.add_node("prepare_batches", prepare_batches)
    builder.add_node("analyze_batch", analyze_batch)
    builder.add_node("merge_analysis", merge_analysis)
    builder.add_node("write_brief", write_brief)

    builder.add_edge(START, "assess_request")
    builder.add_conditional_edges("assess_request", route_clarity)
    builder.add_edge("clarify", "assess_request")
    builder.add_edge("plan_search", "approve_search_plan")
    builder.add_edge("approve_search_plan", "fetch_postings")
    builder.add_conditional_edges("fetch_postings", route_after_fetch)
    builder.add_edge("broaden_search", "approve_search_plan")
    builder.add_conditional_edges(
        "prepare_batches",
        dispatch_batches,
        ["analyze_batch", "merge_analysis"],
    )
    builder.add_edge("analyze_batch", "merge_analysis")
    builder.add_conditional_edges("merge_analysis", route_after_analysis)
    builder.add_edge("write_brief", END)
    if checkpointer is None:
        if _CHECKPOINTER is None:
            settings = get_settings()
            if settings.checkpoint_backend == "memory":
                _CHECKPOINTER = InMemorySaver()
            elif settings.checkpoint_backend == "postgres":
                if not settings.checkpoint_postgres_dsn:
                    raise RuntimeError(
                        "CHECKPOINT_BACKEND=postgres requires CHECKPOINT_POSTGRES_DSN. "
                        "Install the production dependencies before deploying."
                    )
                try:
                    from langgraph.checkpoint.postgres import PostgresSaver

                    _POSTGRES_CONTEXT = PostgresSaver.from_conn_string(settings.checkpoint_postgres_dsn)
                    _CHECKPOINTER = _POSTGRES_CONTEXT.__enter__()
                    _CHECKPOINTER.setup()
                except ImportError as exc:
                    raise RuntimeError(
                        "Postgres checkpointing requires the production dependencies. "
                        "Install the 'production' extra."
                    ) from exc
                except Exception as exc:
                    raise RuntimeError(f"Postgres checkpoint setup failed: {exc}") from exc
            else:
                try:
                    connection = sqlite3.connect(settings.checkpoint_db_path, check_same_thread=False)
                    _CHECKPOINTER = SqliteSaver(connection)
                    _CHECKPOINTER.setup()
                except sqlite3.Error:
                    _CHECKPOINTER = InMemorySaver()
        checkpointer = _CHECKPOINTER
    return builder.compile(checkpointer=checkpointer)
