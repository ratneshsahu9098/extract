from pathlib import Path

from .models import InvoiceData
from .forms import build_all_forms


def generate_filled_form_text(data: InvoiceData, form_name: str = "Invoice Form") -> str:
    forms = build_all_forms(data)
    form = next((f for f in forms if f.name == form_name), forms[0])

    lines = [
        f"{'='*50}",
        f"  {form.name}",
        f"{'='*50}",
        "",
    ]
    for field in form.fields:
        value = str(field.value) if field.value is not None else "[MISSING]"
        req = " *" if field.required else ""
        lines.append(f"  {field.label:25s} {req}: {value}")

    lines.extend([
        "",
        f"{'='*50}",
        f"  Status: {'COMPLETE' if form.is_complete() else 'INCOMPLETE'}",
        f"{'='*50}",
    ])
    return "\n".join(lines)


def write_filled_form_report(
    data: InvoiceData, output_path: str | Path, form_name: str = "Invoice Form"
) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    content = generate_filled_form_text(data, form_name)
    output_path.write_text(content, encoding="utf-8")
    return output_path


def write_all_form_reports(data: InvoiceData, output_dir: str | Path) -> list[Path]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for form in build_all_forms(data):
        safe_name = form.name.replace(" ", "_").lower()
        path = output_dir / f"{safe_name}_report.txt"
        content = generate_filled_form_text(data, form.name)
        path.write_text(content, encoding="utf-8")
        paths.append(path)
    return paths
