from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, Send

from talent_scout.graph import clarify, dispatch_batches, route_after_fetch, route_clarity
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
    sends = dispatch_batches({"postings": [{"id": str(i)} for i in range(205)], "request": {}})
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
