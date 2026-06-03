import pytest
from decimal import Decimal
from pathlib import Path
from pdf_extracter.invoice_pdf_generator import generate_filled_invoice_pdf
from pdf_extracter.models import InvoiceData, ExtractionSource


class TestInvoicePdfGenerator:
    def test_generates_pdf(self, tmp_path):
        data = InvoiceData(
            invoice_no="INV-001",
            invoice_date="25/05/2026",
            gstin="23CZTPS8370K1ZF",
            vehicle_no="MH-40-CM-5135",
            party_name="NOVA ENTERPRISES",
            origin="Mumbai",
            destination="Pune",
            amount=Decimal("87500.00"),
            extraction_source=ExtractionSource.PDFPLUMBER,
        )
        output = tmp_path / "filled_invoice.pdf"
        result = generate_filled_invoice_pdf(data, output)

        assert result.exists()
        assert result.stat().st_size > 0

    def test_partial_data(self, tmp_path):
        data = InvoiceData(
            invoice_no="INV-002",
            invoice_date="01/01/2026",
            party_name="Test Corp",
            amount=Decimal("5000"),
        )
        output = tmp_path / "partial.pdf"
        result = generate_filled_invoice_pdf(data, output)
        assert result.exists()

    def test_minimal_data(self, tmp_path):
        data = InvoiceData(invoice_no="MIN-001")
        output = tmp_path / "minimal.pdf"
        result = generate_filled_invoice_pdf(data, output)
        assert result.exists()
