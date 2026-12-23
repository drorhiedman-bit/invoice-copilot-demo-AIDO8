# practice.md — how every ticket is worked

> Written for an agent, read by humans. Numbered, concrete, no adjectives.
> Applies to Claude Code and to any person working on this repo.

## On every ticket

1. **Read the issue.** Restate it in one line. Stop and ask if it is outside `spec.md`.
2. **Plan.** 3-5 lines, name the files you will touch. Wait for approval.
3. **Branch** from `main`, named for the ticket: `git checkout -b 7-allocation-check`
4. **Build** the smallest change that meets "Done when". Nothing else.
5. **Test.**
   - Always: `pytest -q`. Add the ticket's test (one per "Done when" line).
   - If the system prompt, a tool, or the model changed: `python -m evals.run_evals` and paste the score.
6. **Docs.** If a decision changed, update `architecture.md` (including §9 Decisions) in the same commit.
7. **Commit** with the ticket number: `"Check allocation number above threshold (#7)"`. One ticket, one commit where possible.
8. **PR** to `main` with: what changed, `Closes #N`, the test output, and the eval score if run. A bug found on the way → **a new issue**, linked, not a silent fix.

## Review

- Merge only when CI is green.
- Solo: read your own diff on a different day, or have Claude Code review it against this file.
- Delete the branch after merge.

## Labels

| Label | Use |
|---|---|
| `feature` | new behaviour from spec.md |
| `bug` | something that does not match spec.md |
| `docs` | spec / architecture / practice only |
| `eval` | changes to evals/ or the prompt |

## Never

- Edit `.env` or commit a secret.
- Touch `data/raw/`.
- Push to `main` directly.
- Skip step 5, or skip/delete a test to get green.
- Let the model decide approve/reject; that is `copilot/checks.py`.
