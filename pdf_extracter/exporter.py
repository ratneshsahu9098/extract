import csv
import json
from pathlib import Path
from typing import Optional

import pandas as pd

from .models import InvoiceData


def export_to_csv(data: InvoiceData, output_path: str | Path) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "invoice_no", "invoice_date", "gstin", "vehicle_no",
        "party_name", "origin", "destination", "amount",
    ]
    row = data.to_dict()

    file_exists = output_path.exists()
    with open(output_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists or output_path.stat().st_size == 0:
            writer.writeheader()
        writer.writerow(row)

    return output_path


def export_to_json(data: InvoiceData, output_path: str | Path, append: bool = True) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if append and output_path.exists():
        with open(output_path, "r", encoding="utf-8") as f:
            try:
                records = json.load(f)
            except json.JSONDecodeError:
                records = []
    else:
        records = []

    records.append(data.to_dict())

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, default=str)

    return output_path


def export_to_excel(data_list: list[InvoiceData], output_path: str | Path) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    records = [d.to_dict() for d in data_list]
    df = pd.DataFrame(records)
    df.to_excel(output_path, index=False, engine="openpyxl")

    return output_path


def export_all(data: InvoiceData, output_dir: str | Path, prefix: str = "") -> dict[str, Path]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    base = prefix or data.invoice_no or "invoice"
    safe_base = "".join(c if c.isalnum() or c in "-_" else "_" for c in base)

    paths = {}

    csv_path = output_dir / f"{safe_base}.csv"
    paths["csv"] = export_to_csv(data, csv_path)

    json_path = output_dir / f"{safe_base}.json"
    paths["json"] = export_to_json(data, json_path, append=False)

    excel_path = output_dir / f"{safe_base}.xlsx"
    paths["excel"] = export_to_excel([data], excel_path)

    return paths
