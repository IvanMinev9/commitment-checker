from app.models import Commitment
from app.parse import parse_transcript
from app.verify import check, normalize, verify_commitment


def make(result="Do the thing", owner=None, review=None, quote=""):
    return Commitment(result=result, owner=owner, review=review, quote=quote)


# --- normalize -------------------------------------------------------------

def test_normalize_turns_curly_apostrophe_into_straight():
    assert normalize("I’ll own it") == "I'll own it"


def test_normalize_turns_em_and_en_dash_into_hyphen():
    assert normalize("plan — actually – no") == "plan - actually - no"


def test_normalize_collapses_whitespace_and_line_breaks():
    assert normalize("  by the end\n of   October ") == "by the end of October"


def test_normalize_keeps_case():
    assert normalize("Petar") != normalize("petar")


# --- quote -------------------------------------------------------------------

def test_exact_quote_is_verified(text_a):
    c = make(
        owner="Petar Iliev",
        review="on 29 October",
        quote="I will get late deliveries under 6% by the end of October.",
    )

    checked = verify_commitment(c, parse_transcript(text_a))

    assert checked.verified is True
    assert checked.problems == []


def test_straight_apostrophe_quote_matches_curly_transcript(text_b):
    c = make(owner="Rumen Kolev", review="on Monday", quote="I'll get the build green again by Friday.")

    checked = verify_commitment(c, parse_transcript(text_b))

    assert checked.verified is True


def test_paraphrased_quote_is_unverified(text_a):
    c = make(owner="Petar Iliev", review="on 29 October", quote="I will cut late deliveries below 6% in October.")

    checked = verify_commitment(c, parse_transcript(text_a))

    assert checked.verified is False
    assert any("quote" in p.lower() for p in checked.problems)


def test_quote_with_changed_case_is_unverified(text_a):
    c = make(owner="Petar Iliev", review="on 29 October", quote="i will get late deliveries under 6%")

    assert verify_commitment(c, parse_transcript(text_a)).verified is False


def test_empty_quote_is_unverified(text_a):
    c = make(owner="Petar Iliev", review="on 29 October", quote="  ")

    assert verify_commitment(c, parse_transcript(text_a)).verified is False


# --- review and owner must exist in the transcript ---------------------------

def test_review_words_not_in_transcript_make_it_unverified(text_a):
    c = make(
        owner="Petar Iliev",
        review="on 30 October",
        quote="I will get late deliveries under 6% by the end of October.",
    )

    checked = verify_commitment(c, parse_transcript(text_a))

    assert checked.verified is False
    assert any("review" in p.lower() for p in checked.problems)


def test_owner_who_is_not_an_attendee_and_never_named_is_unverified(text_a):
    c = make(owner="John Smith", review="on 29 October", quote="I will get late deliveries under 6%")

    checked = verify_commitment(c, parse_transcript(text_a))

    assert checked.verified is False
    assert any("owner" in p.lower() for p in checked.problems)


def test_owner_from_attendee_list_is_accepted(text_b):
    c = make(owner="Georgi Dimitrov", review="at the next monthly", quote="Fine, I’ll own the hiring plan.")

    assert verify_commitment(c, parse_transcript(text_b)).verified is True


# --- missing parts and completeness ------------------------------------------

def test_missing_parts_are_named_in_words(text_b):
    c = make(result="Look at the pricing page before the launch",
             quote="Someone needs to look at the pricing page before the launch.")

    checked = verify_commitment(c, parse_transcript(text_b))

    assert checked.verified is True
    assert checked.missing == ["owner", "review date"]
    assert checked.complete is False


def test_blank_strings_count_as_missing(text_b):
    c = make(owner="", review=" ", quote="Someone needs to look at the pricing page before the launch.")

    checked = verify_commitment(c, parse_transcript(text_b))

    assert checked.missing == ["owner", "review date"]
    assert checked.owner is None
    assert checked.review is None


def test_all_three_parts_and_verified_is_complete(text_a):
    c = make(owner="Petar Iliev", review="on 29 October",
             quote="I will get late deliveries under 6% by the end of October.")

    assert verify_commitment(c, parse_transcript(text_a)).complete is True


def test_all_three_parts_but_unverified_is_not_complete(text_a):
    c = make(owner="Petar Iliev", review="on 29 October", quote="Something nobody said.")

    checked = verify_commitment(c, parse_transcript(text_a))

    assert checked.missing == []
    assert checked.complete is False


def test_check_counts_complete_commitments(text_b):
    parsed = parse_transcript(text_b)
    commitments = [
        make(owner="Georgi Dimitrov", review="at the next monthly", quote="Fine, I’ll own the hiring plan."),
        make(quote="Someone needs to look at the pricing page before the launch."),
    ]

    result = check(parsed, commitments)

    assert result.complete_count == 1
    assert len(result.commitments) == 2
    assert result.attendees == parsed.attendees


# --- the quote must sit inside one turn (Task 1b) -----------------------------

def test_verified_quote_records_when_and_who_said_it(text_b):
    c = make(owner="Rumen Kolev", review="on Monday", quote="I’ll get the build green again by Friday.")

    checked = verify_commitment(c, parse_transcript(text_b))

    assert checked.said_at == "14:06"
    assert checked.said_by == "Rumen Kolev"


def test_quote_glued_from_two_turns_is_unverified(text_b):
    c = make(owner="Petar Iliev", review="at the ops meeting on the 27th",
             quote="I’ll take the onboarding emails for new drivers. By when?")

    checked = verify_commitment(c, parse_transcript(text_b))

    assert checked.verified is False
    assert checked.said_at is None


def test_quote_that_copies_the_timestamp_is_unverified(text_b):
    c = make(owner="Rumen Kolev", quote="[14:06] Rumen Kolev: The C++ route optimiser")

    assert verify_commitment(c, parse_transcript(text_b)).verified is False


def test_quote_from_the_header_is_unverified(text_a):
    c = make(quote="Weekly leadership meeting, Lumen Logistics")

    assert verify_commitment(c, parse_transcript(text_a)).verified is False


def test_without_turns_the_quote_is_checked_against_the_whole_text():
    parsed = parse_transcript("Ana will ship the release by Friday.")
    c = make(owner=None, quote="ship the release by Friday")

    assert verify_commitment(c, parsed).verified is True


# --- owner flags ----------------------------------------------------------------

def test_named_owner_who_is_not_an_attendee_is_verified_but_flagged(text_b):
    # "Petar" is spoken in the transcript, but the attendee list says "Petar Iliev"
    c = make(owner="Petar", review="on Monday", quote="Petar can check it with me on Monday.")

    checked = verify_commitment(c, parse_transcript(text_b))

    assert checked.verified is True
    assert checked.flags == ["Owner is not on the attendee list."]


def test_attendee_owner_has_no_flag(text_b):
    c = make(owner="Georgi Dimitrov", review="at the next monthly", quote="Fine, I’ll own the hiring plan.")

    assert verify_commitment(c, parse_transcript(text_b)).flags == []


# --- vague timing is not a review (PRD: "soon" does not count) -----------------

def test_soon_is_not_a_review_and_is_named_as_missing(text_b):
    c = make(owner="Anna-Maria Petrova", review="soon",
             quote="I’ll cut SMB churn to 3% by the end of Q4")

    checked = verify_commitment(c, parse_transcript(text_b))

    assert checked.review is None
    assert checked.missing == ["review date"]
    assert checked.complete is False
    assert checked.flags == ["Review 'soon' is not a day or a meeting, so it does not count."]


def test_vague_review_is_caught_whatever_the_case_and_punctuation(text_b):
    c = make(owner="Anna-Maria Petrova", review="Soon.", quote="I’ll cut SMB churn to 3% by the end of Q4")

    assert verify_commitment(c, parse_transcript(text_b)).review is None


def test_a_day_or_a_meeting_is_kept_as_review(text_b):
    c = make(owner="Rumen Kolev", review="on Monday", quote="I’ll get the build green again by Friday.")

    assert verify_commitment(c, parse_transcript(text_b)).review == "on Monday"
