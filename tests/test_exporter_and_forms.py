import pytest
from decimal import Decimal
from pathlib import Path
import json
import csv
from pdf_extracter.models import InvoiceData
from pdf_extracter.exporter import (
    export_to_csv,
    export_to_json,
    export_to_excel,
    export_all,
)
from pdf_extracter.forms import build_invoice_form, build_tax_form, build_transport_form, build_erp_form, build_all_forms


SAMPLE_DATA = InvoiceData(
    invoice_no="INV-001",
    invoice_date="25/05/2026",
    gstin="23CZTPS8370K1ZF",
    vehicle_no="MH-40-CM-5135",
    party_name="NOVA ENTERPRISES",
    origin="Mumbai",
    destination="Pune",
    amount=Decimal("87500.00"),
)


class TestExportCSV:
    def test_export(self, tmp_path):
        path = export_to_csv(SAMPLE_DATA, tmp_path / "test.csv")
        assert path.exists()
        content = path.read_text(encoding="utf-8")
        assert "INV-001" in content

    def test_appends(self, tmp_path):
        p = tmp_path / "test.csv"
        export_to_csv(SAMPLE_DATA, p)
        export_to_csv(SAMPLE_DATA, p)
        lines = p.read_text(encoding="utf-8").strip().split("\n")
        assert len(lines) == 3


class TestExportJSON:
    def test_export(self, tmp_path):
        path = export_to_json(SAMPLE_DATA, tmp_path / "test.json", append=False)
        assert path.exists()
        data = json.loads(path.read_text(encoding="utf-8"))
        assert len(data) == 1
        assert data[0]["invoice_no"] == "INV-001"

    def test_append(self, tmp_path):
        p = tmp_path / "test.json"
        export_to_json(SAMPLE_DATA, p, append=True)
        export_to_json(SAMPLE_DATA, p, append=True)
        data = json.loads(p.read_text(encoding="utf-8"))
        assert len(data) == 2


class TestExportExcel:
    def test_export(self, tmp_path):
        path = export_to_excel([SAMPLE_DATA], tmp_path / "test.xlsx")
        assert path.exists()
        assert path.suffix == ".xlsx"


class TestExportAll:
    def test_exports_all_formats(self, tmp_path):
        paths = export_all(SAMPLE_DATA, tmp_path)
        assert "csv" in paths
        assert "json" in paths
        assert "excel" in paths
        for p in paths.values():
            assert p.exists()


class TestForms:
    def test_invoice_form(self):
        form = build_invoice_form(SAMPLE_DATA)
        assert form.name == "Invoice Form"
        assert form.is_complete() is True

    def test_tax_form(self):
        form = build_tax_form(SAMPLE_DATA)
        assert form.name == "Tax Form"
        assert form.is_complete() is True

    def test_transport_form(self):
        form = build_transport_form(SAMPLE_DATA)
        assert form.name == "Transport Form"
        assert form.is_complete() is True

    def test_erp_form(self):
        form = build_erp_form(SAMPLE_DATA)
        assert form.name == "ERP Form"
        assert form.is_complete() is True

    def test_missing_fields(self):
        data = InvoiceData(invoice_no="INV-001")
        form = build_invoice_form(data)
        assert form.is_complete() is False
        assert "Invoice Date" in form.missing_required()

    def test_all_forms(self):
        forms = build_all_forms(SAMPLE_DATA)
        assert len(forms) == 4
