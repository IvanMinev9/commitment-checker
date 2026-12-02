"""Ask Claude for the commitments in a transcript, as schema-checked JSON.

One prompt and one JSON schema, two ways to reach the model (env EXTRACTOR):
  api  Anthropic SDK with structured outputs; needs ANTHROPIC_API_KEY.
  cli  `claude -p --json-schema ...` through the Claude Code login; no key needed.
The model only proposes. app/verify.py decides what is verified.
"""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile

from dotenv import load_dotenv
from pydantic import ValidationError

from app.models import Commitment, ParsedTranscript

load_dotenv()

DEFAULT_MODEL = "claude-sonnet-5-5"
CLI_TIMEOUT_SECONDS = 120

SYSTEM_PROMPT = """\
You read the transcript of a leadership meeting and list every commitment in it, for a
coach who will send the list to the team without re-reading the transcript. A wrong or
invented detail is worse than an empty one.

A commitment is anything the meeting agreed will be done, even when nobody took it.
- "Someone needs to look at X" followed by agreement ("Agreed.") is a commitment with no owner.
- An idea nobody agreed to ("We could maybe try X at some point") is NOT a commitment.
- Something explicitly parked or not decided ("I don't want to decide that today", "park it") is NOT a commitment.
- A commitment taken back later in the meeting ("forget it, we drop that") is NOT a commitment.

For each commitment return:
- result: what will be done, in one short plain sentence, in the speaker's terms. Keep the
  numbers and dates as they were said. Do not work out calendar dates, add explanations or
  comment on who said what.
- owner: the one person who took it on: "I will...", "I'll own...", or someone who accepted
  when asked. Use the full name exactly as it is written in the attendee list.
  - A person who only checks, reviews or helps is not the owner.
  - If ownership is handed over during the conversation, the owner is the person who finally took it.
  - If two or more people take it, or only "we" / "the team" / "someone" does, owner is null.
  - If nobody took it, owner is null. Never guess.
- review: the words someone said for WHEN progress will be reviewed or checked: a day or a
  named meeting, e.g. "on 29 October", "at the board call on Monday", "at the next monthly",
  "here on the 15th". Copy only those few words, exactly as said: not a sentence, not a
  calendar date you worked out, no explanation.
  - A delivery deadline ("by Friday", "by 16 October", "the 20th") is NOT a review.
  - Vague timing ("soon", "later", "at some point", "next week", "end of month") is NOT a review.
  - If no review was said, review is null. Never guess.
- quote: the exact words from ONE turn that state the commitment, copied character for
  character (same spelling, case and punctuation, no timestamp, no speaker name). Never
  join words from different turns and never use "..." or "[...]". Usually the sentence where
  the owner takes it on; for a commitment with no owner, the sentence that states it.

Return the commitments in the order they appear. If there are none, return an empty list."""

SCHEMA = {
    "type": "object",
    "properties": {
        "commitments": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "result": {
                        "type": "string",
                        "description": "What will be done, one short sentence, no commentary.",
                    },
                    "owner": {
                        "type": ["string", "null"],
                        "description": "Full attendee name of the one person who took it, or null.",
                    },
                    "review": {
                        "type": ["string", "null"],
                        "description": "Only the exact words said for when progress is reviewed, e.g. 'on Monday', or null.",
                    },
                    "quote": {
                        "type": "string",
                        "description": "Exact words copied from one turn. No '...', no joining turns.",
                    },
                },
                "required": ["result", "owner", "review", "quote"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["commitments"],
    "additionalProperties": False,
}

PROMPT_HASH = hashlib.sha256(
    (SYSTEM_PROMPT + json.dumps(SCHEMA, sort_keys=True)).encode("utf-8")
).hexdigest()[:8]


class ExtractionError(RuntimeError):
    """The model could not be reached or returned something we cannot use."""


def backend_name() -> str:
    return os.environ.get("EXTRACTOR", "cli").strip().lower() or "cli"


def model_name() -> str:
    return os.environ.get("CLAUDE_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL


def user_message(parsed: ParsedTranscript) -> str:
    attendees = "\n".join(f"- {name}" for name in parsed.attendees) or "- (no attendee list given)"
    return (
        f"Attendees (use these exact names for owner):\n{attendees}\n\n"
        f"Transcript:\n<transcript>\n{parsed.raw}\n</transcript>"
    )


def _call_api(user: str, model: str) -> dict:
    import anthropic

    try:
        client = anthropic.Anthropic()
        response = client.beta.messages.create(
            model=model,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user}],
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except TypeError as e:
        # the SDK raises TypeError when it finds no credentials at all
        if "authentication" not in str(e).lower():
            raise
        raise ExtractionError("No API key: set ANTHROPIC_API_KEY in .env, or use EXTRACTOR=cli.") from e
    except anthropic.AuthenticationError as e:
        raise ExtractionError("The API key is missing or wrong (ANTHROPIC_API_KEY).") from e
    except anthropic.RateLimitError as e:
        raise ExtractionError("Rate limited by the API. Try again in a minute.") from e
    except anthropic.APIStatusError as e:
        raise ExtractionError(f"The API returned an error ({e.status_code}): {e.message}") from e
    except anthropic.APIConnectionError as e:
        raise ExtractionError("Could not reach the API. Check the internet connection.") from e

    if response.stop_reason == "refusal":
        raise ExtractionError("The model declined this transcript.")
    if response.stop_reason == "max_tokens":
        raise ExtractionError("The answer was cut off (too long).")
    text = next((b.text for b in response.content if b.type == "text"), None)
    if text is None:
        raise ExtractionError("The model returned no answer.")
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise ExtractionError("The model's answer was not valid JSON.") from e


def _call_cli(user: str, model: str) -> dict:
    exe = shutil.which("claude")
    if exe is None:
        raise ExtractionError("Claude Code ('claude') is not installed or not on PATH.")
    command = [
        exe, "-p",
        "--output-format", "json",
        "--json-schema", json.dumps(SCHEMA),
        "--system-prompt", SYSTEM_PROMPT,
        "--model", model,
        "--tools", "",               # no tools: it only reads the text we send
        "--setting-sources", "",     # ignore the user's hooks and settings
        "--no-session-persistence",
    ]
    try:
        # run outside the project so no CLAUDE.md from here is picked up
        done = subprocess.run(
            command, input=user, capture_output=True, text=True, encoding="utf-8",
            timeout=CLI_TIMEOUT_SECONDS, cwd=tempfile.gettempdir(),
        )
    except subprocess.TimeoutExpired as e:
        raise ExtractionError(f"Claude Code did not answer within {CLI_TIMEOUT_SECONDS} s.") from e

    try:
        reply = json.loads(done.stdout)
    except json.JSONDecodeError as e:
        detail = (done.stderr or done.stdout or "").strip()[:300]
        raise ExtractionError(f"Claude Code failed (exit {done.returncode}): {detail}") from e
    if reply.get("is_error") or "structured_output" not in reply:
        detail = str(reply.get("result") or reply.get("subtype") or "no structured output")[:300]
        raise ExtractionError(f"Claude Code returned an error: {detail}")
    return reply["structured_output"]


def to_commitments(data: dict) -> list[Commitment]:
    try:
        return [Commitment.model_validate(item) for item in data["commitments"]]
    except (KeyError, TypeError, ValidationError) as e:
        raise ExtractionError(f"The model's answer did not match the schema: {e}") from e


def extract(parsed: ParsedTranscript) -> list[Commitment]:
    backend = backend_name()
    user = user_message(parsed)
    if backend == "api":
        data = _call_api(user, model_name())
    elif backend == "cli":
        data = _call_cli(user, model_name())
    else:
        raise ExtractionError(f"Unknown EXTRACTOR '{backend}'. Use 'api' or 'cli'.")
    return to_commitments(data)
