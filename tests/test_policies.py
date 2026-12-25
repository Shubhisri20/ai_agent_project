from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.assistant import answer_question
from app.services.policies import PolicyStore


@pytest.fixture
def library(tmp_path):
    folder = tmp_path / "policies"
    folder.mkdir()
    (folder / "returns.txt").write_text(
        "Customers can return unused items within 30 days of delivery.\n"
        "Refunds are issued to the original payment method.\n"
        "Gift cards cannot be refunded.\n"
        "Standard delivery takes 5 business days.\n", encoding="utf-8")
    return folder


@pytest.fixture
def client(library):
    with TestClient(create_app(policy_dir=library)) as test_client:
        yield test_client


def test_library_reads_new_files_without_restart(client, library):
    assert client.get("/api/v1/policies").json() == [{"id": "returns.txt", "name": "Returns"}]
    (library / "subscription.md").write_text("The free trial lasts 14 days.", encoding="utf-8-sig")
    (library / "ignored.pdf").write_bytes(b"not a text policy")
    (library / ".hidden.txt").write_text("Hidden file", encoding="utf-8")
    (library / "nested").mkdir()
    assert len(client.get("/api/v1/policies").json()) == 2
    response = client.get("/api/v1/policies/subscription.md")
    assert response.status_code == 200
    assert response.json()["reference"] == "The free trial lasts 14 days."


def test_question_uses_selected_policy_and_checks_answer(client):
    response = client.post("/api/v1/ask", json={"policy_id": "returns.txt", "question": "Can gift cards be refunded?"})
    assert response.status_code == 200
    result = response.json()
    assert result["policy_id"] == "returns.txt"
    assert result["matched"] is True
    assert result["answer"] == "Gift cards cannot be refunded."
    assert result["evidence"] == ["Gift cards cannot be refunded"]
    assert result["check"]["summary"]["supported"] == 1


def test_question_with_no_match_makes_no_policy_claims(client):
    response = client.post("/api/v1/ask", json={"policy_id": "returns.txt", "question": "Do I earn loyalty points?"})
    assert response.status_code == 200
    result = response.json()
    assert result["matched"] is False
    assert result["evidence"] == []
    assert result["check"]["claims"] == []
    assert sum(result["check"]["summary"].values()) == 0


def test_manual_check_uses_current_file(client, library):
    payload = {"policy_id": "returns.txt", "answer": "Standard delivery takes 2 business days."}
    first = client.post("/api/v1/check-policy", json=payload)
    assert first.json()["claims"][0]["verdict"] == "contradicted"
    (library / "returns.txt").write_text(payload["answer"], encoding="utf-8")
    second = client.post("/api/v1/check-policy", json=payload)
    assert second.json()["claims"][0]["verdict"] == "supported"


@pytest.mark.parametrize("policy_id", ["../secret.txt", "..\\secret.txt", "C:\\secret.txt", "/secret.txt", "returns.txt:secret", "missing.txt", ".hidden.txt"])
def test_arbitrary_paths_cannot_be_read(client, library, policy_id):
    (library.parent / "secret.txt").write_text("Private outside file", encoding="utf-8")
    response = client.post("/api/v1/ask", json={"policy_id": policy_id, "question": "What is private?"})
    assert response.status_code == 404
    assert "Private outside file" not in response.text


@pytest.mark.parametrize("content", [b"", b"   ", b"...!?", b"\xff\xfeinvalid", b"x" * 200_001, b"x" * 50_001, b"Sentence. " * 501],
                         ids=["empty", "blank", "punctuation", "encoding", "byte-limit", "character-limit", "statement-limit"])
def test_invalid_policy_returns_useful_error(client, library, content):
    (library / "invalid.txt").write_bytes(content)
    response = client.get("/api/v1/policies/invalid.txt")
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)


@pytest.mark.parametrize("question", ["", "   ", "x" * 2001, None, 123],
                         ids=["empty", "blank", "too-long", "null", "number"])
def test_question_validation(client, question):
    assert client.post("/api/v1/ask", json={"policy_id": "returns.txt", "question": question}).status_code == 422


def test_answer_limit_is_validated(client):
    response = client.post("/api/v1/check-policy", json={"policy_id": "returns.txt", "answer": "A claim. " * 101})
    assert response.status_code == 422


def test_long_extracted_answer_does_not_crash(client, library):
    (library / "long.txt").write_text("Refunds " + "available " * 1500 + ".", encoding="utf-8")
    response = client.post("/api/v1/ask", json={"policy_id": "long.txt", "question": "Refunds?"})
    assert response.status_code == 200
    assert response.json()["check"]["summary"]["supported"] == 1


def test_empty_or_missing_folder(tmp_path):
    with TestClient(create_app(policy_dir=tmp_path / "missing")) as client:
        assert client.get("/api/v1/policies").json() == []


def test_frontend_and_assets_are_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Ask the policy" in response.text
    for path in ["/static/styles.css", "/static/app.js"]:
        assert client.get(path).status_code == 200
    assert client.get("/static/../app/main.py").status_code == 404


def test_assistant_keeps_limits_and_conditions_verbatim():
    reference = "Returns are accepted within 30 days if items are unused."
    answer, evidence = answer_question(reference, "Can I return used items after 60 days?")
    assert answer == reference
    assert evidence == [reference.rstrip(".")]


def test_link_outside_folder_is_rejected(library, monkeypatch):
    # Exercise link rejection without requiring Windows symlink privileges.
    original = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda path: path.name == "returns.txt" or original(path))
    store = PolicyStore(library)
    assert store.list() == []
    with pytest.raises(FileNotFoundError):
        store.read("returns.txt")
