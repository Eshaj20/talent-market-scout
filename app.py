import json
from uuid import uuid4

import streamlit as st
from langgraph.types import Command

from talent_scout.graph import build_graph

st.set_page_config(page_title="Talent Market Scout", page_icon="🧭", layout="wide")
st.title("🧭 Talent Market Scout")
st.caption("Evidence-backed demand, pay, skills, and hiring outlook from real job postings.")

if "graph" not in st.session_state:
    st.session_state.graph = build_graph()
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid4())


def interrupt_payload(result: dict):
    values = result.get("__interrupt__", ())
    return values[0].value if values else None


with st.form("request"):
    left, right = st.columns(2)
    role = left.text_input("Role", placeholder="Data Analyst")
    location = right.text_input("Location", placeholder="Bangalore")
    details = st.text_area("Optional details", placeholder="Mid-level, hybrid, report in INR")
    submitted = st.form_submit_button("Scout the market", type="primary")

if submitted:
    st.session_state.thread_id = str(uuid4())
    config = {"configurable": {"thread_id": st.session_state.thread_id}}
    with st.spinner("Assessing the request and gathering evidence…"):
        try:
            st.session_state.result = st.session_state.graph.invoke(
                {
                    "request": {"role": role, "location": location, "details": details or None},
                    "clarification_rounds": 0,
                    "clarification_history": [],
                    "batch_analyses": [],
                },
                config,
            )
        except Exception as exc:
            st.error(f"The run could not start: {exc}")

result = st.session_state.get("result")
if result and (payload := interrupt_payload(result)):
    st.info(payload.get("message", "A clarification is needed."))
    with st.form("clarification"):
        answers = {
            question: st.text_input(question, key=f"q-{index}")
            for index, question in enumerate(payload.get("questions", []))
        }
        resume = st.form_submit_button("Continue", type="primary")
    if resume:
        config = {"configurable": {"thread_id": st.session_state.thread_id}}
        with st.spinner("Resuming from the saved checkpoint…"):
            try:
                st.session_state.result = st.session_state.graph.invoke(Command(resume=answers), config)
                st.rerun()
            except Exception as exc:
                st.error(f"The run could not resume: {exc}")

elif result and result.get("brief"):
    brief = result["brief"]
    st.success(f"Hiring outlook: {brief['hiring_outlook']}")
    st.markdown(result["brief_markdown"])
    col1, col2 = st.columns(2)
    col1.download_button("Download JSON", json.dumps(brief, indent=2), "market-brief.json", "application/json")
    col2.download_button("Download Markdown", result["brief_markdown"], "market-brief.md", "text/markdown")
    with st.expander("Search plan and trace"):
        st.json(
            {
                "search_plan": result.get("search_plan"),
                "fetch_attempts": result.get("fetch_attempts"),
                "warnings": result.get("fetch_warnings", []),
            }
        )
