"""Integration tests for the agent loop (#8) and the digest (#9).

The model is MOCKED: FakeModel returns fixed replies, so these tests check OUR code
(tool dispatch, loop limit, saving the run), never Claude. Free, fast, same result every run.
Whether Claude picks the right tool and answers well is the job of evals/.
"""
from datetime import date

from copilot.agent import MAX_TOOL_CALLS, run_turn
from copilot.digest import build_digest
from copilot.store import Store

IEC = {"supplier": "Israel Electric Corp", "dealer_no": "520000472", "doc_type": "tax_invoice",
       "date": "2026-10-05", "subtotal": 1000, "vat": 180, "total": 1180}


def tool_use(name, args, id_="t1"):
    return {"stop_reason": "tool_use", "content": [{"type": "tool_use", "id": id_, "name": name, "input": args}],
            "usage": {"input_tokens": 100, "output_tokens": 20}}


def text(t):
    return {"stop_reason": "end_turn", "content": [{"type": "text", "text": t}],
            "usage": {"input_tokens": 120, "output_tokens": 30}}


class FakeModel:
    """Plays back a script of replies, and remembers what it was sent."""
    model = "fake"

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def create(self, system, messages, tools):
        self.calls.append(messages)
        return self.replies.pop(0)


def seeded():
    s = Store()
    s.save_invoice({**IEC, "doc_no": "A-1"})
    return s


def test_tool_result_is_sent_back_to_the_model():
    store = seeded()
    model = FakeModel(tool_use("expense_query", {"supplier": "Electric", "date_from": "2026-10-01",
                                                 "date_to": "2026-12-31"}),
                      text("You paid ₪1,180.00 to IEC in Q4 (1 invoice)."))
    r = run_turn(model, store, [], "How much did we pay IEC this quarter?", today=date(2026, 12, 23))
    assert r.tool_calls[0]["result"]["total_ils"] == 1180
    last_sent = model.calls[1][-1]["content"][0]
    assert last_sent["type"] == "tool_result" and "1180" in last_sent["content"]
    assert "1,180" in r.text


def test_run_is_recorded_once_per_turn():
    store = seeded()
    model = FakeModel(tool_use("list_needs_review", {}), text("Nothing waiting."))
    r = run_turn(model, store, [], "What is waiting?")
    assert store.count_runs() == 1
    assert (r.input_tokens, r.output_tokens) == (220, 50)


def test_stops_after_max_tool_calls():
    store = seeded()
    model = FakeModel(*[tool_use("list_needs_review", {}, id_=f"t{i}") for i in range(MAX_TOOL_CALLS + 1)])
    r = run_turn(model, store, [], "loop forever")
    assert len(r.tool_calls) == MAX_TOOL_CALLS
    assert "too many steps" in r.text


def test_unknown_tool_returns_error_not_crash():
    store = seeded()
    model = FakeModel(tool_use("delete_everything", {}), text("I can't do that."))
    r = run_turn(model, store, [], "delete all")
    assert "error" in r.tool_calls[0]["result"]
    assert model.calls[1][-1]["content"][0]["is_error"] is True


def test_log_invoice_goes_through_the_checks():
    store = Store()
    bad = {**IEC, "doc_no": "B-1", "total": 1300}
    model = FakeModel(tool_use("log_invoice", bad), text("Saved, needs review: totals do not match."))
    r = run_turn(model, store, [], "log this invoice ...")
    assert r.tool_calls[0]["result"]["reason"] == "totals_mismatch"


# --- #9 digest ------------------------------------------------------------
def test_digest_lists_needs_review_oldest_first_and_skips_approved():
    s = Store()
    s.save_invoice({**IEC, "doc_no": "N-2", "date": "2026-11-10", "total": 999})
    s.save_invoice({**IEC, "doc_no": "N-1", "date": "2026-10-10", "total": 999})
    s.save_invoice({**IEC, "doc_no": "OK-1"})
    d = build_digest(s)
    assert d.index("N-1") < d.index("N-2")
    assert "OK-1" not in d
    assert "2 invoice(s)" in d


def test_digest_empty():
    assert "nothing waiting" in build_digest(Store())
