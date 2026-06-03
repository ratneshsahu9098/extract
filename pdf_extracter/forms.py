from dataclasses import dataclass, field
from typing import Any

from .models import InvoiceData


@dataclass
class FormField:
    label: str
    value: Any = None
    required: bool = False


@dataclass
class Form:
    name: str
    fields: list[FormField] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {f.label: f.value for f in self.fields}

    def is_complete(self) -> bool:
        return all(f.value is not None or not f.required for f in self.fields)

    def missing_required(self) -> list[str]:
        return [f.label for f in self.fields if f.required and f.value is None]


def build_invoice_form(data: InvoiceData) -> Form:
    return Form(
        name="Invoice Form",
        fields=[
            FormField("Invoice No", data.invoice_no, required=True),
            FormField("Invoice Date", data.invoice_date, required=True),
            FormField("Party Name", data.party_name, required=True),
            FormField("Amount", float(data.amount) if data.amount else None, required=True),
        ],
    )


def build_tax_form(data: InvoiceData) -> Form:
    return Form(
        name="Tax Form",
        fields=[
            FormField("GSTIN", data.gstin, required=True),
            FormField("Invoice No", data.invoice_no, required=True),
            FormField("Invoice Date", data.invoice_date, required=True),
            FormField("Party Name", data.party_name, required=True),
            FormField("Amount", float(data.amount) if data.amount else None, required=True),
        ],
    )


def build_transport_form(data: InvoiceData) -> Form:
    return Form(
        name="Transport Form",
        fields=[
            FormField("Vehicle No", data.vehicle_no, required=True),
            FormField("Origin", data.origin),
            FormField("Destination", data.destination),
            FormField("Party Name", data.party_name),
        ],
    )


def build_erp_form(data: InvoiceData) -> Form:
    return Form(
        name="ERP Form",
        fields=[
            FormField("Invoice No", data.invoice_no, required=True),
            FormField("Invoice Date", data.invoice_date, required=True),
            FormField("GSTIN", data.gstin, required=True),
            FormField("Vehicle No", data.vehicle_no),
            FormField("Party Name", data.party_name, required=True),
            FormField("Origin", data.origin),
            FormField("Destination", data.destination),
            FormField("Amount", float(data.amount) if data.amount else None, required=True),
        ],
    )


def build_all_forms(data: InvoiceData) -> list[Form]:
    return [
        build_invoice_form(data),
        build_tax_form(data),
        build_transport_form(data),
        build_erp_form(data),
    ]
