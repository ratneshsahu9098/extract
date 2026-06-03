import pytest
from decimal import Decimal
from pdf_extracter.models import InvoiceData


class TestInvoiceData:
    def test_minimal_invoice(self):
        data = InvoiceData()
        assert data.invoice_no is None
        assert data.missing_fields == ["invoice_no", "invoice_date", "gstin", "vehicle_no", "party_name", "amount"]

    def test_full_invoice(self):
        data = InvoiceData(
            invoice_no="26-27/67",
            invoice_date="25/05/2026",
            gstin="23CZTPS8370K1ZF",
            vehicle_no="MH-40-CM-5135",
            party_name="NOVA ENTERPRISES",
            amount=87500,
        )
        assert data.invoice_no == "26-27/67"
        assert data.amount == Decimal("87500")
        assert data.missing_fields == []
        assert data.completeness_pct == 100.0

    def test_partial_invoice(self):
        data = InvoiceData(invoice_no="INV-001")
        assert data.completeness_pct == 16.7

    def test_amount_string_parsing(self):
        data = InvoiceData(amount="87,500")
        assert data.amount == Decimal("87500")

    def test_amount_with_spaces(self):
        data = InvoiceData(amount="87 500")
        assert data.amount == Decimal("87500")

    def test_to_dict(self):
        data = InvoiceData(invoice_no="INV-1", amount=100.50)
        d = data.to_dict()
        assert d["invoice_no"] == "INV-1"
        assert d["amount"] == 100.50
        assert d["origin"] is None
