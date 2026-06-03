import argparse
import sys
from pathlib import Path

from pdf_extracter.config import Config
from pdf_extracter.database import InvoiceDB
from pdf_extracter.extractor import extract_text
from pdf_extracter.parser import parse_all
from pdf_extracter.models import InvoiceData
from pdf_extracter.validator import validate_invoice
from pdf_extracter.exporter import export_all
from pdf_extracter.table_extractor import extract_and_parse
from pdf_extracter.logger import get_logger

log = get_logger("cli")


def cmd_extract(args):
    cfg = Config()
    pdf_path = Path(args.pdf)
    if not pdf_path.exists():
        print(f"Error: file not found: {pdf_path}", file=sys.stderr)
        sys.exit(1)

    raw_text, source = extract_text(pdf_path, cfg)
    parsed = parse_all(raw_text)
    data = InvoiceData(**parsed, raw_text=raw_text, extraction_source=source)

    if args.json:
        import json as j
        print(j.dumps(data.to_dict(), indent=2, default=str))
        return

    print(f"\n{'='*50}")
    print(f"  File: {pdf_path.name}")
    print(f"  Engine: {source.value}")
    print(f"{'='*50}")
    for field, val in data.to_dict().items():
        print(f"  {field:20s}: {val}")

    validation = validate_invoice(data)
    print(f"\n  Completeness: {validation['completeness_pct']}%")
    print(f"  Valid: {validation['valid']}")

    db = InvoiceDB(cfg.db_path)
    if data.invoice_no and not db.is_duplicate(data.invoice_no):
        db.save(data, source_file=pdf_path.name)
        print(f"  Saved to database")

    if args.export:
        paths = export_all(data, Path("output"))
        print(f"  Exported:")
        for fmt, p in paths.items():
            print(f"    • {fmt}: {p}")


def cmd_batch(args):
    cfg = Config()
    db = InvoiceDB(cfg.db_path)
    pdf_dir = Path(args.dir)
    if not pdf_dir.exists():
        print(f"Error: directory not found: {pdf_dir}", file=sys.stderr)
        sys.exit(1)

    pdfs = list(pdf_dir.glob("*.pdf"))
    if not pdfs:
        print(f"No PDF files found in {pdf_dir}")
        return

    total = len(pdfs)
    success = 0

    for i, pdf_path in enumerate(pdfs, 1):
        print(f"[{i}/{total}] Processing {pdf_path.name}...", end=" ")
        try:
            raw_text, source = extract_text(pdf_path, cfg)
            parsed = parse_all(raw_text)
            data = InvoiceData(**parsed, raw_text=raw_text, extraction_source=source)

            if data.invoice_no and not db.is_duplicate(data.invoice_no):
                db.save(data, source_file=pdf_path.name)

            table_result = extract_and_parse(pdf_path)
            lines = f", {table_result.item_count} line items" if table_result.items else ""
            print(f"✓ ({data.completeness_pct}%{lines})")
            success += 1
        except Exception as e:
            print(f"✗ {e}")

    print(f"\nDone: {success}/{total} succeeded")


def cmd_export(args):
    cfg = Config()
    db = InvoiceDB(cfg.db_path)

    if args.id:
        records = db.get_all(limit=1000)
        record = next((r for r in records if r["id"] == args.id), None)
        if not record:
            print(f"Error: record {args.id} not found", file=sys.stderr)
            sys.exit(1)
        records = [record]
    elif args.invoice:
        records = db.find_duplicates(args.invoice)
        if not records:
            print(f"Error: invoice {args.invoice} not found", file=sys.stderr)
            sys.exit(1)
    else:
        records = db.get_all(limit=args.limit)

    for record in records:
        data = InvoiceData(
            invoice_no=record["invoice_no"],
            invoice_date=record["invoice_date"],
            party_name=record["party_name"],
            amount=record["amount"],
        )
        paths = export_all(data, Path("output"))
        inv = data.invoice_no or "unknown"
        print(f"Exported {inv}:")
        for fmt, p in paths.items():
            print(f"  • {fmt}: {p}")


def cmd_history(args):
    cfg = Config()
    db = InvoiceDB(cfg.db_path)

    if args.search:
        records = db.get_all(limit=1000)
        q = args.search.lower()
        records = [
            r for r in records
            if any(str(v).lower().find(q) >= 0 for v in r.values() if v)
        ]
    else:
        records = db.get_all(limit=args.limit)

    stats = db.get_stats()
    print(f"Total: {stats['total_invoices']} invoices | "
          f"{RUPEES}{stats['total_amount']:,.0f} | "
          f"{stats['missing_gstin']} missing GSTIN | "
          f"{stats['missing_vehicle']} missing vehicles")
    print()

    if not records:
        print("No records found.")
        return

    print(f"{'ID':>4} {'Invoice No':<16} {'Date':<12} {'Party':<25} {'Amount':>10}")
    print("-" * 70)
    for r in records:
        amt = f"{RUPEES}{r['amount']:>8,.0f}" if r["amount"] else "      N/A"
        print(f"{r['id']:>4} {str(r['invoice_no'] or ''):<16} "
              f"{str(r['invoice_date'] or ''):<12} "
              f"{str(r['party_name'] or ''):<25} {amt}")


def cmd_serve(args):
    print("Starting API server...")
    import uvicorn
    uvicorn.run("api:app", host=args.host, port=args.port, reload=args.reload)


RUPEES = "Rs."

def cmd_stats(args):
    cfg = Config()
    db = InvoiceDB(cfg.db_path)
    stats = db.get_stats()
    print(f"Invoices processed: {stats['total_invoices']}")
    print(f"Total amount: {RUPEES}{stats['total_amount']:,.0f}")
    print(f"Missing GSTIN: {stats['missing_gstin']}")
    print(f"Missing vehicle: {stats['missing_vehicle']}")


def main():
    parser = argparse.ArgumentParser(
        prog="pdf-extract",
        description="PDF-to-Form Auto Fill - Extract invoice data from PDFs",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_extract = sub.add_parser("extract", help="Extract data from a single PDF")
    p_extract.add_argument("pdf", help="Path to PDF file")
    p_extract.add_argument("--json", action="store_true", help="Output as JSON")
    p_extract.add_argument("--export", action="store_true", help="Export to CSV/JSON/Excel")
    p_extract.set_defaults(func=cmd_extract)

    p_batch = sub.add_parser("batch", help="Process all PDFs in a directory")
    p_batch.add_argument("dir", help="Directory containing PDF files")
    p_batch.set_defaults(func=cmd_batch)

    p_export = sub.add_parser("export", help="Export records from database")
    p_export.add_argument("--id", type=int, help="Export by database ID")
    p_export.add_argument("--invoice", help="Export by invoice number")
    p_export.add_argument("--limit", type=int, default=50, help="Max records (default: 50)")
    p_export.set_defaults(func=cmd_export)

    p_hist = sub.add_parser("history", help="Show extraction history")
    p_hist.add_argument("--limit", type=int, default=50, help="Max records (default: 50)")
    p_hist.add_argument("--search", help="Search across all fields")
    p_hist.set_defaults(func=cmd_history)

    p_stats = sub.add_parser("stats", help="Show extraction statistics")
    p_stats.set_defaults(func=cmd_stats)

    p_serve = sub.add_parser("serve", help="Start the API server")
    p_serve.add_argument("--host", default="0.0.0.0", help="Bind address")
    p_serve.add_argument("--port", type=int, default=8000, help="Port")
    p_serve.add_argument("--reload", action="store_true", help="Auto-reload on changes")
    p_serve.set_defaults(func=cmd_serve)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
