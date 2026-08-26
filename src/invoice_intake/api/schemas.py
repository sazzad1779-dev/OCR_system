from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Pagination:
    page: int = 1
    page_size: int = 50


@dataclass(frozen=True)
class ReviewAction:
    comment: Optional[str] = None


@dataclass(frozen=True)
class ErrorResponse:
    code: str
    message: str
    correlation_id: str
