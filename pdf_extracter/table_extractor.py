from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Optional

import pdfplumber

from .logger import get_logger

log = get_logger("table_extractor")


@dataclass
class LineItem:
    description: Optional[str] = None
    hsn: Optional[str] = None
    quantity: Optional[Decimal] = None
    unit: Optional[str] = None
    rate: Optional[Decimal] = None
    amount: Optional[Decimal] = None

    def to_dict(self) -> dict:
        return {
            "description": self.description,
            "hsn": self.hsn,
            "quantity": float(self.quantity) if self.quantity else None,
            "unit": self.unit,
            "rate": float(self.rate) if self.rate else None,
            "amount": float(self.amount) if self.amount else None,
        }


@dataclass
class TableResult:
    items: list[LineItem] = field(default_factory=list)
    total: Optional[Decimal] = None
    table_count: int = 0

    @property
    def item_count(self) -> int:
        return len(self.items)

    def to_dict(self) -> dict:
        return {
            "items": [i.to_dict() for i in self.items],
            "total": float(self.total) if self.total else None,
            "item_count": self.item_count,
        }


def _clean_cell(text: Optional[str]) -> Optional[str]:
    if text is None:
        return None
    cleaned = text.strip()
    return cleaned if cleaned else None


def _parse_decimal(val: Optional[str]) -> Optional[Decimal]:
    if val is None:
        return None
    cleaned = val.strip().replace(",", "").replace(" ", "")
    if not cleaned:
        return None
    try:
        return Decimal(cleaned)
    except Exception:
        return None


def extract_tables(pdf_path: str | Path) -> list[list[list[Optional[str]]]]:
    tables = []
    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages):
            page_tables = page.extract_tables()
            for table in page_tables:
                cleaned = []
                for row in table:
                    cleaned.append([_clean_cell(c) for c in row])
                tables.append(cleaned)
                log.debug("Found table on page %d: %d rows", page_num + 1, len(table))
    return tables


TOTAL_KEYWORDS = ["total", "grand total", "net total", "invoice total", "amount payable"]


def parse_line_items(tables: list[list[list[Optional[str]]]]) -> TableResult:
    result = TableResult(table_count=len(tables))

    for table in tables:
        if not table or len(table) < 2:
            continue

        header = [ (h or "").strip().lower() for h in table[0] ]
        col_map = _map_header_columns(header)

        if not col_map.get("amount") and not col_map.get("description"):
            continue

        for row in table[1:]:
            first_cell = (row[0] or "").strip().lower() if row else ""
            if not first_cell:
                continue
            if any(kw in first_cell for kw in TOTAL_KEYWORDS):
                amt_cell = row[col_map["amount"]] if col_map.get("amount") is not None and col_map["amount"] < len(row) else None
                parsed = _parse_decimal(amt_cell)
                if parsed is not None:
                    result.total = parsed
                continue

            item = LineItem()
            if col_map.get("description") is not None and col_map["description"] < len(row):
                item.description = _clean_cell(row[col_map["description"]])
            if col_map.get("hsn") is not None and col_map["hsn"] < len(row):
                item.hsn = _clean_cell(row[col_map["hsn"]])
            if col_map.get("quantity") is not None and col_map["quantity"] < len(row):
                item.quantity = _parse_decimal(row[col_map["quantity"]])
            if col_map.get("unit") is not None and col_map["unit"] < len(row):
                item.unit = _clean_cell(row[col_map["unit"]])
            if col_map.get("rate") is not None and col_map["rate"] < len(row):
                item.rate = _parse_decimal(row[col_map["rate"]])
            if col_map.get("amount") is not None and col_map["amount"] < len(row):
                item.amount = _parse_decimal(row[col_map["amount"]])

            if any(v is not None for v in [item.description, item.amount]):
                result.items.append(item)

    return result


def _map_header_columns(header: list[str]) -> dict[str, int]:
    col_map: dict[str, int] = {}
    for i, h in enumerate(header):
        h_lower = h.lower().strip()
        if any(kw in h_lower for kw in ["description", "particulars", "item", "product", "goods", "details"]):
            col_map["description"] = i
        elif any(kw in h_lower for kw in ["hsn", "sac", "code"]):
            col_map["hsn"] = i
        elif any(kw in h_lower for kw in ["qty", "quantity", "no.", "nos"]):
            col_map["quantity"] = i
        elif h_lower in ("unit", "uom", "uom."):
            col_map["unit"] = i
        elif any(kw in h_lower for kw in ["rate", "price", "unit price", "amount/unit"]):
            col_map["rate"] = i
        elif any(kw in h_lower for kw in ["amount", "total", "value", "net amount"]):
            col_map["amount"] = i
    return col_map


def extract_and_parse(pdf_path: str | Path) -> TableResult:
    tables = extract_tables(pdf_path)
    return parse_line_items(tables)
