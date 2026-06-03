from decimal import Decimal
from pathlib import Path

import fitz

from .logger import get_logger
from .models import InvoiceData

log = get_logger("invoice_pdf_generator")


def generate_filled_invoice_pdf(
    data: InvoiceData,
    output_path: str | Path,
    title: str = "INVOICE",
) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = fitz.open()
    page = doc.new_page(width=595, height=842)

    margin = 50
    y = margin
    col1_x = margin
    col2_x = 300
    line_height = 18
    value_x = col1_x + 120

    def draw_text(x, y, text, bold=False, size=11, color=(0, 0, 0)):
        font = "helv" if not bold else "helv"
        page.insert_text(
            fitz.Point(x, y),
            text,
            fontname=font,
            fontsize=size,
            color=color,
        )

    def draw_line(y):
        page.draw_line(fitz.Point(margin, y), fitz.Point(545, y), color=(0.7, 0.7, 0.7))

    draw_text(col1_x, y, title, bold=True, size=20)
    y += 40

    draw_line(y)
    y += 10

    fields = [
        ("Invoice No", data.invoice_no),
        ("Date", data.invoice_date),
        ("Party Name", data.party_name),
        ("GSTIN", data.gstin),
        ("Vehicle No", data.vehicle_no),
    ]

    for label, val in fields:
        draw_text(col1_x, y, label, bold=True, size=10, color=(0.4, 0.4, 0.4))
        if val:
            draw_text(value_x, y, str(val), size=10)
        y += line_height

    y += 10
    draw_line(y)
    y += 10

    if data.origin or data.destination:
        if data.origin:
            draw_text(col1_x, y, "Origin", bold=True, size=10, color=(0.4, 0.4, 0.4))
            draw_text(value_x, y, data.origin, size=10)
        if data.destination:
            draw_text(col2_x, y, "Destination", bold=True, size=10, color=(0.4, 0.4, 0.4))
            draw_text(col2_x + 80, y, data.destination, size=10)
        y += line_height

    y += 20

    draw_line(y)
    y += 10

    amt_label = "Total Amount"
    draw_text(col1_x, y, amt_label, bold=True, size=14)
    if data.amount is not None:
        amt_str = f"Rs. {data.amount:,.2f}" if isinstance(data.amount, (int, float, Decimal)) else str(data.amount)
        draw_text(col2_x, y, amt_str, bold=True, size=14, color=(0, 0.4, 0))
    y += 30

    draw_line(y)
    y += 20

    draw_text(
        col1_x, y,
        f"Extracted via: {data.extraction_source.value if data.extraction_source else 'N/A'}",
        size=8,
        color=(0.6, 0.6, 0.6),
    )
    y += 12
    draw_text(
        col1_x, y,
        f"Completeness: {data.completeness_pct}%",
        size=8,
        color=(0.6, 0.6, 0.6),
    )

    doc.save(str(output_path), deflate=True)
    doc.close()
    log.info("Generated filled invoice PDF: %s", output_path)
    return output_path
