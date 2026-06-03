import shutil
import subprocess
from pathlib import Path
from typing import Optional

from .logger import get_logger

log = get_logger("ocr")

OCR_AVAILABLE: Optional[bool] = None


def _check_tesseract() -> bool:
    global OCR_AVAILABLE
    if OCR_AVAILABLE is not None:
        return OCR_AVAILABLE
    tesseract_cmd = shutil.which("tesseract")
    if tesseract_cmd:
        try:
            result = subprocess.run(
                [tesseract_cmd, "--version"],
                capture_output=True, text=True, timeout=10,
            )
            OCR_AVAILABLE = result.returncode == 0
        except Exception:
            OCR_AVAILABLE = False
    else:
        OCR_AVAILABLE = False
    if not OCR_AVAILABLE:
        log.warning("Tesseract OCR not found. OCR fallback disabled.")
    return OCR_AVAILABLE


def ocr_pdf(pdf_path: str | Path) -> str:
    if not _check_tesseract():
        raise RuntimeError(
            "Tesseract OCR is not installed. "
            "Install it from https://github.com/tesseract-ocr/tesseract "
            "and ensure it's in your PATH."
        )

    try:
        from pdf2image import convert_from_path
    except ImportError:
        raise RuntimeError("pdf2image is required for OCR. Install with: pip install pdf2image")

    pdf_path = Path(pdf_path)
    log.info("Running OCR on %s", pdf_path.name)

    images = convert_from_path(
        str(pdf_path),
        dpi=300,
        fmt="png",
        grayscale=True,
    )

    text_parts = []
    for i, img in enumerate(images):
        try:
            import pytesseract
            page_text = pytesseract.image_to_string(img, lang="eng")
            text_parts.append(f"--- Page {i + 1} ---\n{page_text}")
        except Exception as e:
            log.error("OCR failed on page %d: %s", i + 1, e)
            text_parts.append(f"--- Page {i + 1} ---\n[OCR failed]")

    combined = "\n".join(text_parts)
    log.info("OCR extracted %d chars from %d pages", len(combined), len(images))
    return combined
