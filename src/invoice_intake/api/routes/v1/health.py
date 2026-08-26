from fastapi import APIRouter, Request

router = APIRouter(tags=["health"])


@router.get("/health")
def health(request: Request):
    container = request.app.state.container
    try:
        registered = len(container.accounting.list_invoices())
        accounting = "ok"
    except Exception:
        registered = None
        accounting = "unavailable"
    return {"success": True, "data": {"status": "ok", "accounting": accounting, "registered_invoices": registered, "provider": container.settings.provider, "model": container.settings.model}, "error": None}
