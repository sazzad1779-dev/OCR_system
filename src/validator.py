import math
from collections import defaultdict
from datetime import date

try:
    from .models import ExtractedInvoice
except ImportError:
    from models import ExtractedInvoice

RATES = {"T10": 0.10, "T08": 0.08}


def _line_values(invoice):
    if isinstance(invoice, ExtractedInvoice):
        return [{"amount": line.amount, "tax_code": f"T{line.tax_rate_percent:02d}"} for line in invoice.lines]
    return invoice


def recalculate(invoice: ExtractedInvoice):
    lines = _line_values(invoice)
    subtotal = sum(line["amount"] for line in lines)
    by_tax = defaultdict(int)
    for line in lines:
        by_tax[line["tax_code"]] += line["amount"]
    tax_breakdown = {code: math.floor(amount * RATES[code]) for code, amount in by_tax.items()}
    tax_amount = sum(tax_breakdown.values())
    return {"subtotal": subtotal, "tax_amount": tax_amount, "tax_breakdown": tax_breakdown, "total_amount": subtotal + tax_amount}


def validate(invoice: ExtractedInvoice):
    errors = []
    warnings = []
    try:
        issue = date.fromisoformat(invoice.issue_date_raw)
        due = date.fromisoformat(invoice.due_date_raw)
        if due < issue:
            errors.append("due_date_before_issue_date")
    except (AttributeError, ValueError):
        errors.append("invalid_date")
    if not invoice.lines:
        errors.append("no_lines")
    for index, line in enumerate(invoice.lines):
        if line.tax_rate_percent not in (8, 10):
            errors.append(f"line_{index}_invalid_tax_code")
        if not isinstance(line.amount, int) or isinstance(line.amount, bool):
            errors.append(f"line_{index}_invalid_amount")
        if line.quantity is not None and line.unit_price is not None and abs(line.quantity * line.unit_price - line.amount) > 2:
            warnings.append(f"line_{index}_math_mismatch")
    calculated = recalculate(invoice)
    expected = {"subtotal": invoice.printed_subtotal, "tax_amount": invoice.printed_tax, "total_amount": invoice.printed_total}
    for field in expected:
        if expected[field] != calculated[field]:
            errors.append(f"{field}_mismatch")
    if invoice.printed_total <= 0:
        errors.append("non_positive_total")
    return {"passed": not errors, "errors": errors, "warnings": warnings, "calculated": calculated}
