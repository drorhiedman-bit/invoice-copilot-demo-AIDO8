"""Layer 4 · Tools: the agent's hands. Each is a read or a write on the store."""
from __future__ import annotations

from copilot.store import Store

TOOLS = [
    {
        "name": "expense_query",
        "description": "Read. Sum of invoice totals for a supplier (optional, partial name) between two dates, inclusive. "
                       "Returns total_ils, count and the document numbers counted. Credit notes reduce the sum.",
        "input_schema": {
            "type": "object",
            "properties": {
                "supplier": {"type": "string", "description": "Partial supplier name, e.g. 'Electric'. Omit for all suppliers."},
                "date_from": {"type": "string", "description": "YYYY-MM-DD"},
                "date_to": {"type": "string", "description": "YYYY-MM-DD"},
            },
            "required": ["date_from", "date_to"],
        },
    },
    {
        "name": "log_invoice",
        "description": "Write. Save one invoice. The system checks it and returns status (approved / needs_review) and reason.",
        "input_schema": {
            "type": "object",
            "properties": {
                "supplier": {"type": "string"},
                "dealer_no": {"type": "string", "description": "9-digit dealer number of the supplier"},
                "doc_no": {"type": "string", "description": "Document number (not the dealer or allocation number)"},
                "doc_type": {"type": "string", "enum": ["tax_invoice", "tax_invoice_receipt", "credit_note", "state_payment", "receipt"]},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
                "subtotal": {"type": "number"},
                "vat": {"type": "number"},
                "total": {"type": "number"},
                "allocation_no": {"type": "string", "description": "9-digit allocation number if printed, else omit"},
            },
            "required": ["supplier", "dealer_no", "doc_no", "doc_type", "date", "subtotal", "vat", "total"],
        },
    },
    {
        "name": "list_needs_review",
        "description": "Read. All invoices waiting for review, oldest first, with the reason.",
        "input_schema": {"type": "object", "properties": {}},
    },
]


def run_tool(store: Store, name: str, args: dict) -> dict:
    if name == "expense_query":
        return store.expense_sum(args.get("supplier"), args["date_from"], args["date_to"])
    if name == "log_invoice":
        return store.save_invoice(args)
    if name == "list_needs_review":
        return {"items": store.list_needs_review()}
    return {"error": f"unknown tool: {name}"}
