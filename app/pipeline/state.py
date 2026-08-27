from typing import Any, TypedDict


class InvoiceGraphState(TypedDict, total=False):
    source_path: Any
    correlation_id: str
    document: Any
    raw_invoice: Any
    invoice: Any
    partners: list[dict]
    existing: list[dict]
    match: Any
    validation: Any
    payload: Any
    registration: Any
    status: str
    warnings: list[str]
    reason: str
    accounting_id: str
    api_error: dict
    source_name: str
    finished: bool
