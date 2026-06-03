from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Optional

from pydantic import BaseModel, field_validator, model_validator


class ExtractionSource(str, Enum):
    PDFPLUMBER = "pdfplumber"
    PYMUPDF = "pymupdf"


class InvoiceData(BaseModel):
    invoice_no: Optional[str] = None
    invoice_date: Optional[str] = None
    gstin: Optional[str] = None
    vehicle_no: Optional[str] = None
    party_name: Optional[str] = None
    origin: Optional[str] = None
    destination: Optional[str] = None
    amount: Optional[Decimal] = None
    raw_text: str = ""
    extraction_source: Optional[ExtractionSource] = None
    missing_fields: list[str] = []

    @field_validator("amount", mode="before")
    def parse_amount(cls, v):
        if isinstance(v, str):
            cleaned = v.replace(",", "").replace(" ", "").strip()
            try:
                return Decimal(cleaned)
            except Exception:
                return None
        return v

    @model_validator(mode="after")
    def detect_missing_fields(self):
        required = ["invoice_no", "invoice_date", "gstin", "vehicle_no", "party_name", "amount"]
        for field in required:
            if getattr(self, field) is None:
                self.missing_fields.append(field)
        return self

    @property
    def completeness_pct(self) -> float:
        required = ["invoice_no", "invoice_date", "gstin", "vehicle_no", "party_name", "amount"]
        present = sum(1 for f in required if getattr(self, f) is not None)
        return round((present / len(required)) * 100, 1)

    def to_dict(self) -> dict:
        return {
            "invoice_no": self.invoice_no,
            "invoice_date": self.invoice_date,
            "gstin": self.gstin,
            "vehicle_no": self.vehicle_no,
            "party_name": self.party_name,
            "origin": self.origin,
            "destination": self.destination,
            "amount": float(self.amount) if self.amount else None,
        }
