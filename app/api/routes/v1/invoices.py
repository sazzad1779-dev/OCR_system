from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, Request, UploadFile

from app.api.errors import error_response

router = APIRouter(prefix="/invoices", tags=["invoices"])

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}


def _api_service(request: Request):
    return request.app.state.api_service


def _sanitize(record: dict) -> dict:
    result = {key: value for key, value in record.items() if key != "path"}
    return result


@router.post("/upload")
async def upload_invoices(request: Request, files: list[UploadFile] = File(...)):
    api = _api_service(request)
    if not files:
        return error_response(422, "VALIDATION_ERROR", "at least one file is required")

    invalid = [f.filename for f in files if not f.filename or Path(f.filename).suffix.lower() not in ALLOWED_EXTENSIONS]
    if invalid:
        return error_response(422, "VALIDATION_ERROR", "unsupported file type", {"files": invalid})

    settings = request.app.state.container.settings
    upload_dir = Path(settings.upload_dir or ".invoice_uploads")
    upload_dir.mkdir(parents=True, exist_ok=True)
    max_bytes = settings.upload_max_mb * 1024 * 1024

    results = []
    for upload in files:
        content = await upload.read()
        if len(content) > max_bytes:
            return error_response(413, "FILE_TOO_LARGE", f"file exceeds {settings.upload_max_mb} MB")
        invoice_id = str(uuid4())
        original_name = upload.filename or "unknown"
        suffix = Path(original_name).suffix.lower()
        target = upload_dir / f"{invoice_id}{suffix}"
        target.write_bytes(content)
        record = api.create_upload(invoice_id, original_name, target)
        results.append(_sanitize(record))

    return {"success": True, "data": {"items": results}, "error": None}


@router.get("")
async def list_invoices(request: Request, status: str | None = None, page: int = 1, page_size: int = 50):
    if page < 1:
        return error_response(422, "VALIDATION_ERROR", "page must be >= 1")
    if page_size < 1 or page_size > 100:
        return error_response(422, "VALIDATION_ERROR", "page_size must be between 1 and 100")

    api = _api_service(request)
    items = api.store.list_invoices()
    if status:
        items = [item for item in items if item.get("status") == status]
    total = len(items)
    start = (page - 1) * page_size
    page_items = items[start:start + page_size]
    return {"success": True, "data": {"items": [_sanitize(item) for item in page_items], "page": page, "page_size": page_size, "total": total}, "error": None}


@router.get("/{invoice_id}")
async def get_invoice(invoice_id: str, request: Request):
    record = _api_service(request).store.get_invoice(invoice_id)
    if not record:
        return error_response(404, "NOT_FOUND", "invoice not found")
    return {"success": True, "data": _sanitize(record), "error": None}


@router.post("/{invoice_id}/reprocess")
async def reprocess_invoice(invoice_id: str, request: Request):
    try:
        record = _api_service(request).reprocess(invoice_id)
    except KeyError:
        return error_response(404, "NOT_FOUND", "invoice not found")
    except ValueError as exc:
        return error_response(409, "CONFLICT", str(exc))
    return {"success": True, "data": _sanitize(record), "error": None}
