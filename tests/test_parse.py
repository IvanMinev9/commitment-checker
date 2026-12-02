from app.parse import parse_transcript


def test_reads_meeting_and_date_from_header(text_a):
    parsed = parse_transcript(text_a)

    assert parsed.meeting == "Weekly leadership meeting, Lumen Logistics"
    assert parsed.date == "Thursday 1 October 2026"


def test_attendees_are_names_without_roles(text_a):
    parsed = parse_transcript(text_a)

    assert parsed.attendees == [
        "Elena Marinova",
        "Georgi Dimitrov",
        "Anna-Maria Petrova",
        "Petar Iliev",
    ]


def test_attendee_role_with_spaces_is_stripped(text_b):
    parsed = parse_transcript(text_b)

    assert parsed.attendees[-1] == "Rumen Kolev"
    assert len(parsed.attendees) == 5


def test_reads_every_turn_with_time_speaker_and_words(text_a):
    parsed = parse_transcript(text_a)

    assert len(parsed.turns) == 10
    first = parsed.turns[0]
    assert first.time == "09:02"
    assert first.speaker == "Elena Marinova"
    assert first.text == "First topic, late deliveries. We were at 11% late in September."


def test_transcript_without_header_still_yields_turns():
    parsed = parse_transcript("[10:00] Ana Ivanova: I will ship it by Friday.")

    assert parsed.meeting == ""
    assert parsed.attendees == []
    assert parsed.turns[0].speaker == "Ana Ivanova"


def test_keeps_the_raw_text_for_quote_checks(text_b):
    parsed = parse_transcript(text_b)

    assert parsed.raw == text_b


def test_a_wrapped_turn_keeps_its_continuation_lines():
    text = (
        "ATTENDEES: Ana Ivanova (CEO)\n\n"
        "[10:00] Ana Ivanova: I will ship the release\n"
        "by Friday. We review it on Monday.\n"
        "[10:01] Ana Ivanova: Done."
    )

    parsed = parse_transcript(text)

    assert len(parsed.turns) == 2
    assert parsed.turns[0].text == "I will ship the release by Friday. We review it on Monday."


# --- hostile input stays fast (the server accepts up to 200k characters) -----------

import time

import pytest


@pytest.mark.parametrize("text", [
    "ATTENDEES: " + "(" * 200_000,
    "ATTENDEES: a" + " " * 200_000 + "b",
    "[10:00]" + " " * 200_000 + "x",
    "[10:00] " + "a " * 100_000,
])
def test_parsing_is_linear_on_hostile_input(text):
    started = time.perf_counter()
    parse_transcript(text)
    assert time.perf_counter() - started < 0.5


def test_role_with_nested_parentheses_is_stripped():
    parsed = parse_transcript("ATTENDEES: Ana Ivanova (Head of Sales (EU))")

    assert parsed.attendees == ["Ana Ivanova"]


def test_turn_without_a_colon_is_not_a_turn():
    parsed = parse_transcript("[10:00] Ana Ivanova said nothing")

    assert parsed.turns == []
