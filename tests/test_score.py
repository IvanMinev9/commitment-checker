import json
from pathlib import Path

import pytest

from app.models import Commitment
from app.parse import parse_transcript
from app.verify import check
from eval.score import score

SAMPLES = Path(__file__).resolve().parent.parent / "samples"

PERFECT_B = [
    Commitment(result="Look at the pricing page before the launch",
               quote="Someone needs to look at the pricing page before the launch."),
    Commitment(result="Draft the depot hiring plan in two weeks", owner="Georgi Dimitrov",
               review="at the next monthly", quote="Fine, I’ll own the hiring plan."),
    Commitment(result="Get the build green again by Friday", owner="Rumen Kolev",
               review="on Monday", quote="I’ll get the build green again by Friday."),
    Commitment(result="Write the onboarding emails for new drivers by the 20th", owner="Petar Iliev",
               review="at the ops meeting on the 27th", quote="I’ll take the onboarding emails for new drivers."),
    Commitment(result="Cut SMB churn to 3% by the end of Q4", owner="Anna-Maria Petrova",
               quote="I’ll cut SMB churn to 3% by the end of Q4"),
]


@pytest.fixture
def expected_b() -> dict:
    return json.loads((SAMPLES / "expected_B.json").read_text(encoding="utf-8"))


def scored(commitments, expected, text_b):
    checked = check(parse_transcript(text_b), commitments).commitments
    return score("B", checked, expected)


def failed(result) -> list[str]:
    return [c["id"] for c in result["checks"] if not c["passed"]]


def test_perfect_output_scores_full_marks(expected_b, text_b):
    result = scored(PERFECT_B, expected_b, text_b)

    assert result["points"] == result["max"] == 16
    assert result["extras"] == []
    assert result["unverified"] == 0


def test_checker_named_as_owner_loses_exactly_the_owner_point(expected_b, text_b):
    wrong = [c.model_copy(update={"owner": "Petar Iliev"}) if "build" in c.result else c for c in PERFECT_B]

    result = scored(wrong, expected_b, text_b)

    assert result["points"] == 15
    assert failed(result) == ["B/build green/owner"]


def test_deadline_taken_as_review_loses_the_review_point(expected_b, text_b):
    wrong = [c.model_copy(update={"review": "by the end of Q4"}) if "churn" in c.result else c for c in PERFECT_B]

    result = scored(wrong, expected_b, text_b)

    assert failed(result) == ["B/SMB churn/review"]


def test_idea_returned_as_commitment_loses_the_not_commitment_point(expected_b, text_b):
    idea = Commitment(result="Try a referral bonus", owner="Anna-Maria Petrova",
                      quote="We could maybe try a referral bonus at some point.")

    result = scored([*PERFECT_B, idea], expected_b, text_b)

    assert failed(result) == ["B/not:referral bonus"]
    assert result["extras"] == ["Try a referral bonus"]


def test_missing_commitment_loses_all_three_points(expected_b, text_b):
    result = scored(PERFECT_B[1:], expected_b, text_b)

    assert result["points"] == 13
    assert failed(result) == ["B/pricing page/found", "B/pricing page/owner", "B/pricing page/review"]


def test_key_matches_the_quote_when_the_result_is_reworded(expected_b, text_b):
    reworded = [c.model_copy(update={"result": "Fix CI"}) if "build" in c.result else c for c in PERFECT_B]

    assert scored(reworded, expected_b, text_b)["points"] == 16
