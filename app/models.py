"""The shared contract: extract, verify, eval and the server all speak these types."""

from pydantic import BaseModel, Field


class Turn(BaseModel):
    time: str
    speaker: str
    text: str


class ParsedTranscript(BaseModel):
    meeting: str
    date: str
    attendees: list[str]
    turns: list[Turn]
    raw: str


class Commitment(BaseModel):
    """What the model returns for one commitment. None = nobody said it."""

    result: str
    owner: str | None = None
    review: str | None = None
    quote: str


class CheckedCommitment(Commitment):
    """A commitment after our code has checked it against the transcript."""

    verified: bool
    problems: list[str] = Field(default_factory=list)  # why it is unverified, in words
    flags: list[str] = Field(default_factory=list)     # warnings that do not unverify it
    missing: list[str] = Field(default_factory=list)   # "result", "owner", "review date"
    complete: bool                                      # all three parts AND verified
    said_at: str | None = None                          # time of the turn the quote is in
    said_by: str | None = None                          # speaker of that turn


class CheckResult(BaseModel):
    meeting: str
    date: str
    attendees: list[str]
    commitments: list[CheckedCommitment]
    complete_count: int
    turns: list[Turn] = Field(default_factory=list)  # for the transcript view on the screen
    seconds: float | None = None  # how long the model took, filled in by the caller
