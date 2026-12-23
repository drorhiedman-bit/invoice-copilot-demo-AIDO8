"""Deterministic invoice checks (architecture.md D1: code decides, not the model).

Rules come from official Israeli sources:
- VAT 18% for tax points from 1.1.2025 (Government decision 1270).
- Allocation number thresholds (gov.il "Israel invoices" FAQ): 25,000 ILS (2024),
  20,000 (2025), 10,000 from 1.1.2026, 5,000 from 1.6.2026, before VAT.
- Payments to the State carry no VAT and no tax invoice (VAT Law sec. 1, "מלכ\"ר").
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

VAT_RATE = 0.18
TOTAL_TOLERANCE = 1.0  # ILS
VAT_TOLERANCE = 0.005  # +-0.5 percentage points of the subtotal

# (from date, threshold before VAT in ILS). Sorted, newest last. architecture.md D6.
ALLOCATION_THRESHOLDS = [
    (date(2024, 1, 1), 25_000),
    (date(2025, 1, 1), 20_000),
    (date(2026, 1, 1), 10_000),
    (date(2026, 6, 1), 5_000),
]

TAX_INVOICE_TYPES = {"tax_invoice", "tax_invoice_receipt"}
DOC_TYPES = TAX_INVOICE_TYPES | {"credit_note", "state_payment", "receipt"}


@dataclass
class CheckResult:
    status: str  # "approved" | "needs_review"
    reason: str | None = None

    @property
    def ok(self) -> bool:
        return self.status == "approved"


def parse_amount(text: str | float | int) -> float:
    """'₪1,240.00' -> 1240.0 ; '-350' -> -350.0"""
    if isinstance(text, (int, float)):
        return float(text)
    cleaned = text.replace("₪", "").replace("ILS", "").replace(",", "").strip()
    return float(cleaned)


def allocation_threshold(on: date) -> int | None:
    """Threshold before VAT for an invoice issued on `on`, or None before 2024."""
    current = None
    for start, value in ALLOCATION_THRESHOLDS:
        if on >= start:
            current = value
    return current


def check_invoice(inv: dict) -> CheckResult:
    """Return approved, or needs_review with exactly one reason (the first that fails)."""
    doc_type = inv.get("doc_type")
    if doc_type not in DOC_TYPES:
        return CheckResult("needs_review", "unknown_doc_type")

    subtotal = parse_amount(inv["subtotal"])
    vat = parse_amount(inv.get("vat", 0))
    total = parse_amount(inv["total"])
    issued = date.fromisoformat(inv["date"])

    if abs(subtotal + vat - total) > TOTAL_TOLERANCE:
        return CheckResult("needs_review", "totals_mismatch")

    if doc_type == "state_payment":
        # The State is not a dealer: VAT 0 is correct.
        return CheckResult("approved") if vat == 0 else CheckResult("needs_review", "vat_on_state_payment")

    if doc_type == "credit_note":
        if total >= 0:
            return CheckResult("needs_review", "credit_note_positive")
        return CheckResult("approved")

    if doc_type in TAX_INVOICE_TYPES:
        if subtotal > 0 and abs(vat / subtotal - VAT_RATE) > VAT_TOLERANCE:
            return CheckResult("needs_review", "vat_rate")
        threshold = allocation_threshold(issued)
        if threshold is not None and subtotal > threshold and not inv.get("allocation_no"):
            return CheckResult("needs_review", "missing_allocation_number")

    return CheckResult("approved")
