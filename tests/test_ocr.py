import pytest
from pdf_extracter.ocr import _check_tesseract


class TestOCR:
    def test_check_tesseract(self):
        available = _check_tesseract()
        assert isinstance(available, bool)
