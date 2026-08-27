from fastapi import APIRouter, Request

from app.api.errors import error_response

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(request: Request):
    container = request.app.state.container
    try:
        registered = len(container.accounting.list_invoices())
        accounting_status = "ok"
    except Exception as exc:
        registered = None
        accounting_status = f"unavailable: {exc}"
    return {
        "success": True,
        "data": {
            "status": "ok",
            "accounting": accounting_status,
            "registered_invoices": registered,
            "provider": container.settings.provider,
            "model": container.settings.model,
        },
        "error": None,
    }
