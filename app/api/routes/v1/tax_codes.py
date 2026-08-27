from fastapi import APIRouter, Request

from app.api.errors import error_response

router = APIRouter(prefix="/tax-codes", tags=["tax-codes"])


@router.get("")
async def list_tax_codes(request: Request):
    try:
        codes = request.app.state.container.accounting.list_tax_codes()
    except Exception as exc:
        return error_response(503, "ACCOUNTING_UNAVAILABLE", f"failed to fetch tax codes: {exc}")
    return {"success": True, "data": {"items": codes}, "error": None}
