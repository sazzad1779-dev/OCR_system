from fastapi import APIRouter, HTTPException, Request

router = APIRouter(prefix="/reviews", tags=["reviews"])


def _envelope(data):
    return {"success": True, "data": data, "error": None}


def _review(request: Request, review_id: str):
    item = request.app.state.reviews.get(review_id)
    if not item:
        raise HTTPException(status_code=404, detail="review not found")
    return item


@router.get("")
def list_reviews(request: Request):
    return _envelope({"items": list(request.app.state.reviews.values()), "total": len(request.app.state.reviews)})


@router.get("/{review_id}")
def get_review(review_id: str, request: Request):
    return _envelope(_review(request, review_id))


@router.post("/{review_id}/approve")
def approve_review(review_id: str, request: Request):
    item = _review(request, review_id)
    item["status"] = "APPROVED"
    return _envelope(item)


@router.post("/{review_id}/reject")
def reject_review(review_id: str, request: Request):
    item = _review(request, review_id)
    item["status"] = "REJECTED"
    return _envelope(item)
