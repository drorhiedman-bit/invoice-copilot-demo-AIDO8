"""Weekly digest (#9). No model call: the list is data, the wording is fixed."""
from copilot.store import Store

REASONS = {
    "totals_mismatch": "subtotal + VAT does not equal the total",
    "vat_rate": "VAT is not 18% of the subtotal",
    "missing_allocation_number": "allocation number missing above the threshold",
    "credit_note_positive": "credit note with a positive amount",
    "vat_on_state_payment": "VAT charged on a payment to the State",
    "unknown_doc_type": "unknown document type",
}


def build_digest(store: Store) -> str:
    items = store.list_needs_review()
    if not items:
        return "Weekly digest: nothing waiting for review."
    lines = [f"Weekly digest: {len(items)} invoice(s) waiting for review, oldest first:"]
    for i in items:
        lines.append(f"- {i['date']} · {i['supplier']} · doc {i['doc_no']} · ₪{i['total']:,.2f} · "
                     f"{REASONS.get(i['reason'], i['reason'])}")
    return "\n".join(lines)
