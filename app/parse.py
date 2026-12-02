"""Parse a transcript: header (MEETING, DATE, ATTENDEES) and the turns.

A turn starts with `[time] Name: words`. A line that does not start a turn and follows
one is a wrapped continuation of it (pasted transcripts are often wrapped).

Everything here is linear in the input size: plain string methods, no regular expression
that can backtrack. The server accepts pasted text of up to 200k characters, and an
earlier regex version took minutes on hostile input of that size.
"""

import re

from app.models import ParsedTranscript, Turn

TIME = re.compile(r"\d{1,2}:\d{2}")  # only ever matched against at most 5 characters
HEADERS = ("MEETING:", "DATE:", "ATTENDEES:")


def _header(lines: list[str], key: str) -> str:
    prefix = f"{key}:"
    for line in lines:
        if line[: len(prefix)].upper() == prefix:
            return line[len(prefix):].strip()
    return ""


def _name_without_role(part: str) -> str:
    """'Petar Iliev (Head of Operations)' -> 'Petar Iliev'."""
    name = part.strip()
    if name.endswith(")") and "(" in name:
        name = name[: name.find("(")]
    return name.strip()


def _turn_start(line: str) -> tuple[str, str, str] | None:
    """(time, speaker, words) if the line starts a turn, else None."""
    if not line.startswith("["):
        return None
    close = line.find("]", 1, 7)
    if close == -1 or not TIME.fullmatch(line[1:close]):
        return None
    rest = line[close + 1:]
    if not rest[:1].isspace():
        return None
    speaker, colon, words = rest.partition(":")
    if not colon or not speaker.strip() or not words[:1].isspace() or not words.strip():
        return None
    return line[1:close], speaker.strip(), words.strip()


def parse_transcript(text: str) -> ParsedTranscript:
    lines = [line.strip() for line in text.splitlines()]

    attendees = [_name_without_role(part) for part in _header(lines, "ATTENDEES").split(";")]

    starts: list[tuple[str, str]] = []
    texts: list[list[str]] = []  # the words of each turn, joined once at the end
    for line in lines:
        turn = _turn_start(line)
        if turn:
            time, speaker, words = turn
            starts.append((time, speaker))
            texts.append([words])
        elif line and texts and not line[:10].upper().startswith(HEADERS):
            texts[-1].append(line)

    return ParsedTranscript(
        meeting=_header(lines, "MEETING"),
        date=_header(lines, "DATE"),
        attendees=[name for name in attendees if name],
        turns=[Turn(time=t, speaker=s, text=" ".join(parts)) for (t, s), parts in zip(starts, texts)],
        raw=text,
    )
