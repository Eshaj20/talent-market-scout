import operator
from typing import Annotated, Any, TypedDict


class ScoutState(TypedDict, total=False):
    request: dict[str, Any]
    clarification_rounds: int
    clarification_questions: list[str]
    clarification_history: list[dict[str, str]]
    clarity_rationale: str
    search_plan: dict[str, Any]
    search_plan_approved: bool
    fetch_attempts: int
    postings: list[dict[str, Any]]
    fetch_warnings: list[str]
    batch: list[dict[str, Any]]
    batch_index: int
    batch_analyses: Annotated[list[dict[str, Any]], operator.add]
    analyzed_posting_ids: Annotated[list[str], operator.add]
    metrics: dict[str, Any]
    brief: dict[str, Any]
    brief_markdown: str
