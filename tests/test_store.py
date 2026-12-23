"""Integration tests for copilot/store.py (#6). Real SQLite in memory, no network."""
from copilot.store import Store

IEC = {"supplier": "Israel Electric Corp", "dealer_no": "520000472", "doc_type": "tax_invoice",
       "date": "2026-10-05", "subtotal": 1000, "vat": 180, "total": 1180}


def test_same_invoice_twice_is_saved_once():
    s = Store()
    first = s.save_invoice({**IEC, "doc_no": "A-1"})
    second = s.save_invoice({**IEC, "doc_no": "A-1"})
    assert first["saved"] and not first["duplicate"]
    assert second["duplicate"]
    assert s.count_invoices() == 1


def test_expense_sum_by_supplier_and_period():
    s = Store()
    s.save_invoice({**IEC, "doc_no": "A-1", "date": "2026-10-05"})
    s.save_invoice({**IEC, "doc_no": "A-2", "date": "2026-11-05", "subtotal": 500, "vat": 90, "total": 590})
    s.save_invoice({**IEC, "doc_no": "A-0", "date": "2026-09-05"})  # outside Q4
    r = s.expense_sum("Electric", "2026-10-01", "2026-12-31")
    assert r["total_ils"] == 1770
    assert r["doc_nos"] == ["A-1", "A-2"]


def test_credit_note_reduces_the_sum():
    s = Store()
    s.save_invoice({**IEC, "doc_no": "A-1"})
    s.save_invoice({**IEC, "doc_no": "C-1", "doc_type": "credit_note", "subtotal": -100, "vat": -18, "total": -118})
    assert s.expense_sum("Electric", "2026-10-01", "2026-12-31")["total_ils"] == 1062


def test_failed_check_is_saved_as_needs_review_with_reason():
    s = Store()
    r = s.save_invoice({**IEC, "doc_no": "A-9", "total": 1250})
    assert (r["status"], r["reason"]) == ("needs_review", "totals_mismatch")
    assert s.list_needs_review()[0]["reason"] == "totals_mismatch"
