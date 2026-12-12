# 2–3 minute demo walkthrough

## 0:00–0:25 — Problem and UI

Open the Streamlit app. Say: “This agent turns a role and location into a client-ready market brief backed by real job ads. I’ll begin with the deliberately ambiguous request ‘Engineer, Texas’.” Submit it and show the targeted clarification questions.

## 0:25–0:55 — Real pause and resume

Answer “Software engineering”, “Austin”, and “mid-level hybrid” as applicable. Say: “This is a LangGraph interrupt, not a UI-only form. The state is checkpointed under one thread ID. The form resumes that same execution with `Command(resume=...)`; the questions and answers later appear in run notes.”

## 0:55–1:30 — Graph and tools

Open `src/talent_scout/graph.py`. Show `build_graph`, `route_clarity`, and `route_after_fetch`. Say: “The graph makes both required decisions explicit. Search broadens at most twice. In `fetch_postings`, the model is bound to the `search_jobs` LangChain tool and chooses the query arguments. The adapter calls Adzuna, normalizes records, retries transient errors, and deduplicates before analysis.”

## 1:30–1:55 — Robust analysis

Show `dispatch_batches`, `compute_metrics`, and Pydantic models. Say: “More than 200 ads fan out through LangGraph `Send` in 100-ad batches. The model filters relevance and normalizes skills, but Python computes counts, salary annualisation, quantiles, and confidence. This prevents invented headline numbers.”

## 1:55–2:25 — Output and traceability

Return to the app. Show summary, confidence labels/evidence counts, recommendation, one hiring outlook, and run notes. Download JSON and Markdown. Expand the trace. Say: “The same Pydantic-validated brief drives both outputs. Thin evidence, missing pay, retries, and assumptions remain visible instead of being hidden.”

## 2:25–2:45 — Honest limitations

Say: “Provider coverage is not the whole labour market, salary fields may be estimated, and the local checkpointer is in-memory. My next steps are durable checkpoints, direct source citations per claim, labelled relevance evaluations, and plan approval before paid API calls.”

