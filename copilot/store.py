"""Storage. SQLite locally and in tests, Postgres in production, same SQL (architecture.md D3)."""
from __future__ import annotations

import sqlite3

from copilot.checks import check_invoice, parse_amount

SCHEMA = """
CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY,
    supplier TEXT NOT NULL,
    dealer_no TEXT NOT NULL,
    doc_no TEXT NOT NULL,
    doc_type TEXT NOT NULL,
    date TEXT NOT NULL,
    subtotal REAL NOT NULL,
    vat REAL NOT NULL,
    total REAL NOT NULL,
    allocation_no TEXT,
    status TEXT NOT NULL,
    reason TEXT,
    UNIQUE (dealer_no, doc_no)
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY,
    user TEXT,
    model TEXT,
    input_tokens INTEGER,
    output_tokens INTEGER,
    cost_usd REAL,
    tool_calls INTEGER,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


class Store:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    # --- invoices ---------------------------------------------------------
    def save_invoice(self, inv: dict) -> dict:
        """Run the checks and save once. Returns {saved, duplicate, status, reason}."""
        result = check_invoice(inv)
        try:
            self.db.execute(
                """INSERT INTO invoices (supplier, dealer_no, doc_no, doc_type, date,
                       subtotal, vat, total, allocation_no, status, reason)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    inv["supplier"], str(inv["dealer_no"]), str(inv["doc_no"]), inv["doc_type"], inv["date"],
                    parse_amount(inv["subtotal"]), parse_amount(inv.get("vat", 0)), parse_amount(inv["total"]),
                    inv.get("allocation_no"), result.status, result.reason,
                ),
            )
            self.db.commit()
        except sqlite3.IntegrityError:
            return {"saved": False, "duplicate": True, "status": None, "reason": "duplicate"}
        return {"saved": True, "duplicate": False, "status": result.status, "reason": result.reason}

    def expense_sum(self, supplier: str | None, date_from: str, date_to: str) -> dict:
        """Sum of totals (credit notes reduce it) for a supplier and period, with the docs counted."""
        sql = "SELECT doc_no, total FROM invoices WHERE date BETWEEN ? AND ?"
        args: list = [date_from, date_to]
        if supplier:
            sql += " AND supplier LIKE ?"
            args.append(f"%{supplier}%")
        rows = self.db.execute(sql + " ORDER BY date", args).fetchall()
        return {
            "supplier": supplier,
            "from": date_from,
            "to": date_to,
            "total_ils": round(sum(r["total"] for r in rows), 2),
            "count": len(rows),
            "doc_nos": [r["doc_no"] for r in rows],
        }

    def list_needs_review(self) -> list[dict]:
        rows = self.db.execute(
            "SELECT supplier, doc_no, date, total, reason FROM invoices "
            "WHERE status = 'needs_review' ORDER BY date, id"
        ).fetchall()
        return [dict(r) for r in rows]

    def count_invoices(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM invoices").fetchone()[0]

    # --- runs -------------------------------------------------------------
    def record_run(self, user: str, model: str, input_tokens: int, output_tokens: int,
                   cost_usd: float, tool_calls: int) -> None:
        self.db.execute(
            "INSERT INTO runs (user, model, input_tokens, output_tokens, cost_usd, tool_calls) VALUES (?,?,?,?,?,?)",
            (user, model, input_tokens, output_tokens, cost_usd, tool_calls),
        )
        self.db.commit()

    def count_runs(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
