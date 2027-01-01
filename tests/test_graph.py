from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, Send

# 
from talent_scout.graph import (
    _entry_level_requested,
    _seniority_conflict,
    approve_search_plan,
    clarify,
    dispatch_batches,
    route_after_analysis,
    route_after_fetch,
    route_clarity,
)
from talent_scout.state import ScoutState


def test_clarity_conditional_route():
    assert route_clarity({"clarification_questions": ["Which discipline?"]}) == "clarify"
    assert route_clarity({"clarification_questions": []}) == "plan_search"


def test_fetch_route_retries_then_continues(monkeypatch):
    monkeypatch.setenv("MIN_RELEVANT_POSTINGS", "3")
    monkeypatch.setenv("MAX_FETCH_RETRIES", "2")
    from talent_scout.config import get_settings

    get_settings.cache_clear()
    assert route_after_fetch({"postings": [], "fetch_attempts": 1}) == "broaden_search"
    assert route_after_fetch({"postings": [], "fetch_attempts": 3}) == "prepare_batches"
    assert route_after_fetch({"postings": [{}, {}, {}], "fetch_attempts": 1}) == "prepare_batches"
    get_settings.cache_clear()


def test_more_than_200_postings_fan_out_into_batches(monkeypatch):
    monkeypatch.setenv("ANALYSIS_BATCH_SIZE", "100")
    from talent_scout.config import get_settings

    get_settings.cache_clear()


def test_batch_dispatch_skips_postings_already_analyzed(monkeypatch):
    monkeypatch.setenv("ANALYSIS_BATCH_SIZE", "100")
    from talent_scout.config import get_settings

    get_settings.cache_clear()
    sends = dispatch_batches(
        {
            "postings": [{"id": str(i)} for i in range(3)],
            "request": {},
            "analyzed_posting_ids": ["0", "1"],
        }
    )
    assert len(sends) == 1
    assert sends[0].node == "analyze_batch"
    assert [item["id"] for item in sends[0].arg["batch"]] == ["2"]
    get_settings.cache_clear()


def test_analysis_route_broadens_when_relevant_sample_is_thin(monkeypatch):
    monkeypatch.setenv("MIN_RELEVANT_POSTINGS", "20")
    monkeypatch.setenv("MAX_FETCH_RETRIES", "2")
    from talent_scout.config import get_settings

    get_settings.cache_clear()
    assert route_after_analysis({"metrics": {"relevant_postings": 11}, "fetch_attempts": 1}) == "broaden_search"
    assert route_after_analysis({"metrics": {"relevant_postings": 11}, "fetch_attempts": 3}) == "write_brief"
    assert route_after_analysis({"metrics": {"relevant_postings": 25}, "fetch_attempts": 1}) == "write_brief"
    get_settings.cache_clear()
    sends = dispatch_batches(
        {"postings": [{"id": str(i)} for i in range(205)], "request": {}, "analyzed_posting_ids": []}
    )
    assert isinstance(sends, list)
    assert len(sends) == 3
    assert all(isinstance(item, Send) for item in sends)
    get_settings.cache_clear()


def test_clarification_interrupt_resumes_same_thread():
    builder = StateGraph(ScoutState)
    builder.add_node("clarify", clarify)
    builder.add_edge(START, "clarify")
    builder.add_edge("clarify", END)
    graph = builder.compile(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "test-thread"}}
    result = graph.invoke(
        {
            "clarification_questions": ["Which engineering discipline?"],
            "clarification_history": [],
            "clarification_rounds": 0,
        },
        config,
    )
    assert result["__interrupt__"][0].value["kind"] == "clarification"
    resumed = graph.invoke(Command(resume={"Which engineering discipline?": "Software engineering"}), config)
    assert resumed["clarification_rounds"] == 1
    assert resumed["clarification_history"][0]["answer"] == "Software engineering"


def test_entry_level_requests_reject_senior_titles():
    assert _entry_level_requested({"role": "Software Engineer", "details": "Entry level"})
    assert _seniority_conflict("Senior Software Engineer")
    assert not _seniority_conflict("Junior Software Engineer")


def test_search_plan_approval_interrupt_resumes_with_edited_plan():
    builder = StateGraph(ScoutState)
    builder.add_node("approve", approve_search_plan)
    builder.add_edge(START, "approve")
    builder.add_edge("approve", END)
    graph = builder.compile(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "plan-thread"}}
    initial = {
        "search_plan": {
            "title_variants": ["Software Engineer"],
            "location": "Pune",
            "country_code": "in",
            "max_days_old": 30,
            "target_postings": 20,
            "broadening_notes": [],
        }
    }
    paused = graph.invoke(initial, config)
    assert paused["__interrupt__"][0].value["kind"] == "search_plan_approval"
    edited = dict(initial["search_plan"])
    edited["location"] = "Bangalore"
    resumed = graph.invoke(Command(resume={"approved": False, "search_plan": edited}), config)
    assert resumed["search_plan"]["location"] == "Bangalore"
    assert resumed["search_plan_approved"] is True
