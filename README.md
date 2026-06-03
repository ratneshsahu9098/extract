# PDF-to-Form Auto Fill System

Automatically extract data from PDF invoices and fill corresponding form fields without manual data entry.

## Features

- **PDF Upload** — single or batch upload
- **Direct Text Extraction** — pdfplumber + PyMuPDF with OCR fallback
- **Field Detection** — Invoice No, Date, GSTIN, Vehicle No, Party Name, Origin, Destination, Amount
- **Line-Item Extraction** — table parsing with smart header matching
- **Form Auto-Fill** — 4 form types: Invoice, Tax, Transport, ERP
- **Validation** — GSTIN, vehicle number, date, duplicate detection
- **Export** — CSV, JSON, Excel, filled PDF generation
- **Analytics** — extraction trends, amount distribution, party analysis
- **REST API** — FastAPI with 9 endpoints
- **Persistence** — SQLite history with full-text search

## Quick Start

```bash
pip install -r requirements.txt
streamlit run app.py
```

Or via Docker:

```bash
docker build -t pdf-extracter .
docker run -p 8501:8501 pdf-extracter
```

## Usage

| Interface | Command |
|-----------|---------|
| Web UI | `streamlit run app.py` |
| CLI | `python cli.py extract invoice.pdf` |
| API | `uvicorn api:app` → `http://localhost:8000/docs` |

## CLI Commands

```
pdf-extract extract <pdf>     Extract a single PDF
pdf-extract batch <dir>       Process all PDFs in a directory
pdf-extract history           Show extraction history
pdf-extract stats             Show extraction statistics
pdf-extract serve             Start API server
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Status + OCR availability |
| POST | `/extract` | Extract data from a PDF |
| POST | `/extract/batch` | Batch extract multiple PDFs |
| GET | `/forms/{invoice_no}` | Get auto-fill forms |
| GET | `/export/{invoice_no}` | Export invoice data |
| GET | `/history` | Query history (with `?search=`) |
| GET | `/stats` | Aggregate statistics |
| DELETE | `/history/{id}` | Delete a record |

## Configuration

Edit `config.yaml` to customize extraction engine, form mappings, validation strictness, webhook URLs, and more.

## Project Structure

```
├── pdf_extracter/          # Core modules
│   ├── extractor.py        # PDF text extraction
│   ├── parser.py           # Regex field detection
│   ├── models.py           # Pydantic data models
│   ├── validator.py        # Field validation
│   ├── forms.py            # Form definitions
│   ├── exporter.py         # CSV/JSON/Excel export
│   ├── table_extractor.py  # Line-item table parsing
│   ├── pdf_filler.py       # AcroForm filling
│   ├── invoice_pdf_generator.py  # Filled PDF creation
│   ├── database.py         # SQLite persistence
│   ├── webhooks.py         # Webhook notifications
│   ├── config.py           # YAML config loader
│   ├── ocr.py              # Tesseract OCR fallback
│   └── logger.py           # Structured logging
├── app.py                  # Streamlit web UI
├── api.py                  # FastAPI REST API
├── cli.py                  # Command-line tool
├── config.yaml             # Configuration
└── tests/                  # 118+ unit tests
```

## Tests

```bash
python -m pytest tests/
```
