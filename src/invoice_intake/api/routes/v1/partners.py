from fastapi import APIRouter, Request

router = APIRouter(prefix="/partners", tags=["partners"])


@router.get("")
def list_partners(request: Request):
    return {"success": True, "data": {"items": request.app.state.container.accounting.list_partners()}, "error": None}
