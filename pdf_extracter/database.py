import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from .models import InvoiceData


class InvoiceDB:
    def __init__(self, db_path: str | Path = "data/invoices.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        with self._conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS invoices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    invoice_no TEXT,
                    invoice_date TEXT,
                    gstin TEXT,
                    vehicle_no TEXT,
                    party_name TEXT,
                    origin TEXT,
                    destination TEXT,
                    amount REAL,
                    source_file TEXT,
                    extracted_at TEXT,
                    UNIQUE(invoice_no, source_file)
                )
            """)

    def _conn(self):
        return sqlite3.connect(str(self.db_path))

    def is_duplicate(self, invoice_no: str, source_file: str = "") -> bool:
        if not invoice_no:
            return False
        with self._conn() as conn:
            row = conn.execute(
                "SELECT 1 FROM invoices WHERE invoice_no = ?",
                (invoice_no,),
            ).fetchone()
            return row is not None

    def find_duplicates(self, invoice_no: str) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                """SELECT invoice_no, invoice_date, party_name, amount,
                          source_file, extracted_at
                   FROM invoices WHERE invoice_no = ?""",
                (invoice_no,),
            ).fetchall()
        return [
            {
                "invoice_no": r[0],
                "invoice_date": r[1],
                "party_name": r[2],
                "amount": r[3],
                "source_file": r[4],
                "extracted_at": r[5],
            }
            for r in rows
        ]

    def save(self, data: InvoiceData, source_file: str = "") -> bool:
        if data.invoice_no and self.is_duplicate(data.invoice_no, source_file):
            return False
        with self._conn() as conn:
            try:
                conn.execute(
                    """INSERT INTO invoices
                       (invoice_no, invoice_date, gstin, vehicle_no,
                        party_name, origin, destination, amount,
                        source_file, extracted_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        data.invoice_no,
                        data.invoice_date,
                        data.gstin,
                        data.vehicle_no,
                        data.party_name,
                        data.origin,
                        data.destination,
                        float(data.amount) if data.amount else None,
                        source_file,
                        datetime.now().isoformat(),
                    ),
                )
                return True
            except sqlite3.IntegrityError:
                return False

    def search(self, query: str, limit: int = 100) -> list[dict]:
        q = f"%{query}%"
        with self._conn() as conn:
            rows = conn.execute(
                """SELECT id, invoice_no, invoice_date, gstin, vehicle_no,
                          party_name, origin, destination, amount,
                          source_file, extracted_at
                   FROM invoices
                   WHERE invoice_no LIKE ? OR party_name LIKE ?
                      OR gstin LIKE ? OR vehicle_no LIKE ?
                      OR origin LIKE ? OR destination LIKE ?
                   ORDER BY extracted_at DESC LIMIT ?""",
                (q, q, q, q, q, q, limit),
            ).fetchall()
        return [
            {
                "id": r[0],
                "invoice_no": r[1],
                "invoice_date": r[2],
                "gstin": r[3],
                "vehicle_no": r[4],
                "party_name": r[5],
                "origin": r[6],
                "destination": r[7],
                "amount": r[8],
                "source_file": r[9],
                "extracted_at": r[10],
            }
            for r in rows
        ]

    def get_all(self, limit: int = 100) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                """SELECT id, invoice_no, invoice_date, gstin, vehicle_no,
                          party_name, origin, destination, amount,
                          source_file, extracted_at
                   FROM invoices ORDER BY extracted_at DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        return [
            {
                "id": r[0],
                "invoice_no": r[1],
                "invoice_date": r[2],
                "gstin": r[3],
                "vehicle_no": r[4],
                "party_name": r[5],
                "origin": r[6],
                "destination": r[7],
                "amount": r[8],
                "source_file": r[9],
                "extracted_at": r[10],
            }
            for r in rows
        ]

    def get_stats(self) -> dict:
        with self._conn() as conn:
            total = conn.execute("SELECT COUNT(*) FROM invoices").fetchone()[0]
            missing_gstin = conn.execute(
                "SELECT COUNT(*) FROM invoices WHERE gstin IS NULL"
            ).fetchone()[0]
            missing_vehicle = conn.execute(
                "SELECT COUNT(*) FROM invoices WHERE vehicle_no IS NULL"
            ).fetchone()[0]
            total_amount = conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM invoices"
            ).fetchone()[0]
        return {
            "total_invoices": total,
            "missing_gstin": missing_gstin,
            "missing_vehicle": missing_vehicle,
            "total_amount": total_amount,
        }

    def delete(self, invoice_id: int) -> bool:
        with self._conn() as conn:
            cursor = conn.execute("DELETE FROM invoices WHERE id = ?", (invoice_id,))
            return cursor.rowcount > 0
