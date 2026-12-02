from pathlib import Path

import pytest

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


@pytest.fixture
def text_a() -> str:
    return (SAMPLES / "transcript_A.txt").read_text(encoding="utf-8")


@pytest.fixture
def text_b() -> str:
    return (SAMPLES / "transcript_B.txt").read_text(encoding="utf-8")
