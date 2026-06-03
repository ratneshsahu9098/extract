from pathlib import Path

import pdfplumber
import fitz

from .config import Config
from .logger import get_logger
from .models import ExtractionSource, InvoiceData

log = get_logger("extractor")


def extract_text_pdfplumber(pdf_path: str | Path) -> tuple[str, ExtractionSource]:
    text_parts: list[str] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n".join(text_parts), ExtractionSource.PDFPLUMBER


def extract_text_pymupdf(pdf_path: str | Path) -> tuple[str, ExtractionSource]:
    text_parts: list[str] = []
    doc = fitz.open(pdf_path)
    for page in doc:
        page_text = page.get_text()
        if page_text:
            text_parts.append(page_text)
    doc.close()
    return "\n".join(text_parts), ExtractionSource.PYMUPDF


def extract_text(
    pdf_path: str | Path,
    config: Config | None = None,
) -> tuple[str, ExtractionSource]:
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    preferred = (config or Config()).extraction_preferred

    if preferred == "pymupdf":
        log.debug("Using preferred extractor: PyMuPDF")
        first, second = extract_text_pymupdf, extract_text_pdfplumber
    else:
        log.debug("Using preferred extractor: pdfplumber")
        first, second = extract_text_pdfplumber, extract_text_pymupdf

    try:
        text, source = first(pdf_path)
        log.info("Extracted %d chars via %s", len(text), source.value)
        return text, source
    except Exception as first_err:
        log.warning("%s failed: %s, trying fallback", first.__name__, first_err)
        try:
            text, source = second(pdf_path)
            log.info("Extracted %d chars via %s (fallback)", len(text), source.value)
            return text, source
        except Exception as second_err:
            raise RuntimeError(
                f"Both extractors failed. pdfplumber: {first_err} | PyMuPDF: {second_err}"
            )


def extract_invoice(
    pdf_path: str | Path,
    parsed_data: dict,
    config: Config | None = None,
) -> InvoiceData:
    raw_text, source = extract_text(pdf_path, config)
    return InvoiceData(
        **parsed_data,
        raw_text=raw_text,
        extraction_source=source,
    )
