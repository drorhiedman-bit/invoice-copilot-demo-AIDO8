# architecture.md — Invoice Copilot v1

> The drawing, plus every choice and its reason. When the system changes, this file changes **in the same commit**.

## 1. Components

```mermaid
flowchart LR
    UI["Layer 1 · UI<br/>chat page (HTML/JS)<br/>streams replies"] -->|HTTPS + password| BE
    BE["Layer 2 · Backend<br/>API + agent loop<br/>auth · rate limit · spend cap · logs"] -->|1 call per turn| M["External · Model<br/>Claude API<br/>stateless, billed per token"]
    BE --> DB[("Layer 3 · Database<br/>Postgres<br/>invoices · chats · messages · runs")]
    BE --> T["Layer 4 · Tools<br/>expense_query (read)<br/>log_invoice (write)<br/>list_needs_review (read)"]
    T --> DB
    CRON["Trigger · Cron<br/>Sunday 07:30"] -->|POST /digest| BE
```

| Component | What it is | Code |
|---|---|---|
| Layer 1 · UI | One chat page, served by the backend | not in this exercise |
| Layer 2 · Backend | API + agent loop | `copilot/agent.py` |
| External · Model | Claude API (the only thing rented per use) | called via `ModelClient` |
| Layer 3 · Database | Postgres in production, SQLite locally and in tests | `copilot/store.py` |
| Layer 4 · Tools | the agent's hands | `copilot/tools.py` |
| Checks | deterministic invoice rules, **code not model** | `copilot/checks.py` |
| Trigger · Cron | weekly digest | `copilot/digest.py` |

**Key split:** the model *extracts and talks*; code *decides*. Whether an invoice is approved is never the model's opinion. That is why `checks.py` is fully covered by tests and the agent is covered by evals.

## 2. Flows

**Chat turn (streaming)**
1. UI → `POST /chat` with password and message.
2. Backend: check rate limit (30/h) and spend cap ($2/day) → refuse early if over.
3. Load the last 12 messages, call the model with the 3 tools.
4. If the model asks for a tool → run it → send the result back → loop (max 5 tool calls).
5. Stream the final text; save the message and the run (tokens, cost) **once** after the stream ends.

**Invoice intake (async job)**
1. UI → `POST /invoices` with text. Reply "got it" immediately.
2. Background: model extracts fields to JSON → `checks.check_invoice()` → `store.save_invoice()` with status and reason.
3. Duplicate (same dealer no. + doc no.) → not saved again.

**Weekly digest (scheduled)**
1. Railway cron → `POST /digest` (secret header).
2. `digest.build_digest()` reads `needs_review` rows, oldest first → one message to the owner. No model call needed.

## 3. Storage

| Table | Key | Main columns |
|---|---|---|
| `invoices` | `id`; unique (`dealer_no`, `doc_no`) | supplier, doc_type, date, subtotal, vat, total, allocation_no, status, reason |
| `chats` | `id` | user, started_at |
| `messages` | `id`; fk `chat_id` | role, text, created_at |
| `runs` | `id`; fk `chat_id` | model, input_tokens, output_tokens, cost_usd, tool_calls |

## 4. Model

| Job | Model | Effort | Max tokens | Why |
|---|---|---|---|---|
| Chat + tools | `claude-sonnet-5-6` | medium | 1,024 | Good tool use at a fair price; answers are short |
| Field extraction | `claude-haiku-5-5` | low | 800 | Structured copy-out, high volume, cheap |
| Eval judge (wording only) | `claude-sonnet-5-6` | low | 300 | Separate from the model under test |

System prompt: `copilot/prompts/system.md` (cached). A change to it, to tools, or to the model **requires an eval run** (`practice.md` step 5).

## 5. Limits

| Layer | Unit | Value | Where enforced |
|---|---|---|---|
| Users → us | per user per hour | 30 messages, 20 KB per invoice | `copilot/limits.py` |
| Us → model | per minute (Anthropic tier) | on 429: wait, retry with backoff, queue | Anthropic SDK (`max_retries`) |
| Us → wallet | per day in dollars | **$2/day** | `copilot/limits.py` (counts tokens per run) |

## 6. Hosting (Part 2 · Place)

| Piece | Home | Details |
|---|---|---|
| UI | Static files served by the backend | no CDN until there is a reason |
| Backend | **Railway service** | one container from this repo, public URL, restart on crash |
| Database | **Railway Postgres** plugin | backups included; `DATABASE_URL` filled in by the plugin |
| Model | **Anthropic API** | rented per use |
| Scheduler | **Railway cron** | `0 5 * * 0` UTC = Sunday 07:30 Israel (winter); see decision D5 |
| Secrets | **Railway Variables** | same names as `.env.example` |

Deployment itself (push → CI → build → health check → live) is **out of scope** for this exercise; it is lesson 10.

## 7. Sizing (estimates, check after week one)

| Resource | Size | Note |
|---|---|---|
| backend | 0.5 vCPU · 512 MB | Python, mostly idle waiting for the model |
| postgres | 1 GB | ~2,000 invoices/year + chats; years before it matters |
| concurrency | 3 open streams | one per user |
| model calls | ~40/day | 3 users × ~10 turns + ~5 intakes |
| tokens | ~1.5M in, 150k out per month | history capped at 12 messages |
| cost | hosting ≈ a few $/month (Railway Hobby $5 incl. $5 usage); model ≈ the real bill, capped at $2/day | |

**Size for connections, not computation.** The model thinks on Anthropic's machines; our service waits.

## 8. Secrets

| Name | What | Local | Railway | CI |
|---|---|---|---|---|
| `ANTHROPIC_API_KEY` | Claude API key | `.env` | Variables | GitHub Secret (evals job only) |
| `DATABASE_URL` | Postgres URL | `.env` (or empty → SQLite) | filled by plugin | not needed |
| `APP_PASSWORD` | the door | `.env` | Variables | not needed |
| `DAILY_SPEND_CAP_USD` | wallet limit | `.env` | Variables | — |
| `COPILOT_MODEL` | model id | `.env` | Variables | — |

**The test:** `git grep -n "sk-ant"` must return nothing, in every commit. A leaked key → rotate first, then clean history.

## 9. Decisions

| # | Date | Choice | Reason | Revisit if |
|---|---|---|---|---|
| D1 | 2026-12-23 | **Checks in code, not in the prompt** | VAT and allocation rules are exact; a model is "usually right", which is not good enough for tax | never for tax rules |
| D2 | 2026-12-23 | Postgres over Airtable | 7-year retention, unique constraint on (dealer, doc no.), no record cap | non-dev staff must edit rows directly |
| D3 | 2026-12-23 | SQLite locally/tests, Postgres in prod, same SQL | tests run free with no server | a Postgres-only feature is needed |
| D4 | 2026-12-23 | Text/JSON intake in v1, no OCR | OCR is the hardest, least reliable part; prove the loop first | v1 checks pass evals at ≥ 90% |
| D5 | 2026-12-23 | Cron in UTC, two schedules for summer/winter | Railway cron runs in UTC | Railway adds time zones |
| D6 | 2026-12-23 | Allocation threshold from a dated table in code | thresholds fall by law: 25k (2024), 20k (2025), 10k (1.1.2026), 5k (1.6.2026) | a new threshold is published on gov.il |
