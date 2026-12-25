"""HTTP adapter for the independent checker service."""

from collections import Counter

from fastapi import APIRouter

from app.schemas.checker import CheckRequest, CheckResponse, VerdictSummary
from app.services.checker import check_answer

router = APIRouter(tags=["checker"])


@router.post("/check", response_model=CheckResponse, summary="Check an AI answer")
def check(payload: CheckRequest) -> CheckResponse:
    claims = check_answer(payload.reference, payload.answer)
    counts = Counter(claim["verdict"] for claim in claims)
    return CheckResponse(claims=claims, summary=VerdictSummary(**counts))
