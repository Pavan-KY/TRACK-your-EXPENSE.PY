"""SQLite persistence, schema migrations, and analytics queries for ExpensePro."""

from __future__ import annotations

import csv
import os
import re
import sqlite3
from datetime import datetime, timedelta
from typing import Any

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "expenses.db")

CATEGORIES = [
    "Food",
    "Travel",
    "Shopping",
    "Bills",
    "Education",
    "Health",
    "Entertainment",
    "Other",
]

PAYMENT_METHODS = [
    "UPI",
    "Credit Card",
    "Debit Card",
    "Net Banking",
    "Cash",
]

DEFAULT_BUDGETS = {
    "Overall": 50000.0,
    "Food": 10000.0,
    "Travel": 8000.0,
    "Shopping": 12000.0,
    "Bills": 10000.0,
    "Education": 5000.0,
    "Health": 4000.0,
    "Entertainment": 3000.0,
    "Other": 3000.0,
}


def parse_amount(raw: str) -> float:
    """Parse an amount string allowing optional currency symbol and commas."""
    cleaned = raw.strip().replace("₹", "").replace(",", "").replace(" ", "")
    val = float(cleaned)
    if val <= 0:
        raise ValueError("Amount must be greater than zero.")
    return val


def normalize_date(raw: str) -> str:
    """Parse common date formats and return canonical YYYY-MM-DD."""
    text = raw.strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    raise ValueError("Use YYYY-MM-DD or DD-MM-YYYY format.")


def format_inr(amount: float) -> str:
    """Format a numeric amount in Indian Rupee notation (e.g. ₹1,00,000.00)."""
    negative = amount < 0
    amount = abs(float(amount))
    integer_part, decimal_part = f"{amount:.2f}".split(".")

    if len(integer_part) <= 3:
        formatted_int = integer_part
    else:
        last_three = integer_part[-3:]
        rest = integer_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        formatted_int = ",".join(reversed(groups)) + "," + last_three

    prefix = "-₹" if negative else "₹"
    return f"{prefix}{formatted_int}.{decimal_part}"


class ExpenseDB:
    """Manages SQLite database operations for expenses and monthly budgets."""

    def __init__(self, db_path: str = DB_PATH) -> None:
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        cur = self.conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                date TEXT NOT NULL,
                payment_method TEXT DEFAULT 'UPI',
                note TEXT DEFAULT ''
            )
            """
        )

        existing_cols = {
            row["name"]
            for row in cur.execute("PRAGMA table_info(expenses)").fetchall()
        }
        if "payment_method" not in existing_cols:
            cur.execute(
                "ALTER TABLE expenses ADD COLUMN payment_method TEXT DEFAULT 'Cash'"
            )
        if "note" not in existing_cols:
            cur.execute("ALTER TABLE expenses ADD COLUMN note TEXT DEFAULT ''")

        # Normalize any unpadded dates (e.g. 2026-12-6 -> 2026-12-06)
        rows = cur.execute("SELECT id, date FROM expenses").fetchall()
        for row in rows:
            raw_d = str(row["date"] or "").strip()
            if re.fullmatch(r"\d{4}-\d{1,2}-\d{1,2}", raw_d) and len(raw_d) != 10:
                try:
                    norm_d = normalize_date(raw_d)
                    cur.execute(
                        "UPDATE expenses SET date = ? WHERE id = ?",
                        (norm_d, row["id"]),
                    )
                except ValueError:
                    pass

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS budgets (
                category TEXT PRIMARY KEY,
                monthly_limit REAL NOT NULL
            )
            """
        )

        budget_count = cur.execute("SELECT COUNT(*) FROM budgets").fetchone()[0]
        if budget_count == 0:
            cur.executemany(
                "INSERT INTO budgets (category, monthly_limit) VALUES (?, ?)",
                list(DEFAULT_BUDGETS.items()),
            )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def add_expense(
        self,
        amount: float,
        category: str,
        date_str: str,
        payment_method: str = "UPI",
        note: str = "",
    ) -> int:
        norm_date = normalize_date(date_str)
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO expenses (amount, category, date, payment_method, note)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                float(amount),
                category.strip(),
                norm_date,
                payment_method.strip() or "UPI",
                note.strip(),
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def update_expense(
        self,
        expense_id: int,
        amount: float,
        category: str,
        date_str: str,
        payment_method: str,
        note: str,
    ) -> None:
        norm_date = normalize_date(date_str)
        self.conn.execute(
            """
            UPDATE expenses
            SET amount = ?, category = ?, date = ?, payment_method = ?, note = ?
            WHERE id = ?
            """,
            (
                float(amount),
                category.strip(),
                norm_date,
                payment_method.strip() or "UPI",
                note.strip(),
                int(expense_id),
            ),
        )
        self.conn.commit()

    def delete_expenses(self, expense_ids: list[int]) -> None:
        if not expense_ids:
            return
        placeholders = ",".join("?" for _ in expense_ids)
        self.conn.execute(
            f"DELETE FROM expenses WHERE id IN ({placeholders})",
            [int(eid) for eid in expense_ids],
        )
        self.conn.commit()

    def get_expense_by_id(self, expense_id: int) -> dict[str, Any] | None:
        row = self.conn.execute(
            """
            SELECT id, amount, category, date,
                   COALESCE(NULLIF(payment_method, ''), 'Cash') AS payment_method,
                   COALESCE(note, '') AS note
            FROM expenses WHERE id = ?
            """,
            (int(expense_id),),
        ).fetchone()
        return dict(row) if row else None

    def get_distinct_months(self) -> list[str]:
        rows = self.conn.execute(
            """
            SELECT DISTINCT substr(date, 1, 7) AS ym
            FROM expenses
            WHERE length(date) >= 7
            ORDER BY ym DESC
            """
        ).fetchall()
        return [r["ym"] for r in rows if r["ym"]]

    def get_all_categories(self) -> list[str]:
        rows = self.conn.execute(
            "SELECT DISTINCT category FROM expenses ORDER BY category"
        ).fetchall()
        merged = list(CATEGORIES)
        for r in rows:
            cat = r["category"]
            if cat and cat not in merged:
                merged.append(cat)
        return merged

    def fetch_expenses(
        self,
        search: str = "",
        category: str = "All",
        period: str = "All Time",
        sort_by: str = "date",
        sort_desc: bool = True,
    ) -> list[dict[str, Any]]:
        query = """
            SELECT id,
                   amount,
                   category,
                   date,
                   COALESCE(NULLIF(payment_method, ''), 'Cash') AS payment_method,
                   COALESCE(note, '') AS note
            FROM expenses
            WHERE 1=1
        """
        params: list[Any] = []

        if category and category != "All":
            query += " AND category = ?"
            params.append(category)

        today = datetime.now().date()
        if period == "This Month":
            query += " AND substr(date, 1, 7) = ?"
            params.append(today.strftime("%Y-%m"))
        elif period == "Last 30 Days":
            cutoff = (today - timedelta(days=30)).strftime("%Y-%m-%d")
            query += " AND date >= ?"
            params.append(cutoff)
        elif period == "This Year":
            query += " AND substr(date, 1, 4) = ?"
            params.append(today.strftime("%Y"))
        elif period and period != "All Time":
            query += " AND substr(date, 1, 7) = ?"
            params.append(period)

        raw_search = search.strip()
        if raw_search:
            like = f"%{raw_search}%"
            num_clean = raw_search.replace("₹", "").replace(",", "").strip()
            num_like = f"%{num_clean}%" if num_clean else like
            query += (
                " AND (category LIKE ? OR date LIKE ? OR COALESCE(note, '') LIKE ? "
                "OR COALESCE(payment_method, '') LIKE ? OR CAST(amount AS TEXT) LIKE ? "
                "OR REPLACE(CAST(amount AS TEXT), '.0', '') LIKE ?)"
            )
            params.extend([like, like, like, like, num_like, num_like])

        allowed_sorts = {
            "id": "id",
            "amount": "amount",
            "category": "category",
            "date": "date",
            "payment_method": "payment_method",
            "note": "note",
        }
        sort_col = allowed_sorts.get(sort_by, "date")
        direction = "DESC" if sort_desc else "ASC"
        query += f" ORDER BY {sort_col} {direction}, id DESC"

        rows = self.conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    def get_summary_stats(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        total = sum(float(r["amount"]) for r in rows)
        count = len(rows)
        avg = total / count if count else 0.0
        highest = max((float(r["amount"]) for r in rows), default=0.0)

        cat_totals: dict[str, float] = {}
        for r in rows:
            cat = r["category"]
            cat_totals[cat] = cat_totals.get(cat, 0.0) + float(r["amount"])

        if cat_totals:
            top_cat = max(cat_totals, key=lambda k: cat_totals[k])
            top_cat_amount = cat_totals[top_cat]
            top_cat_pct = (top_cat_amount / total * 100.0) if total > 0 else 0.0
        else:
            top_cat = "—"
            top_cat_amount = 0.0
            top_cat_pct = 0.0

        now = datetime.now()
        this_ym = now.strftime("%Y-%m")
        first_of_month = now.replace(day=1)
        prev_ym = (first_of_month - timedelta(days=1)).strftime("%Y-%m")

        this_month_total = self.conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE substr(date, 1, 7) = ?",
            (this_ym,),
        ).fetchone()[0]
        last_month_total = self.conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE substr(date, 1, 7) = ?",
            (prev_ym,),
        ).fetchone()[0]

        overall_budget = self.get_budget("Overall")

        return {
            "total": total,
            "count": count,
            "avg": avg,
            "highest": highest,
            "top_category": top_cat,
            "top_category_amount": top_cat_amount,
            "top_category_pct": top_cat_pct,
            "this_month_total": float(this_month_total or 0.0),
            "last_month_total": float(last_month_total or 0.0),
            "overall_budget": overall_budget,
            "category_totals": cat_totals,
        }

    def get_monthly_trend(self, limit: int = 8) -> list[tuple[str, float]]:
        rows = self.conn.execute(
            """
            SELECT substr(date, 1, 7) AS ym, COALESCE(SUM(amount), 0) AS total
            FROM expenses
            WHERE length(date) >= 7
            GROUP BY ym
            ORDER BY ym DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [(r["ym"], float(r["total"])) for r in reversed(rows)]

    def get_budgets(self) -> dict[str, float]:
        rows = self.conn.execute(
            "SELECT category, monthly_limit FROM budgets"
        ).fetchall()
        return {r["category"]: float(r["monthly_limit"]) for r in rows}

    def get_budget(self, category: str) -> float:
        row = self.conn.execute(
            "SELECT monthly_limit FROM budgets WHERE category = ?",
            (category,),
        ).fetchone()
        if row:
            return float(row["monthly_limit"])
        return DEFAULT_BUDGETS.get(category, 5000.0)

    def set_budget(self, category: str, monthly_limit: float) -> None:
        self.conn.execute(
            """
            INSERT INTO budgets (category, monthly_limit)
            VALUES (?, ?)
            ON CONFLICT(category) DO UPDATE SET monthly_limit = excluded.monthly_limit
            """,
            (category, float(monthly_limit)),
        )
        self.conn.commit()

    def get_month_category_spend(self, ym: str | None = None) -> dict[str, float]:
        if ym is None:
            ym = datetime.now().strftime("%Y-%m")
        rows = self.conn.execute(
            """
            SELECT category, COALESCE(SUM(amount), 0) AS total
            FROM expenses
            WHERE substr(date, 1, 7) = ?
            GROUP BY category
            """,
            (ym,),
        ).fetchall()
        return {r["category"]: float(r["total"]) for r in rows}

    @staticmethod
    def export_csv(rows: list[dict[str, Any]], filepath: str) -> None:
        fieldnames = ["id", "date", "category", "payment_method", "amount", "note"]
        with open(filepath, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            for r in rows:
                writer.writerow({k: r.get(k, "") for k in fieldnames})
