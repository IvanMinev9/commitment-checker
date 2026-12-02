"""The whole pipeline in one place: parse -> extract (model) -> verify (code)."""

import time
from collections.abc import Callable

from app.extract import extract
from app.models import CheckResult, Commitment, ParsedTranscript
from app.parse import parse_transcript
from app.verify import check

Extractor = Callable[[ParsedTranscript], list[Commitment]]


def run_check(text: str, extractor: Extractor = extract) -> CheckResult:
    parsed = parse_transcript(text)
    started = time.perf_counter()
    commitments = extractor(parsed)
    result = check(parsed, commitments)
    result.seconds = round(time.perf_counter() - started, 1)
    return result
