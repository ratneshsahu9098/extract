import pytest
from pathlib import Path
from pdf_extracter.database import InvoiceDB
from pdf_extracter.models import InvoiceData


SAMPLE_DATA = InvoiceData(
    invoice_no="INV-001",
    invoice_date="25/05/2026",
    gstin="23CZTPS8370K1ZF",
    vehicle_no="MH-40-CM-5135",
    party_name="NOVA ENTERPRISES",
    amount=87500,
)


class TestInvoiceDB:
    @pytest.fixture
    def db(self, tmp_path):
        return InvoiceDB(tmp_path / "test.db")

    def test_save_and_retrieve(self, db):
        saved = db.save(SAMPLE_DATA, source_file="test.pdf")
        assert saved is True
        all_inv = db.get_all()
        assert len(all_inv) == 1
        assert all_inv[0]["invoice_no"] == "INV-001"

    def test_duplicate_detection(self, db):
        db.save(SAMPLE_DATA, source_file="test1.pdf")
        assert db.is_duplicate("INV-001") is True
        assert db.is_duplicate("NONEXISTENT") is False

    def test_save_duplicate_returns_false(self, db):
        db.save(SAMPLE_DATA, source_file="test.pdf")
        result = db.save(SAMPLE_DATA, source_file="test2.pdf")
        assert result is False

    def test_get_stats(self, db):
        db.save(SAMPLE_DATA, source_file="a.pdf")
        data2 = InvoiceData(invoice_no="INV-002", amount=50000)
        db.save(data2, source_file="b.pdf")
        stats = db.get_stats()
        assert stats["total_invoices"] == 2
        assert stats["total_amount"] == 137500

    def test_find_duplicates(self, db):
        db.save(SAMPLE_DATA, source_file="a.pdf")
        dupes = db.find_duplicates("INV-001")
        assert len(dupes) == 1
        assert dupes[0]["party_name"] == "NOVA ENTERPRISES"

    def test_delete(self, db):
        db.save(SAMPLE_DATA, source_file="test.pdf")
        all_inv = db.get_all()
        assert db.delete(all_inv[0]["id"]) is True
        assert len(db.get_all()) == 0

    def test_empty_stats(self, db):
        stats = db.get_stats()
        assert stats["total_invoices"] == 0
        assert stats["total_amount"] == 0
