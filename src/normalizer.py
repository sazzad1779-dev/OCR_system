import re
from datetime import date
from typing import Any

try:
    from .models import APIPayload, ExtractedInvoice
except ImportError:
    from models import APIPayload, ExtractedInvoice


def clean_amount(value: Any) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    text = str(value).strip().replace(",", "").replace("¥", "").replace("円", "").replace(" ", "")
    negative = text.startswith(("△", "▲", "-"))
    amount = int(text.lstrip("△▲-"))
    return -amount if negative else amount


def normalize_date(raw: str) -> str:
    text = str(raw).strip()
    match = re.fullmatch(r"(令和|平成|昭和)(\d+|元)年(\d+)月(\d+)日", text)
    if match:
        era, year, month, day = match.groups()
        starts = {"令和": 2019, "平成": 1989, "昭和": 1926}
        if era not in starts:
            raise ValueError("unsupported Japanese era")
        year_number = 1 if year == "元" else int(year)
        return date(starts[era] + year_number - 1, int(month), int(day)).isoformat()
    for pattern in (r"(\d{4})年(\d{1,2})月(\d{1,2})日", r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})"):
        match = re.fullmatch(pattern, text)
        if match:
            year, month, day = (int(part) for part in match.groups())
            return date(year, month, day).isoformat()
    return date.fromisoformat(text).isoformat()


def map_tax_code(rate_percent: int | None, invoice_context=None) -> str:
    if rate_percent == 10:
        return "T10"
    if rate_percent == 8:
        return "T08"
    raise ValueError("tax rate is missing or unsupported")


def to_api_payload(invoice: ExtractedInvoice, partner_code: str, calculated: dict) -> APIPayload:
    lines = [{
        "description": line.description,
        "quantity": line.quantity,
        "unit": line.unit,
        "unit_price": line.unit_price,
        "amount": line.amount,
        "tax_code": map_tax_code(line.tax_rate_percent),
    } for line in invoice.lines]
    return APIPayload(partner_code, invoice.invoice_number, normalize_date(invoice.issue_date_raw), normalize_date(invoice.due_date_raw), "JPY", lines, calculated["subtotal"], calculated["tax_amount"], calculated["total_amount"])
