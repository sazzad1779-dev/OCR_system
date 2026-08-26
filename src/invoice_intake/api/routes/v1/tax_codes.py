from fastapi import APIRouter, Request

router = APIRouter(prefix="/tax-codes", tags=["tax-codes"])


@router.get("")
def list_tax_codes(request: Request):
    return {"success": True, "data": {"items": request.app.state.container.accounting.list_tax_codes()}, "error": None}
