import sys
from pathlib import Path

from pdf_extracter.extractor import extract_text
from pdf_extracter.parser import parse_all
from pdf_extracter.validator import validate_invoice
from pdf_extracter.models import InvoiceData


def main():
    pdf_dir = Path("pdfs")
    pdf_files = list(pdf_dir.glob("*.pdf"))

    if not pdf_files:
        print("No PDF files found in 'pdfs/' directory.")
        print("Place your invoice PDFs in the 'pdfs/' folder and re-run.")
        sys.exit(1)

    for pdf_path in pdf_files:
        print(f"\n{'='*60}")
        print(f"File: {pdf_path.name}")
        print(f"{'='*60}")

        try:
            raw_text, source = extract_text(pdf_path)
            print(f"Extraction source: {source.value}")
            print(f"Text length: {len(raw_text)} chars")

            parsed = parse_all(raw_text)
            data = InvoiceData(**parsed, raw_text=raw_text, extraction_source=source)

            print(f"\nExtracted Data:")
            for field, val in data.to_dict().items():
                print(f"  {field:20s}: {val}")

            validation = validate_invoice(data)
            print(f"\nValidation:")
            for field, (valid, msg) in validation["fields"].items():
                status = "✓" if valid else "✗"
                print(f"  {status} {field:20s}: {msg}")
            print(f"\nCompleteness: {validation['completeness_pct']}%")
            print(f"Overall: {'PASS' if validation['valid'] else 'FAIL'}")

        except Exception as e:
            print(f"Error processing {pdf_path.name}: {e}")


if __name__ == "__main__":
    main()
