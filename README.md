# Talent Market Scout

A human-in-the-loop AI agent that turns a hiring request into an evidence-backed talent market brief. It searches real job advertisements, filters and deduplicates them, analyses demand/pay/skills, and returns the same brief as validated JSON and readable Markdown.

**Live demo:** [talent-market-scout.streamlit.app](https://talent-market-scout-d6mrtqdbkg7hsu6xhchjue.streamlit.app/)

**Repository:** [github.com/Eshaj20/talent-market-scout](https://github.com/Eshaj20/talent-market-scout)

Enter a role and location, optionally add seniority or work preferences, and click **Scout the market**. The app may ask a clarification question, searches Adzuna, analyzes the evidence, and shows the brief with source links. Role and location are required; optional details improve filtering.

## How it works

The workflow is an explicit LangGraph `StateGraph`; it is not a chat loop hidden behind an agent helper. Nodes do one unit of work and conditional edges own the two important decisions: whether clarification is needed and whether the search has enough evidence.

```mermaid
flowchart TD
    A([START]) --> B[Assess request]
    B -->|ambiguous| C[interrupt: ask 1–3 questions]
    C -->|Command resume| B
    B -->|clear| D[Plan search]
    D --> E[LLM chooses search_jobs tool calls]
    E -->|too few and retries remain| F[Broaden search]
    F --> E
    E -->|enough or 2 retries used| G[Prepare batches]
    G -->|Send fan-out, ≤100 each| H[Analyse batch]
    H --> I[Merge deterministic metrics]
    I --> J[Write Pydantic brief]
    J --> K([END])
```

The LLM decides ambiguity, search terms/tool arguments, relevance, skill aliases, and narrative. Code owns deduplication, retry limits, salary annualisation, quantiles, evidence counts, confidence thresholds, and final validation. This split makes every headline number traceable to fetched postings and limits hallucination risk.

## Requirements covered

- Typed `ScoutState` with raw request, clarification history, search plan, postings, batch analyses, metrics, and final artifacts.
- `interrupt()` plus `Command(resume=...)`, compiled with a SQLite checkpointer and keyed by `thread_id` (with an in-memory fallback when the database path is unavailable).
- Conditional edges for clarify/skip and broaden/continue, with at most two broadening retries.
- `search_jobs` is a LangChain `@tool`; the bound model chooses its calls and arguments.
- Adzuna integration with real job ads, timeouts, retry/backoff, rate-limit messages, and normalization.
- Adzuna is the configured jobs provider for local-market evidence.
- Pydantic structured output for clarity, plan, batch analysis, narrative, and complete market brief.
- Dynamic `Send` fan-out keeps each analysis batch at 100 ads by default.
- Both JSON and Markdown output, a minimal Streamlit UI, CLI, tests, samples, write-up, and demo script.

## Quick start

Prerequisites: Python 3.11+, a Gemini API key, and (recommended) Adzuna credentials.

```bash
git clone <your-public-repository-url>
cd talent-market-scout
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

Fill in `.env`:

```dotenv
GEMINI_API_KEY=...
GEMINI_MODEL=gemini-3.1-flash-lite
ADZUNA_APP_ID=...
ADZUNA_APP_KEY=...
ADZUNA_COUNTRY=in
JOB_API_PROVIDER=adzuna
```

Get Adzuna credentials from [developer.adzuna.com](https://developer.adzuna.com/). The supplied configuration uses Adzuna for all searches.

Run the UI:

```bash
streamlit run app.py
```

Or use the terminal:

```bash
talent-scout
```

Run checks:

```bash
ruff check .
pytest --cov=talent_scout
```

## State, node by node

| State field | Why it persists |
|---|---|
| `request` | Original role, location, seniority, arrangement, currency, and details |
| `clarification_*` | The interrupt payload, answers, and two-round safety limit |
| `search_plan` | Title variants, geography, date range, target, and broadening notes |
| `fetch_attempts`, `fetch_warnings` | Enforces the retry cap and exposes degraded runs |
| `postings` | Raw normalized evidence; fetching it again is expensive |
| `batch_analyses` | Fan-in reducer for parallel relevance/skill results |
| `metrics` | Deterministic demand, employer, recency, pay, and skill aggregates |
| `brief`, `brief_markdown` | Validated machine output and client-readable output |

`assess_request` uses a structured clarity decision. `clarify` pauses before any side effect and records the resume value. `plan_search` creates a bounded plan, then `approve_search_plan` pauses for user approval or edits before any job API call. `fetch_postings` binds the jobs tool to the model, executes up to four selected calls, and deduplicates results. `broaden_search` modifies titles/date/geography only while retries remain and returns to plan approval. `analyze_batch` filters relevance and counts normalized skills once per ad. `merge_analysis` computes numbers in Python. `write_brief` validates the final schema and renders Markdown.

## Output contract

Every brief contains:

- a 2–3 sentence summary;
- demand, compensation, and skills insights with confidence and evidence count;
- suggested title, middle-50% salary band, and leading skills;
- exactly one `Favourable`, `Competitive`, or `Hard to fill` outlook;
- questions/answers, fetched and analysed counts, attempts, assumptions, and warnings.

Confidence is deliberately explainable: High at 50+ supporting ads, Medium at 15–49, and Low below 15. Salary confidence uses only ads with comparable disclosed pay, not the total sample.

## Failure handling

- HTTP connection errors and timeouts retry three times with exponential backoff.
- Rate limits and provider errors become run warnings; the graph continues when evidence exists.
- Duplicate provider IDs and matching title/company/location fingerprints are removed.
- After two broadening retries, a thin market proceeds with a Low-confidence warning rather than looping.
- Hourly, daily, weekly, and monthly pay is annualised. Mixed currencies are not silently combined.
- A missing salary sample produces `null` values and an explicit caveat—not a guessed band.
- More than 200 ads are split into bounded batches and merged.
- Vague clarification answers can trigger a second pause; after that, assumptions are recorded and the run proceeds.

## Repository map

```text
app.py                         Streamlit pause/resume UI
src/talent_scout/graph.py      StateGraph, nodes, routes, prompts
src/talent_scout/tools.py      @tool and jobs API adapters
src/talent_scout/models.py     Pydantic schemas
src/talent_scout/analysis.py   Deterministic evidence calculations
src/talent_scout/render.py     Markdown renderer
tests/                         Unit and HITL resume tests
samples/                       Clear and ambiguous example runs
WRITEUP.md                     One-page engineering rationale
DEMO_WALKTHROUGH.md            2–3 minute recording script
```

## Deploy on Streamlit Community Cloud

1. Open [share.streamlit.io](https://share.streamlit.io/) and sign in with GitHub.
2. Choose `Eshaj20/talent-market-scout`, branch `main`, and entrypoint `app.py`.
3. In **Advanced settings → Secrets**, add:

   ```toml
   GEMINI_API_KEY = "your-gemini-key"
   GEMINI_MODEL = "gemini-3.1-flash-lite"
   ADZUNA_APP_ID = "your-adzuna-app-id"
   ADZUNA_APP_KEY = "your-adzuna-app-key"
   ADZUNA_COUNTRY = "in"
   JOB_API_PROVIDER = "adzuna"
   ```

4. Deploy the app and open the generated public URL.

The application reads Streamlit Cloud secrets directly and does not require committing `.env`. SQLite checkpoints use the deployment filesystem; for durable multi-instance production deployments, configure a shared checkpoint store instead.

## Known limitations

- Adzuna coverage is provider coverage, not a census of all openings; the total is a sample count.
- SQLite checkpoints persist paused runs across process restarts. Configure `CHECKPOINT_DB_PATH` to a writable durable volume in deployment; the app falls back to in-memory checkpoints if that path is unavailable. For multi-instance deployments, install the `production` extra and set `CHECKPOINT_BACKEND=postgres` plus `CHECKPOINT_POSTGRES_DSN`.
- Skill extraction quality depends on the description text returned by the provider and the model.
- Adzuna salaries may be estimated; this implementation cannot always distinguish estimates from employer disclosures.
- Currency conversion is intentionally not performed without a dated FX source.
- Adzuna coverage is provider coverage, not a census of all openings; the total is a sample count.
- The UI displays graph progress only at pause/completion; token and node streaming would improve long runs.

See [WRITEUP.md](WRITEUP.md) for trade-offs and next steps.

