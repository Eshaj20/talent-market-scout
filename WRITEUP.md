# Talent Market Scout — Engineering Write-up

## Architecture

I used an explicit LangGraph `StateGraph` because the important behaviour is control flow, not conversation history. The typed state keeps raw inputs and evidence: request, clarifications, search plan, fetched postings, retry metadata, per-batch analyses, deterministic aggregates, and final artifacts. Each node has one responsibility, so a checkpoint shows exactly what happened and failures are local. Conditional edges express the two product decisions directly: unclear requests route to a human pause; thin searches route through broadening at most twice. Analysis uses the `Send` API to fan out batches of at most 100 ads, then a reducer fans them back in.

The LLM is used where judgement helps: ambiguity detection, title variants, choosing arguments for the bound `search_jobs` tool, relevance, skill aliasing, and concise narrative. Normalization and arithmetic stay in Python. Provider IDs plus title/company/location fingerprints drive deduplication. Salary range midpoints are annualised, a single comparable currency is selected, and median/p25/p75 are calculated from the evidence. Confidence thresholds are fixed and visible: High ≥50, Medium 15–49, Low <15. This makes numeric claims repeatable and explainable in an interview.

## Human in the loop

`assess_request` returns a Pydantic `ClarityAssessment`. If unclear, `clarify` calls `interrupt()` with one to three JSON-serializable questions. The compiled graph uses an `InMemorySaver`, and the UI invokes it with a stable `thread_id`. The page renders the interrupt payload, then resumes the exact checkpoint using `Command(resume=answers)`. The node records question/answer pairs and routes back through clarity assessment. A maximum of two clarification rounds prevents an unhelpful user answer from causing an infinite loop; after that, the brief records its assumptions.

## Failure modes

The system can still be wrong. Job APIs have incomplete and duplicated coverage, so “openings” means relevant ads returned—not every vacancy. Relevance and skill extraction are model judgements and may miss unusual terminology. Salary fields may be estimates, descriptions often omit pay, and mixed currencies cannot be compared honestly without a dated FX source. Thin locations can remain thin after broadening. API timeouts retry with backoff; rate limits and errors are reported in run notes, and after two broadening retries the graph continues with Low-confidence evidence. Large inputs are bounded by batching. The local memory checkpointer does not survive a process restart.

## What I would build next

First, I would add a persistent SQLite/Postgres checkpointer and cache provider queries by normalized plan. I would attach source URLs to each insight and add an evidence drawer in the UI. Next I would evaluate relevance and skill extraction against a labelled set, tune confidence using measured precision rather than sample size alone, and add an FX service with an “as of” date. For production I would add OpenTelemetry/LangSmith traces, per-provider quotas, model fallback, asynchronous fan-out, and a second human pause to edit/approve the search plan. Finally, a LangGraph Store could remember user currency and remote-work preferences across threads.

