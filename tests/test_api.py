import pytest
from pathlib import Path
from fastapi.testclient import TestClient

from api import app

client = TestClient(app)


class TestAPI:
    def test_health(self):
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "ocr_available" in data

    def test_extract_no_file(self):
        resp = client.post("/extract")
        assert resp.status_code == 422

    def test_extract_non_pdf(self):
        resp = client.post("/extract", files={"file": ("test.txt", b"hello")})
        assert resp.status_code == 400
        assert "PDF" in resp.json()["detail"]

    def test_extract_empty_file(self):
        resp = client.post("/extract", files={"file": ("empty.pdf", b"")})
        assert resp.status_code == 400

    def test_extract_invalid_pdf(self):
        resp = client.post("/extract", files={"file": ("bad.pdf", b"not a pdf content")})
        assert resp.status_code == 422

    def test_batch_extract_empty(self):
        resp = client.post("/extract/batch")
        assert resp.status_code != 500  # no unhandled errors

    def test_stats_empty(self):
        resp = client.get("/stats")
        assert resp.status_code == 200
        assert resp.json()["total_invoices"] >= 0

    def test_history_empty(self):
        resp = client.get("/history")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_history_with_limit(self):
        resp = client.get("/history?limit=5")
        assert resp.status_code == 200

    def test_history_invalid_limit(self):
        resp = client.get("/history?limit=0")
        assert resp.status_code == 422

    def test_delete_nonexistent(self):
        resp = client.delete("/history/99999")
        assert resp.status_code == 404

    def test_forms_nonexistent(self):
        resp = client.get("/forms/NONEXISTENT")
        assert resp.status_code == 404

    def test_export_nonexistent(self):
        resp = client.get("/export/NONEXISTENT")
        assert resp.status_code == 404
