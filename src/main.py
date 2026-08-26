import argparse
import os
from pathlib import Path

try:
    from .api_client import AccountingClient
    from .extractor import extract_fixture, extract_openai, fixture_data
    from .matcher import match_supplier
    from .models import ExtractedInvoice, ExtractedLine
    from .normalizer import normalize_date, to_api_payload
    from .reporter import print_summary, write_report
    from .validator import validate
except ImportError:
    from api_client import AccountingClient
    from extractor import extract_fixture, extract_openai, fixture_data
    from matcher import match_supplier
    from models import ExtractedInvoice, ExtractedLine
    from normalizer import normalize_date, to_api_payload
    from reporter import print_summary, write_report
    from validator import validate


def normalize(raw: ExtractedInvoice) -> ExtractedInvoice:
    return ExtractedInvoice(
        raw.supplier_name,
        raw.registration_no,
        raw.invoice_number,
        normalize_date(raw.issue_date_raw),
        normalize_date(raw.due_date_raw),
        [ExtractedLine(line.description, line.quantity, line.unit, line.unit_price, line.amount, line.tax_rate_percent) for line in raw.lines],
        raw.printed_subtotal,
        raw.printed_tax,
        raw.printed_total,
        raw.confidence,
        raw.source,
        list(raw.warnings),
    )


def process(path, raw, client, partners, existing):
    result = {"file": path.name, "source": raw.source, "status": "REVIEW", "warnings": list(raw.warnings), "confidence": raw.confidence}
    try:
        invoice = normalize(raw)
    except (KeyError, TypeError, ValueError) as error:
        result.update({"status": "REVIEW", "reason": f"normalization_error: {error}"})
        return result
    result.update({"extracted_supplier": invoice.supplier_name, "invoice_number": invoice.invoice_number, "issue_date": invoice.issue_date_raw, "due_date": invoice.due_date_raw, "line_count": len(invoice.lines)})
    match = match_supplier(invoice.supplier_name, invoice.registration_no, partners)
    result["supplier_confidence"] = match["confidence"]
    if not match["partner"]:
        result.update({"status": "FAILED", "reason": "PARTNER_NOT_FOUND" if match["reason"] == "no_match" else match["reason"]})
        return result
    partner = match["partner"]
    result["partner_code"] = partner["partner_code"]
    if any(record["partner_code"] == partner["partner_code"] and record["invoice_number"] == invoice.invoice_number for record in existing):
        result.update({"status": "DUPLICATE", "reason": "already_registered"})
        return result
    validation = validate(invoice)
    result["validation"] = validation
    result["warnings"].extend(validation["warnings"])
    if not validation["passed"]:
        result.update({"status": "REVIEW", "reason": "; ".join(validation["errors"])})
        return result
    if result["warnings"]:
        result.update({"status": "REVIEW", "reason": "manual_review_warning"})
        return result
    payload = to_api_payload(invoice, partner["partner_code"], validation["calculated"])
    status, body = client.post_invoice(payload)
    if status == 201:
        result.update({"status": "REGISTERED", "accounting_id": body["data"]["accounting_id"]})
    elif body.get("error", {}).get("code") == "DUPLICATE_INVOICE":
        result.update({"status": "DUPLICATE", "reason": "api_duplicate"})
    else:
        result.update({"status": "FAILED", "reason": body.get("error", {}).get("code", f"HTTP_{status}"), "api_error": body.get("error")})
    return result


def main():
    parser = argparse.ArgumentParser(description="Extract and safely register invoices")
    parser.add_argument("--invoices-dir", default="take-home/invoices")
    parser.add_argument("--api-url", default="http://localhost:8080")
    parser.add_argument("--output", "--report", dest="output", default="report.json")
    parser.add_argument("--mode", choices=("fixture", "openai"), default="fixture")
    args = parser.parse_args()
    client = AccountingClient(args.api_url, os.environ.get("ACCOUNTING_API_KEY", "demo-key-1234"))
    partners = client.get_partners()
    client.get_tax_codes()
    existing = client.get_invoices()
    fixtures = fixture_data()
    results = []
    for path in sorted(Path(args.invoices_dir).iterdir()):
        if not path.is_file() or path.suffix.lower() not in (".pdf", ".jpg", ".jpeg", ".png"):
            continue
        if args.mode == "openai":
            raw = extract_openai(str(path))
        elif path.name in fixtures:
            raw = extract_fixture(str(path), fixtures)
        else:
            results.append({"file": path.name, "source": "offline_fixture", "status": "REVIEW", "reason": "image_only_pdf_requires_vision_ocr" if path.name == "invoice_09.pdf" else "no_fixture_available"})
            continue
        results.append(process(path, raw, client, partners, existing))
        if results[-1]["status"] == "REGISTERED":
            existing.append({"partner_code": results[-1]["partner_code"], "invoice_number": results[-1]["invoice_number"]})
    report = write_report(args.output, results)
    print_summary(report)


if __name__ == "__main__":
    main()
