from fastapi import Request
from fastapi.responses import JSONResponse


def error_response(status_code: int, code: str, message: str, details: dict | None = None, correlation_id: str | None = None):
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "data": None,
            "error": {"code": code, "message": message, "details": details, "correlation_id": correlation_id},
        },
    )


class NotFoundError(Exception):
    def __init__(self, message: str = "not found"):
        self.message = message


class ConflictError(Exception):
    def __init__(self, message: str = "conflict"):
        self.message = message


class ValidationApplicationError(Exception):
    def __init__(self, message: str = "invalid request"):
        self.message = message
