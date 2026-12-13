import json
from uuid import uuid4

from langgraph.types import Command

from talent_scout.graph import build_graph


def _interrupt_value(result: dict):
    interrupts = result.get("__interrupt__", ())
    return interrupts[0].value if interrupts else None


def main() -> None:
    print("Talent Market Scout")
    role = input("Role: ").strip()
    location = input("Location: ").strip()
    details = input("Optional details: ").strip() or None
    graph = build_graph()
    config = {"configurable": {"thread_id": str(uuid4())}}
    result = graph.invoke(
        {
            "request": {"role": role, "location": location, "details": details},
            "clarification_rounds": 0,
            "clarification_history": [],
            "batch_analyses": [],
            "analyzed_posting_ids": [],
        },
        config,
    )
    while payload := _interrupt_value(result):
        answers = {}
        for question in payload.get("questions", []):
            answers[question] = input(f"{question} ").strip()
        result = graph.invoke(Command(resume=answers), config)
    print(result["brief_markdown"])
    print("\nJSON\n----")
    print(json.dumps(result["brief"], indent=2))


if __name__ == "__main__":
    main()
