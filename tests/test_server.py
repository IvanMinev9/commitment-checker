"""The server with the model replaced by a stub: no network, no key."""

import pytest
from fastapi.testclient import TestClient

from app import check as pipeline
from app import server
from app.extract import ExtractionError
from app.models import Commitment


def fake_extract(parsed):
    return [
        Commitment(result="Look at the pricing page before the launch",
                   quote="Someone needs to look at the pricing page before the launch."),
        Commitment(result="Get the build green again by Friday", owner="Rumen Kolev",
                   review="on Monday", quote="I’ll get the build green again by Friday."),
    ]


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(pipeline, "extract", fake_extract)
    return TestClient(server.app)


def test_check_returns_cards_and_the_complete_count(client, text_b):
    response = client.post("/api/check", json={"transcript": text_b})

    assert response.status_code == 200
    body = response.json()
    assert body["complete_count"] == 1
    assert [c["missing"] for c in body["commitments"]] == [["owner", "review date"], []]
    assert body["commitments"][1]["said_at"] == "14:06"


def test_empty_transcript_gets_a_readable_422(client):
    response = client.post("/api/check", json={"transcript": "   "})

    assert response.status_code == 422
    assert "Paste a transcript first." in response.text


def test_model_failure_becomes_a_502_with_the_reason(monkeypatch, text_b):
    def broken(parsed):
        raise ExtractionError("Claude Code did not answer within 120 s.")

    monkeypatch.setattr(pipeline, "extract", broken)

    response = TestClient(server.app).post("/api/check", json={"transcript": text_b})

    assert response.status_code == 502
    assert response.json()["detail"] == "Claude Code did not answer within 120 s."


def test_samples_are_listed_and_served(client):
    assert client.get("/api/info").json()["samples"] == ["A", "B"]
    assert client.get("/api/samples/A").text.startswith("MEETING:")
    assert client.get("/api/samples/..%2Fx").status_code == 404


def test_the_page_is_served(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "Commitment Checker" in response.text
