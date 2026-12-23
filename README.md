# Invoice Copilot (demo)

> AiDO · AI Implementer course · Lesson 9 (Agentic Engineering) · bonus exercise
> **A plan-first demo, not a production system.** All invoices in this repo are made up.

A small chat assistant for a family farm business (dairy, olives, solar) that:

1. **Answers questions about expenses**: "How much did we pay the electric company this quarter?"
2. **Takes in an invoice and checks it**: allocation number, VAT, totals, credit notes.
3. **Sends a weekly digest** of everything waiting in "needs review".

## How this repo follows the lesson

| Stage | Lesson part | Where it lives |
|---|---|---|
| 1 | **Design**: what, for whom, how many, how fast | [`spec.md`](spec.md), [`architecture.md`](architecture.md) |
| 2 | **Place**: where each piece runs, size, limits, secrets | [`architecture.md`](architecture.md) §6-§9, [`.env.example`](.env.example) |
| 3 | **Manage**: board, tickets, rules of the loop | [`practice.md`](practice.md), [`CLAUDE.md`](CLAUDE.md), Issues + Milestones + GitHub Project, PRs |
| 4 | **Test / Eval**: what proves nothing broke | [`tests/`](tests), [`evals/`](evals), [`.github/workflows/ci.yml`](.github/workflows/ci.yml) |
| 5 | Deploy | **Not in this exercise** (next lesson). `runbook.md` comes then. |

## Repo map

```
spec.md              what we build, for whom, limits, done-checks
architecture.md      components, flows, storage, model, hosting, limits, secrets, decisions
practice.md          the 8 steps every ticket follows + the never-list
CLAUDE.md            one line: read the three files first
.env.example         names of every secret, no values
copilot/             the small amount of code: checks, store, tools, agent loop, digest
tests/               unit + integration, model mocked, run on every PR
evals/               cases.yaml, grader.py, run_evals.py, history.csv
data/                fake invoices used by tests and evals
.github/             CI gate, issue templates, PR template
```

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -q                      # tests: free, fast, model mocked
python -m evals.run_evals      # evals: needs ANTHROPIC_API_KEY in .env, costs tokens
```
