from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

router = APIRouter(prefix="/invoices", tags=["invoices"])


def _envelope(data):
    return {"success": True, "data": data, "error": None}


@router.post("/upload", status_code=200)
def upload_invoices(request: Request, files: list[UploadFile] = File(...)):
    container = request.app.state.container
    records = []
    for upload in files:
        suffix = Path(upload.filename or "").suffix.lower()
        if suffix not in {".pdf", ".jpg", ".jpeg", ".png"}:
            raise HTTPException(status_code=422, detail="unsupported invoice file type")
        invoice_id = str(uuid4())
        target = Path(".invoice_uploads") / f"{invoice_id}{suffix}"
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(upload.file.read())
        records.append({"invoice_id": invoice_id, "file": upload.filename, "status": "QUEUED", "path": str(target)})
    request.app.state.invoices.update({record["invoice_id"]: record for record in records})
    return _envelope({"items": [{key: value for key, value in record.items() if key != "path"} for record in records]})


@router.get("")
def list_invoices(request: Request, status: str | None = None, page: int = 1, page_size: int = 50):
    items = list(request.app.state.invoices.values())
    if status:
        items = [item for item in items if item.get("status") == status]
    start = max(page - 1, 0) * page_size
    return _envelope({"items": items[start:start + page_size], "page": page, "page_size": page_size, "total": len(items)})


@router.get("/{invoice_id}")
def get_invoice(invoice_id: str, request: Request):
    item = request.app.state.invoices.get(invoice_id)
    if not item:
        raise HTTPException(status_code=404, detail="invoice not found")
    return _envelope(item)


@router.post("/{invoice_id}/reprocess")
def reprocess_invoice(invoice_id: str, request: Request):
    item = request.app.state.invoices.get(invoice_id)
    if not item:
        raise HTTPException(status_code=404, detail="invoice not found")
    if item.get("status") == "REGISTERED":
        raise HTTPException(status_code=409, detail="registered invoice cannot be overwritten")
    item["status"] = "QUEUED"
    return _envelope(item)
