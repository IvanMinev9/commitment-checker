"""The parts of extract that need no model: schema handling and clear errors."""

import pytest

from app.extract import ExtractionError, extract, to_commitments
from app.parse import parse_transcript


def test_valid_answer_becomes_commitments():
    data = {"commitments": [{"result": "R", "owner": None, "review": "on Monday", "quote": "Q"}]}

    [c] = to_commitments(data)

    assert (c.result, c.owner, c.review, c.quote) == ("R", None, "on Monday", "Q")


def test_answer_that_breaks_the_schema_is_a_clear_error():
    with pytest.raises(ExtractionError, match="did not match the schema"):
        to_commitments({"commitments": [{"owner": "X"}]})


def test_api_backend_without_a_key_says_so(monkeypatch):
    monkeypatch.setenv("EXTRACTOR", "api")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)

    with pytest.raises(ExtractionError, match="No API key"):
        extract(parse_transcript("[10:00] Ana: I will do it."))


def test_unknown_backend_is_a_clear_error(monkeypatch):
    monkeypatch.setenv("EXTRACTOR", "magic")

    with pytest.raises(ExtractionError, match="Unknown EXTRACTOR"):
        extract(parse_transcript("[10:00] Ana: I will do it."))
