"""Unit tests for copilot/checks.py. One test per "Done when" line of #4 and #5."""
from datetime import date

import pytest

from copilot.checks import allocation_threshold, check_invoice, parse_amount


def inv(**kw):
    base = {"doc_type": "tax_invoice", "date": "2026-03-10", "subtotal": 1000, "vat": 180, "total": 1180}
    base.update(kw)
    return base


def test_parse_amount():
    assert parse_amount("₪1,240.00") == 1240
    assert parse_amount("-350") == -350


def test_valid_tax_invoice_is_approved():
    assert check_invoice(inv()).ok


# --- #4 -------------------------------------------------------------------
def test_totals_mismatch():
    r = check_invoice(inv(total=1200))
    assert (r.status, r.reason) == ("needs_review", "totals_mismatch")


def test_totals_within_one_shekel_is_fine():
    assert check_invoice(inv(total=1180.9)).ok


def test_vat_rate_wrong():
    r = check_invoice(inv(vat=170, total=1170))  # 17%: the old rate
    assert r.reason == "vat_rate"


def test_credit_note_positive():
    r = check_invoice(inv(doc_type="credit_note", subtotal=100, vat=18, total=118))
    assert r.reason == "credit_note_positive"


def test_credit_note_negative_is_approved():
    assert check_invoice(inv(doc_type="credit_note", subtotal=-100, vat=-18, total=-118)).ok


def test_state_payment_with_zero_vat_is_approved():
    assert check_invoice(inv(doc_type="state_payment", subtotal=420, vat=0, total=420)).ok


# --- #5 -------------------------------------------------------------------
@pytest.mark.parametrize(
    "on,expected",
    [
        (date(2024, 6, 1), 25_000),
        (date(2025, 6, 1), 20_000),
        (date(2026, 1, 1), 10_000),
        (date(2026, 5, 31), 10_000),
        (date(2026, 6, 1), 5_000),
    ],
)
def test_threshold_by_date(on, expected):
    assert allocation_threshold(on) == expected


def test_missing_allocation_number_above_threshold():
    r = check_invoice(inv(date="2026-07-01", subtotal=6000, vat=1080, total=7080))
    assert r.reason == "missing_allocation_number"


def test_allocation_number_present_is_approved():
    assert check_invoice(inv(date="2026-07-01", subtotal=6000, vat=1080, total=7080, allocation_no="123456789")).ok


def test_exactly_at_threshold_needs_no_number():
    assert check_invoice(inv(date="2026-07-01", subtotal=5000, vat=900, total=5900)).ok


def test_same_amount_before_june_needs_no_number():
    assert check_invoice(inv(date="2026-05-15", subtotal=6000, vat=1080, total=7080)).ok
