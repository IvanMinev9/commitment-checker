"""Check the model's output against the transcript. Pure code, deliberately strict.

Only three normalisations are allowed: curly quotes -> straight, dashes -> hyphen,
whitespace collapsed. Case is kept. No fuzzy matching: a paraphrase is unverified.
A quote must sit inside one turn's words, so it cannot glue two turns together or
copy a timestamp or the header.
"""

import re

from app.models import CheckedCommitment, CheckResult, Commitment, ParsedTranscript, Turn

_CHARS = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'",
    "“": '"', "”": '"', "„": '"',
    "–": "-", "—": "-", "−": "-",
})
_SPACE = re.compile(r"\s+")

NOT_ATTENDEE = "Owner is not on the attendee list."

# The method: a review is a day or a named meeting. These say neither, so they never count,
# whatever the model returns. Compared after lower-casing and dropping end punctuation.
VAGUE_REVIEWS = {
    "soon", "later", "at some point", "sometime", "some time", "eventually",
    "in the future", "next week", "next month", "end of month", "at the end of the month",
    "in a few weeks", "at a later date", "later on", "down the line",
}


def _vague(review: str) -> bool:
    words = normalize(review).lower().strip(" .,!?;:")
    for prefix in ("let's revisit it ", "revisit it ", "review it ", "we review it "):
        words = words.removeprefix(prefix)
    return words in VAGUE_REVIEWS


def normalize(text: str) -> str:
    return _SPACE.sub(" ", text.translate(_CHARS)).strip()


def _blank_to_none(value: str | None) -> str | None:
    return value.strip() if value and value.strip() else None


def _found(words: str, transcript: str) -> bool:
    needle = normalize(words)
    return bool(needle) and needle in transcript


def find_turn(quote: str, parsed: ParsedTranscript) -> Turn | None:
    """The first turn whose words contain the quote, word for word."""
    needle = normalize(quote)
    if not needle:
        return None
    return next((t for t in parsed.turns if needle in normalize(t.text)), None)


def verify_commitment(c: Commitment, parsed: ParsedTranscript) -> CheckedCommitment:
    transcript = normalize(parsed.raw)
    owner = _blank_to_none(c.owner)
    review = _blank_to_none(c.review)
    result = c.result.strip()

    problems: list[str] = []
    flags: list[str] = []

    if review and _vague(review):
        flags.append(f"Review '{review}' is not a day or a meeting, so it does not count.")
        review = None

    turn = find_turn(c.quote, parsed) if parsed.turns else None
    quote_ok = turn is not None if parsed.turns else _found(c.quote, transcript)
    if not quote_ok:
        problems.append("Quote not found word for word in one turn of the transcript.")

    if review and not _found(review, transcript):
        problems.append("Review date words not found in the transcript.")

    if owner and owner not in parsed.attendees:
        if not _found(owner, transcript):
            problems.append("Owner is not an attendee and is not named in the transcript.")
        elif parsed.attendees:
            flags.append(NOT_ATTENDEE)

    missing = [
        name
        for name, value in (("result", result), ("owner", owner), ("review date", review))
        if not value
    ]
    verified = not problems

    return CheckedCommitment(
        result=result,
        owner=owner,
        review=review,
        quote=c.quote,
        verified=verified,
        problems=problems,
        flags=flags,
        missing=missing,
        complete=verified and not missing,
        said_at=turn.time if turn else None,
        said_by=turn.speaker if turn else None,
    )


def check(parsed: ParsedTranscript, commitments: list[Commitment]) -> CheckResult:
    checked = [verify_commitment(c, parsed) for c in commitments]
    return CheckResult(
        meeting=parsed.meeting,
        date=parsed.date,
        attendees=parsed.attendees,
        commitments=checked,
        complete_count=sum(c.complete for c in checked),
        turns=parsed.turns,
    )
