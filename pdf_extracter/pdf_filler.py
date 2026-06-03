from pathlib import Path
from typing import Optional

import fitz

from .config import Config
from .logger import get_logger
from .models import InvoiceData

log = get_logger("pdf_filler")


def get_form_fields(template_path: str | Path) -> dict[str, str]:
    doc = fitz.open(template_path)
    fields = {}
    for page in doc:
        for widget in page.widgets():
            field_name = widget.field_name
            field_value = widget.field_value or ""
            if field_name:
                fields[field_name] = str(field_value)
    doc.close()
    return fields


def fill_pdf_form(
    template_path: str | Path,
    field_values: dict[str, str],
    output_path: str | Path,
) -> Path:
    template_path = Path(template_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(str(template_path))

    filled_count = 0
    not_found = []

    for page in doc:
        for widget in page.widgets():
            fn = widget.field_name
            if fn and fn in field_values:
                widget.field_value = field_values[fn]
                widget.update()
                filled_count += 1
            elif fn and fn in field_values:
                not_found.append(fn)

    doc.save(str(output_path), incremental=False, deflate=True)
    doc.close()

    log.info(
        "Filled %d/%d fields in %s -> %s",
        filled_count,
        len(field_values),
        template_path.name,
        output_path.name,
    )
    if not_found:
        log.warning("Fields not found in template: %s", not_found)

    return output_path


def fill_from_invoice(
    data: InvoiceData,
    template_path: str | Path,
    output_path: str | Path,
    field_mapping: dict[str, str],
) -> Path:
    field_values = {}
    for invoice_field, form_field in field_mapping.items():
        val = getattr(data, invoice_field, None)
        if val is not None:
            field_values[form_field] = str(val)
        else:
            field_values[form_field] = ""

    return fill_pdf_form(template_path, field_values, output_path)


def fill_all_mapped_forms(
    data: InvoiceData,
    config: Config,
) -> list[Path]:
    if not config.form_filling_enabled:
        log.info("Form filling is disabled in config")
        return []

    templates_dir = config.templates_dir
    output_dir = config.filled_forms_dir
    mappings = config.form_mappings

    if not templates_dir.exists():
        log.warning("Templates directory not found: %s", templates_dir)
        return []

    result_paths = []

    for form_name, mapping in mappings.items():
        template_rel = mapping.get("template", "")
        template_path = templates_dir / template_rel

        if not template_path.exists():
            log.warning("Template not found: %s", template_path)
            continue

        field_map = mapping.get("fields", {})
        safe_name = form_name.replace(" ", "_").lower()
        output_path = output_dir / f"{safe_name}_filled.pdf"

        try:
            path = fill_from_invoice(data, template_path, output_path, field_map)
            result_paths.append(path)
        except Exception as e:
            log.error("Failed to fill form '%s': %s", form_name, e)

    return result_paths
