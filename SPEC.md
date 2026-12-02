# Spec: Commitment Checker — V1

Status: approved for planning (2026-12-02)

## Objective

A Fast Track coach pastes a meeting transcript right after a session and, within a minute,
gets every commitment the meeting agreed to, with what each one is missing called out,
so they can send the follow-up without re-reading the transcript.

The method: every commitment needs **a written result**, **one owner who can decide**, and
**a date when progress is reviewed**. Missing any one is the "broken link" we surface.

Success = the coach sends the list without opening the transcript. Therefore:
**nothing invented** (no guessed owners, no guessed dates) and **every commitment backed by
exact words someone said, checked in code**.

Definitions:
- **Commitment**: anything the meeting agreed will be done, even when nobody took it
  ("Someone needs to look at the pricing page" + "Agreed." → commitment, owner null).
- **Not a commitment**: an idea nobody agreed to ("We could maybe try a referral bonus"),
  or something explicitly parked ("park it").
- **Owner**: the person who took it ("I will…", "I'll own…", or accepted an assignment).
  A person who only checks or reviews is not the owner. When ownership is handed over
  mid-conversation, the final taker is the owner.
- **Review**: a day or a named meeting when progress is reviewed ("on Monday",
  "at the next monthly"). A delivery deadline ("by Friday", "the 20th") is not a review.
  Vague timing ("soon", "at some point") is not a review → null.
- **Also (confirmed 2026-12-02):**
  - Two or more people take it ("Georgi and Anna will…") or "we" / "the team" → owner null,
    because the method asks for *one* owner who can decide.
  - A commitment taken back later in the meeting ("forget it, we drop that") → not a commitment.
  - "Next week" / "end of month" with no day or meeting → not a review (null).

## Must have (acceptance criteria)

1. **Run a check.** The user pastes a transcript or loads sample A/B, then runs the check.
2. **Extract.** The model returns structured data (schema-enforced, not free text):
   ```json
   {
     "commitments": [
       {
         "result":  "Get late deliveries under 6% by the end of October",
         "owner":   "Petar Iliev",          // exact attendee name, or null
         "review":  "on 29 October",        // the words said, or null
         "quote":   "I will get late deliveries under 6% by the end of October."
       }
     ]
   }
   ```
   A part nobody said is `null`. It is never guessed.
3. **Verify.** Code (not the model) checks each `quote` against the transcript. A quote that is
   not there word for word → the commitment is marked `"unverified"`. Normalisation is limited
   to: curly → straight quotes/apostrophes, en/em dash → hyphen, collapsing whitespace,
   case-sensitive. No fuzzy matching.
   - The quote is matched **inside one turn's words** (not the raw file), so a quote that
     glues two turns together, or copies a timestamp/header, is unverified. The matched
     turn's time and speaker are kept (`said_at`, `said_by`), shown on the card and used by
     the "highlight quote" nice-to-have.
   - A non-null `review`: its words must appear in the transcript, else unverified.
   - A non-null `owner`: not an attendee and never named in the transcript → unverified.
     Named in the transcript but **not on the attendee list** → stays verified, gets the flag
     "Owner is not on the attendee list" (this is the PRD's third nice-to-have, for free).
   - Every reason is in words (`problems` for unverified, `flags` for warnings).
4. **Show.** One card per commitment: result, owner, review date. Each missing part is named
   in words ("Missing: owner", "Missing: review date"), never colour alone. Unverified is a
   text label too, with its reason. At the top: "N of M commitments complete".
   **Complete = result + owner + review present AND verified.**
   Fully usable with the keyboard (native controls, visible focus, logical tab order,
   results announced to screen readers).
5. **Measure.** One command runs every sample transcript against `expected_*.json` and
   prints a score comparable between runs (see Eval).

## Eval

Per transcript, for each expected commitment, find the extracted commitment whose
`result` or `quote` contains `key` (case-insensitive). Then score:

| Check | Points |
|---|---|
| found (a commitment matches `key`) | 1 |
| `owner` matches exactly (`null` must be `null`) | 1 |
| review presence matches (expected null ↔ got null) | 1 |
| each `not_commitments` entry does NOT appear as a commitment | 1 |

A = 4×3 + 1 = 13 points, B = 5×3 + 1 = 16 points, total 29.
Also printed, not scored: extra commitments not in expected, the unverified count, and
**seconds per transcript** (the PRD's "within a minute").
Output: one line per check that failed, per-transcript score, total `X/29 (NN%)`.
Each run is saved as JSON with a timestamp, the backend, the model and a hash of the prompt,
so before/after runs can be diffed. `--repeat N` runs each transcript N times and prints
min / mean, because the model is not fully deterministic (the CLI backend has no temperature).

## Tech Stack

- Python 3.14, venv in `.venv`
- FastAPI + uvicorn (one JSON endpoint, serves the static page)
- Pydantic v2 for the commitment model (shared by extract, verify, eval, server)
- Model from env `CLAUDE_MODEL`, default `claude-sonnet-5-5` (fast enough for "within a
  minute"). Two interchangeable backends behind one function
  `extract(parsed) -> list[Commitment]`, chosen by env `EXTRACTOR`:
  - `api`: Anthropic Python SDK, key from `ANTHROPIC_API_KEY` (`.env`, git-ignored). Structured
    outputs (`output_config.format` with the JSON schema), effort `medium`, server-side refusal
    fallback. (Forced tool call and temperature 0 were dropped: Sonnet 5.5 rejects both.)
    Written but not yet run: no key.
  - `cli` (default while there is no key): `claude -p --output-format json --json-schema <schema>
    --system-prompt <rules> --tools "" --model sonnet`, run as a subprocess; the answer is in
    `structured_output`. Uses the Claude Code login, no key. No temperature control.
    Verified working on 2026-12-02 (Claude Code 2.1.334).
  - Same prompt text and same JSON schema for both (one source, `app/extract.py`).
  The attendee list is passed in the prompt.
- Frontend: one `index.html` + vanilla JS + CSS. No build step, no framework.
- pytest for unit tests.

## Commands

```
Setup: python -m venv .venv && .venv\Scripts\activate && pip install -r requirements.txt
Dev:   uvicorn app.server:app --reload          → http://127.0.0.1:8000
Test:  pytest -q
Check: python -m app.cli samples/transcript_A.txt   → prints verified JSON
Eval:  python -m eval.run                       → prints score, saves eval/runs/<timestamp>.json
Diff:  python -m eval.run --compare             → last two runs side by side
Var:   python -m eval.run --repeat 3            → min / mean over 3 runs
Backend: set EXTRACTOR=api|cli in .env (cli needs no key)
```

## Project Structure

```
SPEC.md, NOTES.md          → spec and coach notes
requirements.txt, .env     → deps; API key (.env never committed)
samples/                   → transcript_A/B.txt, expected_A/B.json (copied from the inputs)
app/models.py              → Pydantic: Commitment, CheckResult (the shared contract)
app/parse.py               → header (meeting, date, attendees) + turns
app/extract.py             → prompt + schema + extract() with api / cli backends
app/verify.py              → normalize(), verify() — pure functions
app/cli.py                 → run one transcript from the terminal
app/server.py              → POST /api/check, GET / (static)
app/static/                → index.html, app.js, style.css
eval/score.py, eval/run.py → scoring (pure) + runner; eval/runs/ holds saved runs
tests/                     → test_parse.py, test_verify.py, test_score.py
```

## Code Style

Small pure functions, type hints, Pydantic at the boundaries, no classes where a function does.

```python
def verify_quote(quote: str, transcript: str) -> bool:
    """True if the quote appears word for word, after quote/dash/whitespace normalisation."""
    return normalize(quote) in normalize(transcript)
```

## Testing Strategy

- Unit tests (no network): transcript parsing; quote verification incl. curly apostrophes
  from transcript B, a paraphrased quote → unverified, a quote spanning two turns →
  unverified, a quote found → `said_at`/`said_by` set, a named non-attendee owner → flag;
  eval scoring against hand-made model outputs (perfect, missing owner, invented review);
  the server with `extract` replaced by a stub (no model call).
- Eval: real model calls on A and B; this is the regression signal for prompt changes.
- Manual: keyboard-only run of the screen.

## Boundaries

- **Always:** keep the model's output schema-validated; verify quotes in code; run tests
  and the eval before and after any prompt change; say plainly what is wrong.
- **Ask first:** adding a dependency beyond the web framework, the Anthropic SDK and the
  test runner; changing the eval scoring rules.
- **Never:** put the API key in code or the frontend; fill a missing owner/review with a
  guess; call the model from unit tests; tune the prompt by pasting expected answers into it.

## Success Criteria

- Eval runs with one command and prints a total out of 29.
- Every displayed commitment shows verified/unverified, decided by code.
- No owner that isn't an attendee, no review words that aren't in the transcript.
- The screen works without a mouse.

## Out of Scope (Deferred)

- Click a commitment to highlight its quote (nice to have, after Must 1–5).
- Copy the list as a follow-up email (nice to have).
- ~~Flag an owner not on the attendee list~~ → moved into Verify (cheap, uses data we have).
- Login, database, deployment, audio, non-English (excluded by PRD).

## Decisions

1. Stack: Python (FastAPI + vanilla JS). Decided 2026-12-02.
2. "Complete" = all three parts present AND verified. An unverified commitment is never
   counted as complete. Decided 2026-12-02.
3. No API key for the rehearsal: the `cli` backend calls the real model through Claude Code.
   The `api` backend stays in the code for the real test. Decided 2026-12-02.
4. The three extra definitions (two owners / "we", taken back, "next week") confirmed. 2026-12-02.

## Change log

- **2026-12-02 — vague timing is never a review, enforced in code.** What changed: `verify`
  drops a review that is only vague timing ("soon", "later", "next week", …), names it as
  missing and adds a note. What must not change: every other review, the quote check, the
  eval scoring. Why: the prompt already said so, the model still returned "soon" in 2 of 3
  runs. Eval mean 28.3 → 29.0 / 29 (see NOTES.md).
