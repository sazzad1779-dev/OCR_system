from typing import Any

from pydantic import BaseModel, Field


class ErrorBody(BaseModel):
    code: str
    message: str
    correlation_id: str | None = None
    details: dict[str, Any] | None = None


class Envelope(BaseModel):
    success: bool
    data: Any = None
    error: ErrorBody | None = None


class ReviewAction(BaseModel):
    comment: str | None = Field(default=None, max_length=2000)
    corrections: dict[str, Any] | None = None


class InvoiceListQuery(BaseModel):
    status: str | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=100)
