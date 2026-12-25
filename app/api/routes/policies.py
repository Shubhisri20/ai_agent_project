"""Folder-backed policy library, question answering, and answer checking."""

from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import ValidationError

from app.api.routes.checker import check
from app.schemas.checker import CheckRequest, CheckResponse, VerdictSummary
from app.schemas.policies import AskRequest, AskResponse, PolicyCheckRequest, PolicyDocument, PolicyInfo
from app.services.assistant import answer_question
from app.services.checker import check_answer
from app.services.policies import PolicyStore

router = APIRouter(tags=["policies"])


def get_store(request: Request) -> PolicyStore:
    return request.app.state.policy_store


def read_policy(store: PolicyStore, policy_id: str) -> str:
    try:
        return store.read(policy_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, "Policy not found. Refresh the policy list.") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except OSError as exc:
        raise HTTPException(503, "The policy file could not be read.") from exc


@router.get("/policies", response_model=list[PolicyInfo])
def list_policies(store: PolicyStore = Depends(get_store)):
    try:
        return store.list()
    except OSError as exc:
        raise HTTPException(503, "The policy folder could not be read.") from exc


@router.get("/policies/{policy_id}", response_model=PolicyDocument)
def get_policy(policy_id: str, store: PolicyStore = Depends(get_store)):
    return PolicyDocument(id=policy_id, reference=read_policy(store, policy_id))


@router.post("/ask", response_model=AskResponse, summary="Ask the local extractive policy assistant")
def ask(payload: AskRequest, store: PolicyStore = Depends(get_store)):
    reference = read_policy(store, payload.policy_id)
    answer, evidence = answer_question(reference, payload.question)
    # The no-match message is UI feedback, not a factual policy claim.
    claims = check_answer(reference, answer) if evidence else []
    report = CheckResponse(claims=claims, summary=VerdictSummary(
        **Counter(claim["verdict"] for claim in claims)))
    return AskResponse(policy_id=payload.policy_id, answer=answer,
                       matched=bool(evidence), evidence=evidence, check=report)


@router.post("/check-policy", response_model=CheckResponse)
def check_policy(payload: PolicyCheckRequest, store: PolicyStore = Depends(get_store)):
    reference = read_policy(store, payload.policy_id)
    try:
        validated = CheckRequest(reference=reference, answer=payload.answer)
    except ValidationError as exc:
        raise HTTPException(422, exc.errors(include_context=False)) from exc
    return check(validated)
