"""Invoice contract. Validation checks supplied evidence, not the original image."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import Field, model_validator

from document_automation.contracts import ContractModel, Text

InvoiceField = Literal[
    "document_type",
    "supplier_name",
    "customer_name",
    "invoice_number",
    "invoice_date",
    "due_date",
    "net_amount",
    "tax_amount",
    "total_amount",
    "currency",
    "iban",
]
EvidenceState = Literal[
    "source_matched",
    "visual_candidate",
    "unverified",
    "missing",
    "conflict",
]


class InvoiceData(ContractModel):
    document_type: Literal["invoice"] | None = None
    supplier_name: Text | None = None
    customer_name: Text | None = None
    invoice_number: Text | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    net_amount: Decimal | None = None
    tax_amount: Decimal | None = None
    total_amount: Decimal | None = None
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    iban: Text | None = None


class Evidence(ContractModel):
    field: InvoiceField
    state: EvidenceState
    raw_value: Text | None = None
    source_id: Text | None = None
    page: int | None = Field(default=None, ge=1)
    excerpt: Text | None = None
    origin: Literal["pdf_text", "ocr"] | None = None

    @model_validator(mode="after")
    def check_source(self):
        if self.state in ("source_matched", "visual_candidate"):
            expected = "pdf_text" if self.state == "source_matched" else "ocr"
            if (
                self.origin != expected
                or self.source_id is None
                or self.page is None
                or self.raw_value is None
                or self.excerpt is None
                or self.raw_value not in self.excerpt
            ):
                raise ValueError("matched evidence requires a matching source excerpt")
        if self.state == "missing" and any(
            v is not None
            for v in (
                self.raw_value,
                self.source_id,
                self.page,
                self.excerpt,
                self.origin,
            )
        ):
            raise ValueError("missing evidence cannot contain a source claim")
        return self


class Diagnostic(ContractModel):
    code: Text
    message: Text
    severity: Literal["warning", "error"] = "warning"
    field: InvoiceField | None = None


class InvoiceResult(ContractModel):
    contract_version: Literal["invoice/1.0"] = "invoice/1.0"
    status: Literal["received", "processing", "completed", "needs_review", "failed"]
    data: InvoiceData = Field(default_factory=InvoiceData)
    evidence: tuple[Evidence, ...] = ()
    diagnostics: tuple[Diagnostic, ...] = ()

    @model_validator(mode="after")
    def check_result(self):
        for field in InvoiceData.model_fields:
            value = getattr(self.data, field)
            claims = [e for e in self.evidence if e.field == field]
            if value is not None and not any(
                e.state in ("source_matched", "visual_candidate") for e in claims
            ):
                raise ValueError(f"{field} requires source evidence")
        if self.status == "completed":
            if any(e.state != "source_matched" for e in self.evidence):
                raise ValueError("unresolved evidence requires review")
            if self.diagnostics:
                raise ValueError("diagnostics require review")
            required = (
                "document_type",
                "supplier_name",
                "invoice_number",
                "invoice_date",
                "total_amount",
                "currency",
            )
            if any(getattr(self.data, field) is None for field in required):
                raise ValueError("completed invoice requires core fields")
        if self.status in ("received", "processing", "failed") and any(
            getattr(self.data, field) is not None for field in InvoiceData.model_fields
        ):
            raise ValueError("unfinished or failed result cannot expose selected data")
        return self
