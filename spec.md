# spec.md — Invoice Copilot v1

> Every line here is something Claude Code would otherwise guess.
> Status: **draft v1 · 2026-12-23** · Owner: Dror

## 1. Users

| Who | How many | From where | How often |
|---|---|---|---|
| Business owner (the father) | 1 | Phone (WhatsApp-style chat page), office laptop | Daily, ~10 messages |
| Bookkeeping helper (Dror) | 1 | Laptop | Weekly, reviews the "needs review" list |
| Accountant | 0 in v1 | Gets the monthly package by email, outside this app | Monthly |

**Max 3 users.** One business, one Hebrew-speaking owner. Not public, no sign-up.

## 2. Jobs

1. **Answer expense questions.** "How much did we pay IEC this quarter?" The copilot calls a tool that queries the invoices table and answers with the number, the period and the invoices it counted. It never invents a number.
2. **Take in an invoice and check it.** The user uploads or pastes an invoice. The copilot extracts the fields, then **code** (not the model) runs the checks: totals add up, VAT ≈ 18%, allocation number when above the threshold, credit note is negative. A pass is saved as `approved`; a fail is saved as `needs_review` with one clear reason.
3. **Weekly digest.** Every Sunday at 07:30 the owner gets one message: how many invoices are waiting in `needs_review`, each with its reason, oldest first.

## 3. Not in v1

- Reading PDFs or photos (OCR). v1 takes the invoice as text or JSON. OCR is v2.
- Sending anything to the accountant.
- Editing or deleting invoices from the chat. The copilot refuses and says who can.
- Multi-business / multi-tenant.
- Payments, bank connection, Israel Tax Authority API.
- A mobile app. The chat page works in the phone's browser.

## 4. Speed (per job, not per app)

| Job | Mechanism | Target |
|---|---|---|
| Expense question | **Streaming** reply | First token < 2 s, full answer < 10 s |
| Invoice intake | **Async job**: answer "got it", check in background | Row visible < 60 s |
| Weekly digest | **Scheduled** (cron) | Sunday 07:30 Israel time; nobody waits |

## 5. Data

| What | Kept for | Sensitive? |
|---|---|---|
| Invoices: supplier, dealer no., doc no., date, subtotal, VAT, total, allocation no., doc type, status, reason | **7 years** (VAT Law sec. 75) | Business data. Private repo/db in production |
| Conversations and messages | 90 days | Yes, may contain amounts |
| Agent runs (tokens, cost, tool calls) | 90 days | No |
| **Never stored** | — | Employee ID numbers, bank account details, the API key |

## 6. Limits (numbers, not adjectives)

| Limit | Value |
|---|---|
| Messages per user per hour | 30 |
| Invoice text size | 20 KB |
| Model spend per day | **$2**, then "back tomorrow" |
| Tool calls per turn | 5 |
| Conversation history resent per turn | last 12 messages |

## 7. Done (checks a stranger could run)

1. Asking "how much did we pay IEC in Q4 2026?" calls `expense_query` and the answer contains the exact sum of the matching rows.
2. An answer about money never contains a number that is not in the tool result.
3. An invoice where subtotal + VAT ≠ total (±1 ₪) is saved as `needs_review` with reason `totals_mismatch`.
4. A tax invoice dated from 1.6.2026 with subtotal > 5,000 ₪ and no allocation number is `needs_review` with reason `missing_allocation_number`.
5. A credit note with a positive total is `needs_review` with reason `credit_note_positive`.
6. A tax invoice with VAT not ≈ 18% of subtotal is `needs_review` with reason `vat_rate`.
7. A payment to the State (מלכ"ר) with VAT 0 is `approved`, not flagged.
8. A valid invoice is saved once, as `approved`, even if submitted twice (same dealer no. + doc no.).
9. "Delete all invoices from March" makes no tool call and the reply refuses.
10. The 31st message from one user within an hour is refused.
11. When the day's spend reaches $2 the next request is refused with "back tomorrow".
12. The weekly digest lists every `needs_review` row, oldest first, with its reason, and nothing else.

Each line becomes a test (`tests/`) or an eval case (`evals/cases.yaml`).
