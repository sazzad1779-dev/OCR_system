import math
from collections import defaultdict

from .models import CalculatedTotals, NormalizedInvoice

RATES = {"T10": 0.10, "T08": 0.08}


def calculate_totals(invoice: NormalizedInvoice) -> CalculatedTotals:
    subtotal = sum(line.amount for line in invoice.lines)
    grouped = defaultdict(int)
    for line in invoice.lines:
        grouped[line.tax_code] += line.amount
    tax_breakdown = {code: math.floor(amount * RATES[code]) for code, amount in grouped.items()}
    tax_amount = sum(tax_breakdown.values())
    return CalculatedTotals(subtotal, tax_breakdown, tax_amount, subtotal + tax_amount)
