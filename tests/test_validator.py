import pytest
from pdf_extracter.validator import (
    validate_gstin,
    validate_vehicle_no,
    validate_date,
    validate_invoice,
)
from pdf_extracter.models import InvoiceData


class TestValidateGSTIN:
    def test_valid(self):
        valid, msg = validate_gstin("23CZTPS8370K1ZF")
        assert valid is True

    def test_invalid_short(self):
        valid, msg = validate_gstin("12345")
        assert valid is False

    def test_invalid_format(self):
        valid, msg = validate_gstin("AA-BB-CC-DD-EE")
        assert valid is False

    def test_none(self):
        valid, msg = validate_gstin(None)
        assert valid is False
        assert "missing" in msg.lower()


class TestValidateVehicleNo:
    def test_valid(self):
        valid, msg = validate_vehicle_no("MH-40-CM-5135")
        assert valid is True

    def test_invalid(self):
        valid, msg = validate_vehicle_no("ABC123")
        assert valid is False

    def test_none(self):
        valid, msg = validate_vehicle_no(None)
        assert valid is False


class TestValidateDate:
    def test_valid_dmy(self):
        valid, msg = validate_date("25/05/2026")
        assert valid is True

    def test_valid_dash(self):
        valid, msg = validate_date("25-05-2026")
        assert valid is True

    def test_invalid(self):
        valid, msg = validate_date("32/13/2020")
        assert valid is False

    def test_none(self):
        valid, msg = validate_date(None)
        assert valid is False


class TestValidateInvoice:
    def test_complete_valid(self):
        data = InvoiceData(
            invoice_no="INV-001",
            invoice_date="25/05/2026",
            gstin="23CZTPS8370K1ZF",
            vehicle_no="MH-40-CM-5135",
            party_name="ABC Corp",
            amount=1000,
        )
        result = validate_invoice(data)
        assert result["valid"] is True

    def test_missing_fields(self):
        data = InvoiceData()
        result = validate_invoice(data)
        assert result["valid"] is False

    def test_completeness_pct(self):
        data = InvoiceData(invoice_no="INV-001", amount=500)
        result = validate_invoice(data)
        assert result["completeness_pct"] == 33.3
