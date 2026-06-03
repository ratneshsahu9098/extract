import re
from typing import Optional

from .models import InvoiceData


def validate_gstin(gstin: Optional[str]) -> tuple[bool, str]:
    if not gstin:
        return False, "GSTIN is missing"
    pattern = r"^\d{2}[A-Z]{5}\d{4}[A-Z]{1}\d[Z]{1}[A-Z\d]{1}$"
    if re.match(pattern, gstin):
        return True, "Valid GSTIN"
    return False, f"Invalid GSTIN format: {gstin}"


def validate_vehicle_no(vehicle_no: Optional[str]) -> tuple[bool, str]:
    if not vehicle_no:
        return False, "Vehicle number is missing"
    pattern = r"^[A-Z]{2}-\d{2}-[A-Z]{1,2}-\d{4}$"
    if re.match(pattern, vehicle_no):
        return True, "Valid vehicle number"
    return False, f"Invalid vehicle number format: {vehicle_no}"


def validate_date(date_str: Optional[str]) -> tuple[bool, str]:
    if not date_str:
        return False, "Date is missing"
    from datetime import datetime
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y"):
        try:
            datetime.strptime(date_str, fmt)
            return True, "Valid date"
        except ValueError:
            continue
    return False, f"Invalid date format: {date_str}"


def validate_invoice(data: InvoiceData) -> dict:
    results = {
        "invoice_no": (True, "Present") if data.invoice_no else (False, "Missing"),
        "invoice_date": validate_date(data.invoice_date),
        "gstin": validate_gstin(data.gstin),
        "vehicle_no": validate_vehicle_no(data.vehicle_no),
        "party_name": (True, "Present") if data.party_name else (False, "Missing"),
        "amount": (True, f"{data.amount}") if data.amount else (False, "Missing"),
    }

    all_valid = all(v[0] for v in results.values())
    return {
        "valid": all_valid,
        "fields": results,
        "completeness_pct": data.completeness_pct,
    }
