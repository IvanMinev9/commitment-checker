"""Parse a transcript: header (MEETING, DATE, ATTENDEES) and the turns.

A turn starts with `[time] Name: words`. A line that does not start a turn and follows
one is a wrapped continuation of it (pasted transcripts are often wrapped).
"""

import re

from app.models import ParsedTranscript, Turn

TURN = re.compile(r"^\[(\d{1,2}:\d{2})\]\s+([^:]+?):\s+(.*)$")
ROLE = re.compile(r"\s*\(.*?\)\s*$")
HEADERS = ("MEETING:", "DATE:", "ATTENDEES:")


def _header(lines: list[str], key: str) -> str:
    prefix = f"{key}:"
    for line in lines:
        if line.upper().startswith(prefix):
            return line[len(prefix):].strip()
    return ""


def parse_transcript(text: str) -> ParsedTranscript:
    lines = [line.strip() for line in text.splitlines()]

    attendees_field = _header(lines, "ATTENDEES")
    attendees = [ROLE.sub("", part).strip() for part in attendees_field.split(";")]

    turns: list[Turn] = []
    for line in lines:
        match = TURN.match(line)
        if match:
            time, speaker, words = match.groups()
            turns.append(Turn(time=time, speaker=speaker.strip(), text=words.strip()))
        elif line and turns and not line.upper().startswith(HEADERS):
            turns[-1].text = f"{turns[-1].text} {line}"

    return ParsedTranscript(
        meeting=_header(lines, "MEETING"),
        date=_header(lines, "DATE"),
        attendees=[name for name in attendees if name],
        turns=turns,
        raw=text,
    )
