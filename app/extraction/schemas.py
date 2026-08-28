from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class RawExtractedLine:
    description: str
    quantity: Optional[int]
    unit: str
    unit_price: Optional[int]
    amount: int
    tax_rate_percent: Optional[int]


@dataclass(frozen=True)
class RawExtractedInvoice:
    supplier_name: str
    registration_no: Optional[str]
    invoice_number: str
    issue_date: str
    due_date: str
    lines: list[RawExtractedLine]
    printed_subtotal: int
    printed_tax: int
    printed_total: int
    confidence: float = 1.0
    warnings: list[str] | None = None

    def to_domain(self, source: str):
        from app.domain.models import ExtractedInvoice, ExtractedLine
        return ExtractedInvoice(self.supplier_name, self.registration_no, self.invoice_number, self.issue_date, self.due_date, [ExtractedLine(line.description, line.quantity, line.unit, line.unit_price, line.amount, line.tax_rate_percent) for line in self.lines], self.printed_subtotal, self.printed_tax, self.printed_total, self.confidence, source, list(self.warnings or []))

    @classmethod
    def _from_dict(cls, data: dict):
        return cls(lines=[RawExtractedLine(**line) for line in data.pop("lines", [])], **data)
