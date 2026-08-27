from threading import RLock
from typing import Any


class InMemoryInvoiceStore:
    def __init__(self):
        self._invoices: dict[str, dict[str, Any]] = {}
        self._reviews: dict[str, dict[str, Any]] = {}
        self._lock = RLock()

    def add_invoice(self, record: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._invoices[record["invoice_id"]] = record
            return record

    def get_invoice(self, invoice_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self._invoices.get(invoice_id)

    def list_invoices(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._invoices.values())

    def update_invoice(self, invoice_id: str, changes: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            record = self._invoices.get(invoice_id)
            if record is None:
                return None
            record.update(changes)
            return record

    def add_review(self, review: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._reviews[review["review_id"]] = review
            return review

    def get_review(self, review_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self._reviews.get(review_id)

    def list_reviews(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._reviews.values())
