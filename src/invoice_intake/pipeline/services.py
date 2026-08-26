from datetime import date
from difflib import SequenceMatcher
from pathlib import Path
from typing import Sequence

from invoice_intake.domain.calculations import calculate_totals
from invoice_intake.domain.enums import ProcessingStatus, ReasonCode
from invoice_intake.domain.models import ExtractedInvoice, NormalizedInvoice, NormalizedLine, SupplierMatch, ValidationResult


class NormalizerService:
    def normalize_date(self, raw: str) -> str:
        text = raw.strip()
        import re
        match = re.fullmatch(r"(令和|平成|昭和)(\d+|元)年(\d+)月(\d+)日", text)
        if match:
            era, year, month, day = match.groups()
            starts = {"令和": 2019, "平成": 1989, "昭和": 1926}
            return date(starts[era] + (1 if year == "元" else int(year)) - 1, int(month), int(day)).isoformat()
        for pattern in (r"(\d{4})年(\d{1,2})月(\d{1,2})日", r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})"):
            match = re.fullmatch(pattern, text)
            if match:
                return date(*(int(value) for value in match.groups())).isoformat()
        return date.fromisoformat(text).isoformat()

    def clean_amount(self, raw) -> int:
        if isinstance(raw, int) and not isinstance(raw, bool):
            return raw
        text = str(raw).strip().replace("¥", "").replace("円", "").replace(",", "").replace(" ", "")
        negative = text.startswith(("△", "▲", "-"))
        value = int(text.lstrip("△▲-"))
        return -value if negative else value

    def map_tax_code(self, rate: int | None, *, single_rate: int | None = None) -> str:
        rate = single_rate if rate is None else rate
        if rate == 8:
            return "T08"
        if rate == 10:
            return "T10"
        raise ValueError(ReasonCode.MISSING_TAX_RATE.value)

    def normalize(self, invoice: ExtractedInvoice) -> NormalizedInvoice:
        rates = {line.tax_rate_percent for line in invoice.lines if line.tax_rate_percent is not None}
        single_rate = next(iter(rates)) if len(rates) == 1 else None
        lines = [NormalizedLine(line.description, line.quantity, line.unit, line.unit_price, self.clean_amount(line.amount), self.map_tax_code(line.tax_rate_percent, single_rate=single_rate)) for line in invoice.lines]
        return NormalizedInvoice(invoice.supplier_name, invoice.registration_no, invoice.invoice_number, self.normalize_date(invoice.issue_date_raw), self.normalize_date(invoice.due_date_raw), lines, self.clean_amount(invoice.printed_subtotal), self.clean_amount(invoice.printed_tax), self.clean_amount(invoice.printed_total), invoice.confidence, invoice.source, list(invoice.warnings))


class SupplierMatcherService:
    def match(self, supplier_name: str, registration_no: str | None, partners: Sequence[dict]) -> SupplierMatch:
        candidates = [(partner["name"], partner) for partner in partners]
        candidates += [(alias, partner) for partner in partners for alias in partner.get("aliases", [])]
        for name, partner in candidates:
            if name == supplier_name:
                if registration_no and registration_no != partner.get("registration_no"):
                    return SupplierMatch(None, 0.0, ReasonCode.REGISTRATION_NUMBER_CONFLICT.value)
                return SupplierMatch(partner, 1.0, "exact_or_alias")
        name, partner = max(candidates, key=lambda item: SequenceMatcher(None, supplier_name, item[0]).ratio(), default=(None, None))
        score = SequenceMatcher(None, supplier_name, name).ratio() if name else 0.0
        compatible = partner and (not registration_no or registration_no == partner.get("registration_no"))
        return SupplierMatch(partner if score >= 0.9 and compatible else None, round(score, 3), "fuzzy_candidate" if score >= 0.7 else ReasonCode.UNKNOWN_SUPPLIER.value)


class InvoiceValidationService:
    def validate(self, invoice: NormalizedInvoice) -> ValidationResult:
        errors, warnings = [], []
        try:
            if date.fromisoformat(invoice.due_date) < date.fromisoformat(invoice.issue_date):
                errors.append("due_date_before_issue_date")
        except ValueError:
            errors.append("invalid_date")
        if not invoice.lines:
            errors.append("no_lines")
        for index, line in enumerate(invoice.lines):
            if line.tax_code not in {"T08", "T10"}:
                errors.append(f"line_{index}_invalid_tax_code")
            if line.quantity is not None and line.unit_price is not None and abs(line.quantity * line.unit_price - line.amount) > 2:
                warnings.append(f"line_{index}_math_mismatch")
        calculated = calculate_totals(invoice)
        if invoice.printed_subtotal != calculated.subtotal:
            errors.append("subtotal_mismatch")
        if invoice.printed_tax != calculated.tax_amount:
            errors.append("tax_amount_mismatch")
        if invoice.printed_total != calculated.total_amount:
            errors.append("total_amount_mismatch")
        if invoice.printed_total <= 0:
            errors.append("non_positive_total")
        return ValidationResult(not errors, errors, warnings, calculated)
