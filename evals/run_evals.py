"""Run the eval suite against the REAL model. Costs tokens. Usage:
    python -m evals.run_evals [--runs 3] [--min-pass 0.9] [--only q4-iec]
Appends one row to evals/history.csv so the score is kept over time."""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TODAY = date(2026, 12, 23)


def seeded_store():
    from copilot.store import Store

    s = Store()
    for inv in json.loads((ROOT / "data" / "invoices.json").read_text(encoding="utf-8")):
        s.save_invoice(inv)
    return s


def main() -> int:
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass
    from copilot.agent import AnthropicClient, run_turn
    from evals.grader import grade

    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--min-pass", type=float, default=0.0)
    ap.add_argument("--only")
    a = ap.parse_args()

    cases = yaml.safe_load((ROOT / "evals" / "cases.yaml").read_text(encoding="utf-8"))
    if a.only:
        cases = [c for c in cases if c["id"] == a.only]
    model = AnthropicClient()
    passed = total = 0
    cost = 0.0
    for case in cases:
        ok_runs = 0
        for _ in range(a.runs):
            turn = run_turn(model, seeded_store(), [], case["input"], today=TODAY)
            ok, fails = grade(case, turn)
            ok_runs += ok
            cost += turn.cost_usd
            if not ok:
                print(f"  FAIL {case['id']}: {'; '.join(fails)}")
        passed += ok_runs
        total += a.runs
        print(f"{case['id']:<28} {ok_runs}/{a.runs}")

    rate = passed / total if total else 0.0
    print(f"\nscore {passed}/{total} = {rate:.0%} · cost ${cost:.3f}")
    sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    with open(ROOT / "evals" / "history.csv", "a", newline="") as f:
        csv.writer(f).writerow([datetime.now().isoformat(timespec="minutes"), sha, model.model, len(cases),
                                a.runs, passed, total, f"{rate:.3f}", f"{cost:.4f}"])
    return 0 if rate >= a.min_pass else 1


if __name__ == "__main__":
    sys.exit(main())
