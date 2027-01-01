# Talent Market Scout — Engineering Write-up

**Live demo:** https://talent-market-scout-d6mrtqdbkg7hsu6xhchjue.streamlit.app/

**Repository:** https://github.com/Eshaj20/talent-market-scout

## Architecture

I used an explicit LangGraph `StateGraph` because the important behaviour is control flow, not conversation history. The typed state keeps raw inputs and evidence: request, clarifications, search plan, fetched postings, retry metadata, per-batch analyses, deterministic aggregates, and final artifacts. Each node has one responsibility, so a checkpoint shows exactly what happened and failures are local. Conditional edges express the two product decisions directly: unclear requests route to a human pause; thin searches route through broadening at most twice. Analysis uses the `Send` API to fan out batches of at most 100 ads, then a reducer fans them back in.

The LLM is used where judgement helps: ambiguity detection, title variants, choosing arguments for the bound `search_jobs` tool, relevance, skill aliasing, and concise narrative. Normalization and arithmetic stay in Python. Provider IDs plus title/company/location fingerprints drive deduplication. Independent Adzuna calls and analysis batches run concurrently, while broadening retries remain sequential because each retry depends on the previous evidence. Salary range midpoints are annualised, a single comparable currency is selected, and median/p25/p75 are calculated from the evidence. Confidence thresholds are fixed and visible: High ≥50, Medium 15–49, Low <15. Before each fetch, the user can approve or edit the proposed search plan.

## Human in the loop

`assess_request` returns a Pydantic `ClarityAssessment`. If unclear, `clarify` calls `interrupt()` with one to three JSON-serializable questions. After planning, `approve_search_plan` calls a second `interrupt()` so the user can approve or edit the plan before Adzuna is called. The graph uses a SQLite checkpointer by default, with optional Postgres configuration for multi-instance deployment and an in-memory fallback. The UI invokes it with a stable `thread_id`, renders either interrupt payload, and resumes the exact checkpoint using `Command(resume=...)`. A maximum of two clarification rounds prevents an unhelpful user answer from causing an infinite loop; after that, the brief records its assumptions.

## Failure modes

The system can still be wrong. Job APIs have incomplete and duplicated coverage, so “openings” means relevant ads returned—not every vacancy. A small sample can support only directional conclusions, even after broadening. Relevance and skill extraction are model judgements, so the implementation adds deterministic seniority filtering for entry-level requests and exposes source postings for review. Salary fields are frequently missing or estimated; the app refuses to invent a salary band and reports low confidence when fewer than 15 comparable ranges exist. Mixed currencies are not silently combined. API calls can be slow and rate-limited: the default workflow may use up to three fetch attempts, although independent calls are concurrent. SQLite is suitable for a single Streamlit instance, not shared multi-instance production storage. Cloud deployments also require secrets configuration and an ephemeral filesystem assumption.

## What I would build next

The next improvements would be provider-query caching, a shared Postgres checkpointer for multi-instance deployment, and measured evaluation of relevance and skill extraction against labelled data. A salary benchmark source with an explicit “as of” date would improve compensation coverage without pretending Adzuna ads contain pay. Production operations would also benefit from OpenTelemetry/LangSmith traces, per-provider quotas, model fallback, and a second human pause to approve the broadened search plan.

