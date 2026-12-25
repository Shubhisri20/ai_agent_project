"""Contracts for folder-backed checking and local policy questions."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.checker import CheckResponse


class PolicyInfo(BaseModel):
    id: str
    name: str


class PolicyDocument(BaseModel):
    id: str
    reference: str


class PolicyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    policy_id: str = Field(min_length=1, max_length=255)


class AskRequest(PolicyRequest):
    question: str = Field(min_length=1, max_length=2_000)

    @field_validator("question")
    @classmethod
    def nonblank_question(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Enter a question.")
        return value.strip()


class PolicyCheckRequest(PolicyRequest):
    answer: str = Field(max_length=10_000)


class AskResponse(BaseModel):
    policy_id: str
    answer: str
    matched: bool
    evidence: list[str]
    check: CheckResponse
