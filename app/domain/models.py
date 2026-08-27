from dataclasses import dataclass, field
from typing import Any, Optional
from app.domain.enums import ProcessingStatus

@dataclass(frozen=True)
class ExtractedLine:
    description: str
    quantity: Optional[int]
    unit: str
    unit_price: Optional[int]
    amount: int
    tax_rate_percent: Optional[int]


@dataclass(frozen=True)
class ExtractedInvoice:
    supplier_name: str
    registration_no: Optional[str]
    invoice_number: str
    issue_date_raw: str
    due_date_raw: str
    lines: list[ExtractedLine]
    printed_subtotal: int
    printed_tax: int
    printed_total: int
    confidence: float
    source: str = "unknown"
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class NormalizedLine:
    description: str
    quantity: Optional[int]
    unit: str
    unit_price: Optional[int]
    amount: int
    tax_code: str


@dataclass(frozen=True)
class NormalizedInvoice:
    supplier_name: str
    registration_no: Optional[str]
    invoice_number: str
    issue_date: str
    due_date: str
    lines: list[NormalizedLine]
    printed_subtotal: int
    printed_tax: int
    printed_total: int
    confidence: float
    source: str
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CalculatedTotals:
    subtotal: int
    tax_breakdown: dict[str, int]
    tax_amount: int
    total_amount: int


@dataclass(frozen=True)
class ValidationResult:
    passed: bool
    errors: list[str]
    warnings: list[str]
    calculated: CalculatedTotals


@dataclass(frozen=True)
class SupplierMatch:
    partner: Optional[dict[str, Any]]
    confidence: float
    reason: str


@dataclass(frozen=True)
class APIPayload:
    partner_code: str
    invoice_number: str
    issue_date: str
    due_date: str
    currency: str
    lines: list[dict[str, Any]]
    subtotal: int
    tax_amount: int
    total_amount: int

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


@dataclass(frozen=True)
class RegistrationResult:
    status_code: int
    body: dict[str, Any]


@dataclass
class InvoiceProcessingResult:
    file: str
    status: ProcessingStatus
    source: str = "unknown"
    confidence: Optional[float] = None
    extracted_supplier: Optional[str] = None
    partner_code: Optional[str] = None
    invoice_number: Optional[str] = None
    issue_date: Optional[str] = None
    due_date: Optional[str] = None
    warnings: list[str] = field(default_factory=list)
    reason: Optional[str] = None
    validation: Optional[dict[str, Any]] = None
    accounting_id: Optional[str] = None
    api_error: Optional[dict[str, Any]] = None
    review_data: dict[str, Any] = field(default_factory=dict)
