import tempfile
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from pdf_extracter.config import Config
from pdf_extracter.database import InvoiceDB
from pdf_extracter.extractor import extract_text, extract_invoice
from pdf_extracter.exporter import export_all
from pdf_extracter.forms import build_all_forms
from pdf_extracter.logger import get_logger
from pdf_extracter.ocr import ocr_pdf, _check_tesseract
from pdf_extracter.parser import parse_all
from pdf_extracter.table_extractor import extract_and_parse
from pdf_extracter.validator import validate_invoice
from pdf_extracter.webhooks import fire_webhooks

log = get_logger("api")
cfg = Config()
db = InvoiceDB(cfg.db_path)

app = FastAPI(
    title="PDF-to-Form Auto Fill API",
    description="Extract invoice data from PDFs and auto-fill forms",
    version="1.0.0",
)


class ExtractionResponse(BaseModel):
    filename: str
    extracted: dict
    table_items: list[dict]
    table_total: Optional[float]
    validation: dict
    completeness_pct: float
    duplicate: bool


class ExportResponse(BaseModel):
    formats: dict[str, str]
    message: str


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None


class HistoryItem(BaseModel):
    id: int
    invoice_no: Optional[str]
    invoice_date: Optional[str]
    party_name: Optional[str]
    amount: Optional[float]
    source_file: Optional[str]
    extracted_at: str


class StatsResponse(BaseModel):
    total_invoices: int
    total_amount: float
    missing_gstin: int
    missing_vehicle: int


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    log.error("Unhandled error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "detail": str(exc)},
    )


def _process_pdf_bytes(file_bytes: bytes, filename: str, use_ocr: bool = False) -> ExtractionResponse:
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(file_bytes)
        tmp_path = tmp.name

    try:
        if use_ocr:
            raw_text = ocr_pdf(tmp_path)
            from .models import ExtractionSource
            source = ExtractionSource.PYMUPDF
        else:
            raw_text, source = extract_text(tmp_path, cfg)

        if not raw_text.strip():
            if _check_tesseract():
                log.info("Text extraction empty, falling back to OCR")
                raw_text = ocr_pdf(tmp_path)
                from .models import ExtractionSource
                source = ExtractionSource.PYMUPDF
            else:
                raw_text = ""
                log.warning("Empty extraction and no OCR available")

        parsed = parse_all(raw_text)
        data = extract_invoice(tmp_path, parsed, cfg)
        data.raw_text = raw_text
        data.extraction_source = source

        table_result = extract_and_parse(tmp_path)

        is_dup = db.is_duplicate(data.invoice_no) if data.invoice_no else False
        if data.invoice_no and not is_dup:
            db.save(data, source_file=filename)

        validation = validate_invoice(data)

        if not is_dup:
            fire_webhooks(data, source_file=filename, config=cfg)

        return ExtractionResponse(
            filename=filename,
            extracted=data.to_dict(),
            table_items=[i.to_dict() for i in table_result.items],
            table_total=float(table_result.total) if table_result.total else None,
            validation={k: {"valid": v[0], "message": v[1]} for k, v in validation["fields"].items()},
            completeness_pct=validation["completeness_pct"],
            duplicate=is_dup,
        )
    finally:
        Path(tmp_path).unlink(missing_ok=True)


@app.get("/health")
async def health():
    return {"status": "ok", "ocr_available": _check_tesseract()}


@app.post("/extract", response_model=ExtractionResponse, responses={400: {"model": ErrorResponse}, 422: {"model": ErrorResponse}})
async def extract(
    file: UploadFile = File(..., description="PDF invoice file"),
    ocr: bool = Query(False, description="Force OCR extraction"),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, detail="Only PDF files are accepted")

    file_bytes = await file.read()
    if not file_bytes or len(file_bytes) == 0:
        raise HTTPException(400, detail="Empty file uploaded")

    try:
        return _process_pdf_bytes(file_bytes, file.filename, use_ocr=ocr)
    except Exception as e:
        raise HTTPException(422, detail=str(e))


@app.post("/extract/batch", response_model=list[ExtractionResponse])
async def extract_batch(
    files: list[UploadFile] = File(..., description="Multiple PDF invoice files"),
):
    results = []
    for f in files:
        if not f.filename or not f.filename.lower().endswith(".pdf"):
            results.append(
                ExtractionResponse(
                    filename=f.filename or "unknown",
                    extracted={},
                    table_items=[],
                    table_total=None,
                    validation={"error": {"valid": False, "message": "Not a PDF"}},
                    completeness_pct=0,
                    duplicate=False,
                )
            )
            continue
        file_bytes = await f.read()
        try:
            result = _process_pdf_bytes(file_bytes, f.filename)
            results.append(result)
        except Exception as e:
            results.append(
                ExtractionResponse(
                    filename=f.filename,
                    extracted={},
                    table_items=[],
                    table_total=None,
                    validation={"error": {"valid": False, "message": str(e)}},
                    completeness_pct=0,
                    duplicate=False,
                )
            )
    return results


@app.get("/forms/{invoice_no}", response_model=dict)
async def get_forms(invoice_no: str):
    records = db.find_duplicates(invoice_no)
    if not records:
        raise HTTPException(404, detail=f"No records found for invoice: {invoice_no}")

    latest = records[0]
    from .models import InvoiceData
    data = InvoiceData(
        invoice_no=latest["invoice_no"],
        invoice_date=latest["invoice_date"],
        gstin="",
        party_name=latest["party_name"],
        amount=latest["amount"],
    )
    forms = build_all_forms(data)
    return {f.name: f.to_dict() for f in forms}


@app.get("/export/{invoice_no}", response_model=ExportResponse)
async def export_invoice(invoice_no: str):
    records = db.find_duplicates(invoice_no)
    if not records:
        raise HTTPException(404, detail=f"No records found for invoice: {invoice_no}")

    latest = records[0]
    from .models import InvoiceData
    data = InvoiceData(
        invoice_no=latest["invoice_no"],
        invoice_date=latest["invoice_date"],
        gstin="",
        party_name=latest["party_name"],
        amount=latest["amount"],
    )

    export_dir = Path("output")
    export_dir.mkdir(exist_ok=True)

    try:
        paths = export_all(data, export_dir)
        return ExportResponse(
            formats={fmt: str(p) for fmt, p in paths.items()},
            message=f"Exported invoice {invoice_no}",
        )
    except Exception as e:
        raise HTTPException(422, detail=str(e))


@app.get("/history", response_model=list[HistoryItem])
async def get_history(
    limit: int = Query(50, ge=1, le=1000),
    search: Optional[str] = Query(None, description="Full-text search"),
):
    if search:
        records = db.search(search, limit=limit)
    else:
        records = db.get_all(limit=limit)
    return [
        HistoryItem(
            id=r["id"],
            invoice_no=r["invoice_no"],
            invoice_date=r["invoice_date"],
            party_name=r["party_name"],
            amount=r["amount"],
            source_file=r["source_file"],
            extracted_at=r["extracted_at"][:19] if r["extracted_at"] else "",
        )
        for r in records
    ]


@app.get("/stats", response_model=StatsResponse)
async def get_stats():
    stats = db.get_stats()
    return StatsResponse(
        total_invoices=stats["total_invoices"],
        total_amount=stats["total_amount"],
        missing_gstin=stats["missing_gstin"],
        missing_vehicle=stats["missing_vehicle"],
    )


@app.delete("/history/{invoice_id}", response_model=dict)
async def delete_record(invoice_id: int):
    if db.delete(invoice_id):
        return {"message": f"Deleted record {invoice_id}"}
    raise HTTPException(404, detail=f"Record {invoice_id} not found")
