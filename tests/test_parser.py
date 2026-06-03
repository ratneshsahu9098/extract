import pytest
from decimal import Decimal
from pdf_extracter.parser import (
    parse_invoice_no,
    parse_invoice_date,
    parse_gstin,
    parse_vehicle_no,
    parse_party_name,
    parse_amount,
    parse_origin,
    parse_destination,
    parse_all,
)


SAMPLE_TEXT = """INVOICE
Invoice No: 26-27/67
Date: 25/05/2026
Vehicle No: MH-40-CM-5135
GSTIN: 23CZTPS8370K1ZF
Party Name: NOVA ENTERPRISES
From: Mumbai
To: Pune
Total Amount: Rs. 87,500.00
"""


class TestParseInvoiceNo:
    def test_standard(self):
        assert parse_invoice_no(SAMPLE_TEXT) == "26-27/67"

    def test_inv_prefix(self):
        assert parse_invoice_no("INV : ABC-123") == "ABC-123"

    def test_bill_prefix(self):
        assert parse_invoice_no("Bill No: B-001") == "B-001"

    def test_tax_invoice(self):
        assert parse_invoice_no("Tax Invoice: TI-2026-001") == "TI-2026-001"

    def test_no_match(self):
        assert parse_invoice_no("random text") is None


class TestParseDate:
    def test_standard(self):
        assert parse_invoice_date(SAMPLE_TEXT) == "25/05/2026"

    def test_dash_format(self):
        assert parse_invoice_date("Date: 25-05-2026") == "25-05-2026"

    def test_short_year(self):
        assert parse_invoice_date("Inv Date: 01/01/25") == "01/01/25"

    def test_dt_abbr(self):
        assert parse_invoice_date("Dt: 15/08/2024") == "15/08/2024"

    def test_no_match(self):
        assert parse_invoice_date("no date here") is None


class TestParseGSTIN:
    def test_standard(self):
        assert parse_gstin(SAMPLE_TEXT) == "23CZTPS8370K1ZF"

    def test_valid_pattern(self):
        assert parse_gstin("GST: 27AABCU4567K1Z5") == "27AABCU4567K1Z5"

    def test_no_match(self):
        assert parse_gstin("no gstin") is None


class TestParseVehicle:
    def test_standard(self):
        assert parse_vehicle_no(SAMPLE_TEXT) == "MH-40-CM-5135"

    def test_lowercase(self):
        assert parse_vehicle_no("Vehicle: gj-01-ab-1234") == "GJ-01-AB-1234"

    def test_no_match(self):
        assert parse_vehicle_no("no vehicle") is None

    def test_with_label(self):
        assert parse_vehicle_no("Vehicle No: MH-40-CM-5135") == "MH-40-CM-5135"


class TestParsePartyName:
    def test_standard(self):
        assert parse_party_name(SAMPLE_TEXT) == "NOVA ENTERPRISES"

    def test_ms_prefix(self):
        result = parse_party_name("M/s. ABC Corp\nGST: 27AABCU4567K1Z5")
        assert result is not None
        assert "ABC" in result

    def test_bill_to(self):
        result = parse_party_name("Bill To: ACME INDUSTRIES\nAddress: 123 Street")
        assert result is not None
        assert "ACME" in result

    def test_consignee(self):
        result = parse_party_name("Consignee\nGLOBAL TRADERS\nGST: 27ABCDE1234K1Z1")
        assert result is not None
        assert "GLOBAL" in result

    def test_customer(self):
        result = parse_party_name("Customer Name: TECHNO PVT LTD")
        assert result is not None
        assert "TECHNO" in result

    def test_fallback_via_gstin(self):
        text = """Some Invoice
        Address Line
        ABC ENTERPRISES
        GSTIN: 27AABCU4567K1Z5
        Other details"""
        result = parse_all(text)
        assert result["party_name"] is not None
        assert "ABC ENTERPRISES" in result["party_name"]

    def test_no_match(self):
        assert parse_party_name("random text") is None


class TestParseAmount:
    def test_standard(self):
        assert parse_amount(SAMPLE_TEXT) == Decimal("87500.00")

    def test_no_rs_prefix(self):
        assert parse_amount("Total Amount: 12500.50") == Decimal("12500.50")

    def test_grand_total(self):
        assert parse_amount("Grand Total : 5000") == Decimal("5000")

    def test_amount_payable(self):
        assert parse_amount("Amount Payable: Rs. 15000.00") == Decimal("15000.00")

    def test_no_match(self):
        assert parse_amount("no amount") is None


class TestParseOriginDestination:
    def test_origin(self):
        assert parse_origin(SAMPLE_TEXT) == "Mumbai"

    def test_destination(self):
        assert parse_destination(SAMPLE_TEXT) == "Pune"

    def test_place_of_supply_origin(self):
        assert parse_origin("Place of Supply: Maharashtra") == "Maharashtra"

    def test_deliver_to(self):
        result = parse_destination("Deliver To: Bangalore")
        assert result is not None
        assert "Bangalore" in result or "Bangalore" in str(result)

    def test_ship_to(self):
        result = parse_destination("Ship To: Chennai\nGST: 33ABCDE1234K1Z1")
        assert result is not None
        assert "Chennai" in result


class TestRealWorldInvoices:
    def test_invoice_format_1(self):
        text = """TAX INVOICE
        Invoice No: GST/2026/00421
        Date: 15-04-2026
        Buyer: SHRI RAM STEEL CORP
        GSTIN: 27AABCU4567K1Z5
        Place of Supply: Maharashtra
        Vehicle: MH-04-JK-7890
        Total Invoice Value: Rs. 1,25,000.00"""
        result = parse_all(text)
        assert result["invoice_no"] is not None
        assert result["party_name"] is not None
        assert "RAM" in result["party_name"]
        assert result["amount"] == Decimal("125000.00")

    def test_invoice_format_2(self):
        text = """INV-2026-089
        Dt: 22/05/2026
        M/s. GLOBAL LOGISTICS PVT LTD
        GST: 29ABCDE1234K1Z7
        Vehicle Reg: GJ-15-TT-4321
        From: Ahmedabad
        Destination: Mumbai
        Total Amount Rs. 45000.00"""
        result = parse_all(text)
        assert result["invoice_no"] is not None
        assert result["party_name"] is not None
        assert "GLOBAL" in result["party_name"]
        assert result["vehicle_no"] == "GJ-15-TT-4321"
        assert result["destination"] is not None
        assert "Mumbai" in result["destination"]

    def test_invoice_format_3(self):
        text = """Consignee:
        FRESH FRUITS COMPANY
        45, Market Road
        Pune - 411001
        GSTIN: 27AABCU4567K1Z5
        Bill No: FF/2026/112
        Date: 01/06/2026
        Total: 87500"""
        result = parse_all(text)
        assert result["party_name"] is not None
        assert "FRESH" in result["party_name"] or "FRUITS" in result["party_name"]
        assert result["amount"] is not None
