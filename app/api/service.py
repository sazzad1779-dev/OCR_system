from pathlib import Path
from typing import Any
from uuid import uuid4

from app.domain.enums import ProcessingStatus
from app.pipeline.graph import InvoiceBatchService


class InvoiceAPIService:
    def __init__(self, container, store):
        self.container = container
        self.store = store

    def process_file(self, invoice_id: str, path: Path, filename: str):
        partners = self.container.accounting.list_partners()
        existing = self.container.accounting.list_invoices()
        state = self.container.graph.invoke(path, partners=partners, existing=existing, source_name=filename)
        result = InvoiceBatchService._result(state, path)
        result.update({"invoice_id": invoice_id, "file": filename, "correlation_id": state.get("correlation_id")})
        record = self.store.update_invoice(invoice_id, result)
        if record is None:
            raise KeyError(invoice_id)
        if result["status"] == ProcessingStatus.REVIEW.value:
            review = {
                "review_id": str(uuid4()),
                "invoice_id": invoice_id,
                "status": "OPEN",
                "reason": result.get("reason"),
                "warnings": result.get("warnings", []),
                "suggested_correction": result.get("review_data", {}),
            }
            self.store.add_review(review)
            self.store.update_invoice(invoice_id, {"review_id": review["review_id"]})
            result["review_id"] = review["review_id"]
        return self.store.get_invoice(invoice_id)

    def create_upload(self, invoice_id: str, filename: str, path: Path):
        self.store.add_invoice({"invoice_id": invoice_id, "file": filename, "path": str(path), "status": "PROCESSING"})
        return self.process_file(invoice_id, path, filename)

    def reprocess(self, invoice_id: str):
        invoice = self.store.get_invoice(invoice_id)
        if invoice is None:
            raise KeyError(invoice_id)
        if invoice.get("status") == ProcessingStatus.REGISTERED.value:
            raise ValueError("registered invoice cannot be overwritten")
        return self.process_file(invoice_id, Path(invoice["path"]), invoice["file"])

    def approve(self, review_id: str, corrections: dict[str, Any] | None = None):
        review = self.store.get_review(review_id)
        if review is None:
            raise KeyError(review_id)
        invoice = self.store.get_invoice(review["invoice_id"])
        if invoice is None:
            raise KeyError(review["invoice_id"])
        if review["status"] != "OPEN":
            raise ValueError("review is already closed")
        if corrections:
            invoice = self.store.update_invoice(invoice["invoice_id"], {"review_corrections": corrections})
        if invoice.get("payload") is None:
            raise ValueError("review does not contain a safe accounting payload")
        payload = invoice["payload"]
        registration = self.container.accounting.register(payload)
        if registration.status_code == 201:
            self.store.update_invoice(invoice["invoice_id"], {"status": ProcessingStatus.REGISTERED.value, "accounting_id": registration.body.get("data", {}).get("accounting_id")})
            self.store.update_invoice(invoice["invoice_id"], {"api_error": None})
        else:
            self.store.update_invoice(invoice["invoice_id"], {"status": ProcessingStatus.FAILED.value, "api_error": registration.body.get("error")})
        self.store.update_invoice(invoice["invoice_id"], {"review_status": "APPROVED"})
        review.update({"status": "APPROVED"})
        return self.store.get_invoice(invoice["invoice_id"])

    def reject(self, review_id: str, reason: str | None = None):
        review = self.store.get_review(review_id)
        if review is None:
            raise KeyError(review_id)
        review.update({"status": "REJECTED", "rejection_reason": reason})
        self.store.update_invoice(review["invoice_id"], {"review_status": "REJECTED"})
        return review
