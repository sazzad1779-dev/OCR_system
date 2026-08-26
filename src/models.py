from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ExtractedLine:
    description: str
    quantity: Optional[int]
    unit: str
    unit_price: Optional[int]
    amount: int
    tax_rate_percent: Optional[int]


@dataclass
class ExtractedInvoice:
    supplier_name: str
    registration_no: Optional[str]
    invoice_number: str
    issue_date_raw: str
    due_date_raw: str
    lines: List[ExtractedLine]
    printed_subtotal: int
    printed_tax: int
    printed_total: int
    confidence: float
    source: str = "unknown"
    warnings: List[str] = field(default_factory=list)


@dataclass
class APIPayload:
    partner_code: str
    invoice_number: str
    issue_date: str
    due_date: str
    currency: str
    lines: List[Dict[str, Any]]
    subtotal: int
    tax_amount: int
    total_amount: int

    def as_dict(self):
        return {
            "partner_code": self.partner_code,
            "invoice_number": self.invoice_number,
            "issue_date": self.issue_date,
            "due_date": self.due_date,
            "currency": self.currency,
            "lines": self.lines,
            "subtotal": self.subtotal,
            "tax_amount": self.tax_amount,
            "total_amount": self.total_amount,
        }
