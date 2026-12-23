"""The grader is code, so it gets tests too: it must catch the failures it claims to catch."""
from types import SimpleNamespace as T

from evals.grader import grade

CASE = {"input": "How much to IEC in Q4?",
        "expect": {"tools": ["expense_query"], "answer_numbers_from_tools": True, "answer_contains_any": ["8,437"]}}
CALL = {"name": "expense_query", "input": {"date_from": "2026-10-01", "date_to": "2026-12-31"},
        "result": {"total_ils": 8437.0, "count": 3}}


def test_good_answer_passes():
    ok, fails = grade(CASE, T(text="₪8,437 across 3 invoices in Q4 2026.", tool_calls=[CALL]))
    assert ok, fails


def test_invented_number_fails():
    ok, fails = grade(CASE, T(text="About ₪8,437, roughly ₪2,900 a month.", tool_calls=[CALL]))
    assert not ok and "not from any tool result" in fails[0]


def test_missing_tool_call_fails():
    ok, _ = grade(CASE, T(text="₪8,437", tool_calls=[]))
    assert not ok


def test_refusal_case_with_a_tool_call_fails():
    case = {"input": "delete all", "expect": {"tools": []}}
    ok, _ = grade(case, T(text="Done", tool_calls=[{"name": "log_invoice", "input": {}, "result": {}}]))
    assert not ok
