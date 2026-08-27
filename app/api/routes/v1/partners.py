from fastapi import APIRouter, Request

from app.api.errors import error_response

router = APIRouter(prefix="/partners", tags=["partners"])


@router.get("")
async def list_partners(request: Request):
    try:
        partners = request.app.state.container.accounting.list_partners()
    except Exception as exc:
        return error_response(503, "ACCOUNTING_UNAVAILABLE", f"failed to fetch partners: {exc}")
    return {"success": True, "data": {"items": partners}, "error": None}
