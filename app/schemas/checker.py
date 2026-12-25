"""Validated HTTP request and response contracts."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.checker import split_claims, tokens

Verdict = Literal["supported", "not_supported", "uncertain", "contradicted"]


class CheckRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        json_schema_extra={
            "examples": [{
                "reference": "Delivery takes 5 days. Gift cards cannot be refunded.",
                "answer": "Delivery takes 2 days. Gift cards cannot be refunded.",
            }]
        },
    )

    reference: str = Field(min_length=1, max_length=50_000,
                           description="Authoritative English reference text.")
    answer: str = Field(max_length=10_000,
                       description="AI answer to check. An empty answer returns no claims.")

    @field_validator("reference")
    @classmethod
    def validate_reference(cls, value: str) -> str:
        if not any(tokens(part) for part in split_claims(value)):
            raise ValueError("Reference must contain a statement with recognizable text.")
        if len(split_claims(value)) > 500:
            raise ValueError("Reference must contain at most 500 statements.")
        return value

    @field_validator("answer")
    @classmethod
    def validate_answer(cls, value: str) -> str:
        if len(split_claims(value)) > 100:
            raise ValueError("Answer must contain at most 100 claims.")
        return value


class ClaimResponse(BaseModel):
    claim: str
    verdict: Verdict
    evidence: str | None
    reason: str


class VerdictSummary(BaseModel):
    supported: int = Field(default=0, ge=0)
    not_supported: int = Field(default=0, ge=0)
    uncertain: int = Field(default=0, ge=0)
    contradicted: int = Field(default=0, ge=0)


class CheckResponse(BaseModel):
    claims: list[ClaimResponse]
    summary: VerdictSummary
