"""Exercise the HTTP contract and original examples through FastAPI."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from examples import CASES, REFERENCE


@pytest.fixture
def client():
    with TestClient(create_app()) as test_client:
        yield test_client


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_example_cases(client, case):
    response = client.post("/api/v1/check", json={"reference": REFERENCE, "answer": case["answer"]})
    assert response.status_code == 200
    body = response.json()
    assert [claim["verdict"] for claim in body["claims"]] == case["expected"]
    assert set(body["summary"]) == {"supported", "not_supported", "uncertain", "contradicted"}
    assert sum(body["summary"].values()) == len(body["claims"])
    for verdict, count in body["summary"].items():
        assert count == case["expected"].count(verdict)
    assert all(claim["reason"] for claim in body["claims"])


@pytest.mark.parametrize("payload", [
    {},
    {"reference": REFERENCE},
    {"reference": "", "answer": "Test"},
    {"reference": "   ", "answer": "Test"},
    {"reference": "...!?", "answer": "Test"},
    {"reference": 123, "answer": "Test"},
    {"reference": REFERENCE, "answer": None},
    {"reference": REFERENCE, "answer": ["Test"]},
    {"reference": REFERENCE, "answer": "Test", "unexpected": True},
    {"reference": "x" * 50_001, "answer": "Test"},
    {"reference": REFERENCE, "answer": "x" * 10_001},
    {"reference": "A statement. " * 501, "answer": "Test"},
    {"reference": REFERENCE, "answer": "A claim. " * 101},
])
def test_invalid_requests_return_validation_errors(client, payload):
    response = client.post("/api/v1/check", json=payload)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


def test_malformed_json(client):
    response = client.post("/api/v1/check", content="{", headers={"Content-Type": "application/json"})
    assert response.status_code == 422


def test_empty_answer(client):
    response = client.post("/api/v1/check", json={"reference": REFERENCE, "answer": ""})
    assert response.status_code == 200
    assert response.json() == {
        "claims": [],
        "summary": {"supported": 0, "not_supported": 0, "uncertain": 0, "contradicted": 0},
    }


def test_documentation_exposes_request_and_response(client):
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json").json()
    operation = schema["paths"]["/api/v1/check"]["post"]
    assert operation["requestBody"]["required"] is True
    assert "200" in operation["responses"]
    assert "422" in operation["responses"]
