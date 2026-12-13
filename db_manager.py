import csv
from contextlib import contextmanager
import os
import sqlite3
from datetime import datetime, timezone

DEFAULT_CSV = os.path.join(os.path.dirname(__file__), "data", "transactions.csv")

class DatabaseManager:
    def __init__(self, db_path="data/card_disputes.db"):
        self.db_path = db_path
        # Set by AppController for the current Streamlit browser session.
        self.current_session_id = None
        folder = os.path.dirname(db_path)
        if folder:
            os.makedirs(folder, exist_ok=True)

    @contextmanager
    def _connect(self):
        """Yield a configured SQLite connection and always close it.

        sqlite3.Connection's built-in context manager commits or rolls back,
        but does not close the connection. Wrapping it here guarantees that
        every `with self._connect()` call releases its file handle.
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            with conn:
                yield conn
        finally:
            conn.close()

    def initialize(self):
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS transactions (
                    transaction_id TEXT PRIMARY KEY,
                    merchant TEXT NOT NULL,
                    transaction_date TEXT NOT NULL,
                    amount REAL NOT NULL,
                    status TEXT NOT NULL,
                    disputed INTEGER NOT NULL DEFAULT 0
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS disputes (
                    case_id TEXT PRIMARY KEY,
                    transaction_id TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    details TEXT,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(transaction_id) REFERENCES transactions(transaction_id)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS dispute_categories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id TEXT NOT NULL,
                    category TEXT NOT NULL,
                    details TEXT DEFAULT '',
                    added_at TEXT NOT NULL,
                    FOREIGN KEY(case_id) REFERENCES disputes(case_id) ON DELETE CASCADE,
                    UNIQUE(case_id, category)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    session_id TEXT,
                    event_type TEXT NOT NULL,
                    transaction_id TEXT,
                    case_id TEXT,
                    outcome TEXT NOT NULL,
                    details TEXT DEFAULT ''
                )
            """)
            count = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
            if count == 0 and os.path.exists(DEFAULT_CSV):
                with open(DEFAULT_CSV, newline="", encoding="utf-8") as handle:
                    for row in csv.DictReader(handle):
                        conn.execute(
                            "INSERT OR IGNORE INTO transactions VALUES (?, ?, ?, ?, ?, 0)",
                            (row["transaction_id"], row["merchant"], row["transaction_date"],
                             float(row["amount"]), row["status"])
                        )

            # Backward-compatible migration: copy each existing dispute.reason into
            # the new category table without changing the original case or transaction.
            old_cases = conn.execute("SELECT case_id, reason, details, created_at FROM disputes").fetchall()
            for case in old_cases:
                reason = (case["reason"] or "").strip()
                if reason:
                    conn.execute(
                        """INSERT OR IGNORE INTO dispute_categories
                           (case_id, category, details, added_at) VALUES (?, ?, ?, ?)""",
                        (case["case_id"], reason, case["details"] or "", case["created_at"])
                    )

    def log_event(self, event_type, outcome="SUCCESS", transaction_id=None,
                  case_id=None, details="", session_id=None):
        """Persist a concise application audit event; never store raw chat text."""
        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        if session_id is None:
            session_id = self.current_session_id
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO audit_logs
                   (timestamp, session_id, event_type, transaction_id, case_id, outcome, details)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (timestamp, session_id, event_type, transaction_id.upper() if transaction_id else None,
                 case_id.upper() if case_id else None, outcome.upper(), str(details)[:500])
            )

    def get_audit_logs(self, transaction_id=None, case_id=None, event_type=None,
                       outcome=None, limit=500):
        clauses, params = [], []
        if transaction_id:
            clauses.append("transaction_id = ?")
            params.append(transaction_id.strip().upper())
        if case_id:
            clauses.append("case_id = ?")
            params.append(case_id.strip().upper())
        if event_type and event_type != "All":
            clauses.append("event_type = ?")
            params.append(event_type)
        if outcome and outcome != "All":
            clauses.append("outcome = ?")
            params.append(outcome.upper())
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_logs" + where + " ORDER BY id DESC LIMIT ?",
                (*params, max(1, min(int(limit), 2000)))
            ).fetchall()
            return [dict(row) for row in rows]

    @staticmethod
    def _dict(row):
        return dict(row) if row else None

    def get_transaction(self, transaction_id):
        with self._connect() as conn:
            row = conn.execute(
                """SELECT t.*,
                          CASE WHEN t.disputed = 1 OR EXISTS (
                              SELECT 1 FROM disputes d WHERE d.transaction_id = t.transaction_id
                          ) THEN 1 ELSE 0 END AS has_dispute
                   FROM transactions t WHERE t.transaction_id = ?""",
                (transaction_id.upper(),)
            ).fetchone()
            result = self._dict(row)
            if result:
                result["disputed"] = bool(result.pop("has_dispute"))
                case_row = conn.execute(
                    "SELECT case_id FROM disputes WHERE transaction_id = ? ORDER BY created_at DESC LIMIT 1",
                    (result["transaction_id"],)
                ).fetchone()
                associated_case_id = case_row["case_id"] if case_row else None
            else:
                associated_case_id = None
        self.log_event("transaction_lookup", "SUCCESS" if result else "NOT_FOUND",
                       transaction_id=transaction_id, case_id=associated_case_id,
                       details="Lookup by transaction ID")
        return result

    def find_transaction_by_merchant(self, text):
        value = (text or "").strip().lower()
        if not value:
            return None
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT t.*,
                          CASE WHEN t.disputed = 1 OR EXISTS (
                              SELECT 1 FROM disputes d WHERE d.transaction_id = t.transaction_id
                          ) THEN 1 ELSE 0 END AS has_dispute
                   FROM transactions t ORDER BY t.transaction_date DESC"""
            ).fetchall()
        for row in rows:
            merchant = row["merchant"].lower()
            if merchant in value or value in merchant:
                result = self._dict(row)
                result["disputed"] = bool(result.pop("has_dispute"))
                existing_case = self.get_case_by_transaction(result["transaction_id"])
                self.log_event("transaction_lookup", "SUCCESS", transaction_id=result["transaction_id"],
                               case_id=existing_case["case_id"] if existing_case else None,
                               details="Lookup by merchant name")
                return result
        self.log_event("transaction_lookup", "NOT_FOUND", details="Lookup by merchant name")
        return None

    def create_dispute(self, transaction_id, reason, details=""):
        failure = None
        with self._connect() as conn:
            row = conn.execute(
                "SELECT disputed FROM transactions WHERE transaction_id = ?", (transaction_id.upper(),)
            ).fetchone()
            if not row:
                failure = ("FAILED", None, "Transaction does not exist")
            else:
                existing_case = conn.execute(
                    "SELECT case_id FROM disputes WHERE transaction_id = ? ORDER BY created_at DESC LIMIT 1",
                    (transaction_id.upper(),)
                ).fetchone()
                if row["disputed"] or existing_case:
                    case_id = existing_case["case_id"] if existing_case else None
                    message = "Transaction already has a dispute"
                    if case_id:
                        message += f" (existing case: {case_id})"
                    failure = ("REJECTED", case_id, message)
                else:
                    next_number = conn.execute("SELECT COUNT(*) FROM disputes").fetchone()[0] + 1
                    case_id = f"DSP{next_number:06d}"
                    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
                    conn.execute(
                        "INSERT INTO disputes VALUES (?, ?, ?, ?, ?, ?)",
                        (case_id, transaction_id.upper(), reason, details, "Submitted for review", created_at)
                    )
                    conn.execute(
                        """INSERT OR IGNORE INTO dispute_categories
                           (case_id, category, details, added_at) VALUES (?, ?, ?, ?)""",
                        (case_id, reason, details or "", created_at)
                    )
                    conn.execute(
                        "UPDATE transactions SET disputed = 1 WHERE transaction_id = ?", (transaction_id.upper(),)
                    )
        if failure:
            outcome, failed_case_id, message = failure
            self.log_event("dispute_creation", outcome, transaction_id=transaction_id,
                           case_id=failed_case_id, details=message)
            raise ValueError(message)
        self.log_event("dispute_creation", "SUCCESS", transaction_id=transaction_id,
                       case_id=case_id, details="Mock dispute case created")
        return {
            "case_id": case_id, "transaction_id": transaction_id.upper(),
            "reason": reason, "details": details,
            "status": "Submitted for review", "created_at": created_at,
            "categories": [reason],
        }

    def get_case(self, case_id):
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM disputes WHERE case_id = ?", (case_id.upper(),)
            ).fetchone()
            case = self._dict(row)
            if case:
                cats = conn.execute(
                    """SELECT category, details, added_at FROM dispute_categories
                       WHERE case_id = ? ORDER BY id""", (case_id.upper(),)
                ).fetchall()
                case["categories"] = [dict(item) for item in cats]
            return case

    def get_case_by_transaction(self, transaction_id):
        with self._connect() as conn:
            row = conn.execute(
                """SELECT * FROM disputes WHERE transaction_id = ?
                   ORDER BY created_at DESC LIMIT 1""", (transaction_id.upper(),)
            ).fetchone()
            if not row:
                return None
            case = self._dict(row)
            cats = conn.execute(
                """SELECT category, details, added_at FROM dispute_categories
                   WHERE case_id = ? ORDER BY id""", (case["case_id"],)
            ).fetchall()
            case["categories"] = [dict(item) for item in cats]
            return case

    def add_dispute_category(self, case_id, category, details=""):
        case_id = case_id.upper()
        category = category.strip().lower()
        result = None
        with self._connect() as conn:
            case = conn.execute(
                "SELECT case_id, transaction_id, status FROM disputes WHERE case_id = ?", (case_id,)
            ).fetchone()
            if not case:
                raise ValueError("Dispute case does not exist")
            existing = conn.execute(
                "SELECT 1 FROM dispute_categories WHERE case_id = ? AND category = ?",
                (case_id, category)
            ).fetchone()
            if existing:
                result = {"added": False, "duplicate": True, "case_id": case_id,
                          "category": category, "status": case["status"]}
            else:
                added_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
                conn.execute(
                    """INSERT INTO dispute_categories
                       (case_id, category, details, added_at) VALUES (?, ?, ?, ?)""",
                    (case_id, category, details or "", added_at)
                )
                result = {"added": True, "duplicate": False, "case_id": case_id,
                          "category": category, "status": case["status"]}
        self.log_event("category_addition", "REJECTED" if result["duplicate"] else "SUCCESS",
                       transaction_id=case["transaction_id"], case_id=case_id,
                       details=("Duplicate category prevented: " if result["duplicate"]
                                else "Category added: ") + category)
        return result


    def update_case_status(self, case_id, status):
        """Update an existing mock case status and record the change in audit history."""
        case_id = (case_id or "").strip().upper()
        status = (status or "").strip().title()
        if status not in {"Closed", "Cancelled"}:
            raise ValueError("Unsupported case status")
        with self._connect() as conn:
            case = conn.execute(
                "SELECT case_id, transaction_id, status FROM disputes WHERE case_id = ?",
                (case_id,)
            ).fetchone()
            if not case:
                return None
            previous_status = case["status"]
            if previous_status in {"Closed", "Cancelled"}:
                return {"case_id": case_id, "transaction_id": case["transaction_id"],
                        "status": previous_status, "previous_status": previous_status,
                        "changed": False}
            conn.execute("UPDATE disputes SET status = ? WHERE case_id = ?", (status, case_id))
        self.log_event(
            "case_status_update", "SUCCESS", transaction_id=case["transaction_id"],
            case_id=case_id, details=f"Case status changed from {previous_status} to {status}"
        )
        return {"case_id": case_id, "transaction_id": case["transaction_id"],
                "status": status, "previous_status": previous_status, "changed": True}

    def get_case_categories(self, case_id):
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT category, details, added_at FROM dispute_categories
                   WHERE case_id = ? ORDER BY id""", (case_id.upper(),)
            ).fetchall()
            return [dict(row) for row in rows]
