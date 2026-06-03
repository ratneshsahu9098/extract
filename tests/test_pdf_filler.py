import pytest
from pathlib import Path
from pdf_extracter.pdf_filler import get_form_fields, fill_pdf_form, fill_from_invoice
from pdf_extracter.models import InvoiceData


def create_fillable_pdf(path: Path, field_name: str = "TestField") -> Path:
    import fitz
    doc = fitz.open()
    page = doc.new_page()
    w = fitz.Widget()
    w.field_type = fitz.PDF_WIDGET_TYPE_TEXT
    w.field_name = field_name
    w.rect = fitz.Rect(50, 50, 200, 80)
    page.add_widget(w)
    doc.save(str(path))
    doc.close()
    return path


class TestPdfFiller:
    def test_get_form_fields_with_field(self, tmp_path):
        p = create_fillable_pdf(tmp_path / "has_field.pdf", "InvoiceNo")
        fields = get_form_fields(p)
        assert "InvoiceNo" in fields

    def test_fill_empty_values_no_crash(self, tmp_path):
        p = create_fillable_pdf(tmp_path / "test.pdf", "FakeField")
        output = tmp_path / "filled.pdf"
        result = fill_pdf_form(p, {"FakeField": "test"}, output)
        assert result.exists()
        assert result.stat().st_size > 0

    def test_fill_from_invoice(self, tmp_path):
        import fitz
        p = create_fillable_pdf(tmp_path / "template.pdf", "InvoiceNo")

        data = InvoiceData(invoice_no="INV-001", party_name="Test Corp")
        output = tmp_path / "output.pdf"

        result = fill_from_invoice(
            data, p, output, {"invoice_no": "InvoiceNo"}
        )
        assert result.exists()

        result_doc = fitz.open(str(result))
        for rp in result_doc:
            for w in rp.widgets():
                if w.field_name == "InvoiceNo":
                    assert w.field_value == "INV-001"
        result_doc.close()
