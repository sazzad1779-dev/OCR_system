from pathlib import Path
from typing import Protocol

from app.domain.models import ExtractedInvoice


class PreparedDocument(Protocol):
    source_path: Path
    pages: list[object]


class InvoiceExtractionProvider(Protocol):
    def extract(self, document: PreparedDocument, *, correlation_id: str) -> ExtractedInvoice:
        ...
