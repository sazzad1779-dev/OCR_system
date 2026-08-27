from fastapi import APIRouter, Request

from app.api.errors import error_response
from app.api.schemas import ReviewAction

router = APIRouter(prefix="/reviews", tags=["reviews"])


def _api_service(request: Request):
    return request.app.state.api_service


def _sanitize(record: dict) -> dict:
    return {key: value for key, value in record.items() if key != "path"}


@router.get("")
async def list_reviews(request: Request):
    items = _api_service(request).store.list_reviews()
    return {"success": True, "data": {"items": items, "total": len(items)}, "error": None}


@router.get("/{review_id}")
async def get_review(review_id: str, request: Request):
    item = _api_service(request).store.get_review(review_id)
    if not item:
        return error_response(404, "NOT_FOUND", "review not found")
    return {"success": True, "data": item, "error": None}


@router.post("/{review_id}/approve")
async def approve_review(review_id: str, request: Request, action: ReviewAction | None = None):
    try:
        record = _api_service(request).approve(review_id, corrections=action.corrections if action else None)
    except KeyError:
        return error_response(404, "NOT_FOUND", "review not found")
    except ValueError as exc:
        return error_response(422, "VALIDATION_ERROR", str(exc))
    return {"success": True, "data": _sanitize(record), "error": None}


@router.post("/{review_id}/reject")
async def reject_review(review_id: str, request: Request, action: ReviewAction | None = None):
    try:
        review = _api_service(request).reject(review_id, reason=action.comment if action else None)
    except KeyError:
        return error_response(404, "NOT_FOUND", "review not found")
    return {"success": True, "data": review, "error": None}
