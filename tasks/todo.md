# Tasks: Commitment Checker — V1

Status 2026-12-02: all tasks done except the API-key items (no key). Results in NOTES.md.

Spec: SPEC.md · Plan: tasks/plan.md

---

## Phase 0: Setup (off the clock)

### Task 0: Environment and samples

**Description:** Prepare everything the PRD lets you prepare before the clock starts, so
minute 5 starts with code, not installs.

**Acceptance criteria:**
- [x] `.venv` exists; `requirements.txt` lists fastapi, uvicorn, anthropic, pydantic, python-dotenv, pytest (+ httpx for FastAPI's TestClient); all install on Python 3.14
- [ ] `.env` holds `ANTHROPIC_API_KEY` (and optional `CLAUDE_MODEL`); `.gitignore` covers `.env`, `.venv`, `eval/runs/` ← .gitignore and .env.example done, key pending
- [x] `samples/` holds transcript_A/B.txt and expected_A/B.json; `git init` done

**Verification:**
- [x] `python -c "import anthropic, fastapi, pydantic, pytest"` works (anthropic 2.16.0, fastapi 0.165.0, pydantic 2.14.4)
- [ ] One-line SDK call with the key returns a reply

**Dependencies:** None
**Files:** `requirements.txt`, `.gitignore`, `.env`, `samples/*`
**Scope:** XS

---

## Phase 1: Pipeline + eval (minutes 5–22)

### Task 1: Contract, parse and verify (pure, tested)

**Description:** Write the shared data contract and the two pure functions everything else
relies on. Tests first (red → green), no network.

**Acceptance criteria:**
- [x] `app/models.py`: `Commitment(result, owner|None, review|None, quote)` and `CheckedCommitment` adding `verified: bool`, `problems: list[str]`, `missing: list[str]`, `complete: bool`; `CheckResult(meeting, date, attendees, commitments, complete_count)`
- [x] `parse.py` reads MEETING, DATE, ATTENDEES (names without roles) and the turns of both samples
- [x] `verify.py`: a quote copied with straight `'` matches B's `’`; a paraphrase is unverified; a review not in the transcript or an owner who is not an attendee and never named adds a problem; `complete` requires all three parts AND verified

**Verification:**
- [x] `pytest -q tests/test_parse.py tests/test_verify.py` green (23 passed)

**Dependencies:** Task 0
**Files:** `app/models.py`, `app/parse.py`, `app/verify.py`, `tests/test_parse.py`, `tests/test_verify.py`
**Scope:** S–M

### Task 1b: Verify against turns + owner flag

**Description:** Spec change of 2026-12-02. Match the quote inside one turn, keep where it was
said, and flag a named owner who is not an attendee. Tests first.

**Acceptance criteria:**
- [x] `CheckedCommitment` gains `said_at: str | None`, `said_by: str | None`, `flags: list[str]`
- [x] A quote is verified only if it sits inside one turn's text; a quote glued from two turns is unverified
- [x] A verified quote sets `said_at` / `said_by` from that turn
- [x] An owner named in the transcript but not an attendee → verified, flag "Owner is not on the attendee list"

**Verification:**
- [x] `pytest -q` green (old tests still pass, new ones added)

**Dependencies:** Task 1
**Files:** `app/models.py`, `app/verify.py`, `tests/test_verify.py`
**Scope:** S

### Task 2: Extract one transcript end to end from the CLI

**Description:** The first full vertical slice: transcript file → parse → Claude → verify →
printed JSON. One `extract(parsed)` with two backends chosen by `EXTRACTOR`: `api` (SDK,
forced tool call, temperature 0) and `cli` (`claude -p --output-format json --json-schema …
--system-prompt … --tools ""`, read `structured_output`). Same prompt and schema for both.
Load the `claude-api` skill before writing the call.

**Acceptance criteria:**
- [x] `EXTRACTOR=cli` works with no key; `EXTRACTOR=api` without a key fails with a clear message
- [x] A `cli` error (non-zero exit, `is_error`, missing `structured_output`) becomes a clear error, not a crash
- [x] The prompt states the method's rules from SPEC "Definitions" (agreed vs idea, owner vs checker, handover, deadline vs review, "soon" = null, quote copied exactly) and passes the attendee list; it does NOT contain expected answers
- [x] The tool schema allows `null` for owner and review; the output is parsed into `Commitment` via Pydantic (invalid output = clear error, not a crash)
- [x] `python -m app.cli samples/transcript_A.txt` prints 4 commitments, all verified, none about CRM

**Verification:**
- [x] Manual: run on A and B, read B's output against SPEC traps (pricing page owner null, build green owner Rumen, SMB churn review null)
- [x] `pytest -q` still green (no test calls the model)

**Dependencies:** Task 1
**Files:** `app/extract.py`, `app/cli.py`
**Scope:** S

### Task 3: Eval command with baseline score  *(subagent A, parallel with Task 4)*

**Description:** One command runs every sample through the pipeline, scores it against
`expected_*.json` per SPEC "Eval", prints failures and a total, and saves the run.

**Acceptance criteria:**
- [x] `eval/score.py` is pure: (checked commitments, expected json) → per-check results; matching by `key` in result or quote, case-insensitive; owner exact; review presence only; not_commitments must not match; extras and unverified counted but not scored
- [x] `python -m eval.run` prints one line per failed check, `A: x/13`, `B: y/16`, `TOTAL: z/29 (nn%)`, seconds per transcript, and saves `eval/runs/<timestamp>.json` (with backend, model name and prompt hash)
- [x] `--repeat N` prints min / mean per transcript (first to cut)
- [x] `python -m eval.run --compare` prints the last two runs side by side, flagging checks that went from pass to fail

**Verification:**
- [x] `pytest -q tests/test_score.py` green: a perfect fake output scores 29/29; a fake with Petar as owner of "build green" loses exactly 1 point; a fake that returns "referral bonus" loses the not_commitment point
- [x] Real run prints a baseline; record it in NOTES.md

**Dependencies:** Task 2 (contract only for the scorer; the runner needs extract)
**Files:** `eval/score.py`, `eval/run.py`, `tests/test_score.py`
**Scope:** S–M

## Checkpoint 1 (~minute 22)
- [x] `pytest -q` green
- [x] `python -m eval.run` prints a baseline X/29 and the run is saved
- [x] Read the agent's prompt and scorer yourself; note one thing you changed or threw away and why (needed for the debrief)

---

## Phase 2: Screen (minutes 22–35)

### Task 4: Check from the browser: paste/load → cards + summary  *(subagent B)*

**Description:** One page served by FastAPI. Paste a transcript or load sample A/B, run the
check, see the summary and one card per commitment.

**Acceptance criteria:**
- [x] `POST /api/check {transcript}` returns `CheckResult`; the API key stays on the server; an empty transcript gets a 422 with a readable message
- [x] Page: textarea, "Load sample" (A/B), "Run check" button; top summary "N of M commitments complete"
- [x] Each card shows result, owner, review; each missing part as text ("Missing: owner", "Missing: review date"); unverified as text with its problems; flags as text; the quote shown under the card with "said at 14:06 by Rumen Kolev"
- [x] `tests/test_server.py`: with `extract` replaced by a stub, `POST /api/check` on B returns cards and `complete_count`; empty transcript → 422

**Verification:**
- [x] Manual: run A → "4 of 4 complete"; run B → pricing page card says "Missing: owner" and "Missing: review date" in text
- [x] `pytest -q` still green

**Dependencies:** Task 2
**Files:** `app/server.py`, `app/static/index.html`, `app/static/app.js`, `app/static/style.css`
**Scope:** M

### Task 5: Keyboard and accessibility pass

**Description:** Make the screen fully usable without a mouse and readable without colour.

**Acceptance criteria:**
- [x] Tab order: sample picker → textarea → Run check → summary → cards; Ctrl+Enter in the textarea runs the check; visible focus ring everywhere
- [x] While running: the button is disabled and says "Checking…"; the results region is `aria-live="polite"`; after a run focus moves to the summary
- [x] Cards are a list (`<ul>`/`<article>`, a `<dl>` for the parts); status words are present in the text, colour only reinforces them

**Verification:**
- [x] Manual: unplug the mouse; load B, run, read every card using only the keyboard
- [x] Manual: grayscale view (DevTools → Rendering → emulate achromatopsia): missing and unverified still readable

**Dependencies:** Task 4
**Files:** `app/static/index.html`, `app/static/app.js`, `app/static/style.css`
**Scope:** S

## Checkpoint 2 (minute 35, hard stop)
- [x] Part 1 runs on A and B in the browser, keyboard only
- [x] Anything unfinished is named out loud and moved to the cut list

---

## Phase 3: Change request (minutes 35–48)

### Task 6: Change request with eval before/after

**Description:** The coach's change request is unknown until read out. Workflow: run the eval
(before), write a 3-line delta in SPEC.md, add or adjust a test, make the change, run the eval
(after), compare.

**Acceptance criteria:**
- [x] `eval/runs/` holds a "before" run made before any code change and an "after" run
- [x] SPEC.md has a short "Change request" section: what changed, what must NOT change
- [x] If the change alters what counts as correct, the expected files / scorer change in a separate, explained step, so a score change isn't hidden

**Verification:**
- [x] `pytest -q` green
- [x] `python -m eval.run --compare` shows before vs after; any drop is explained in NOTES.md

**Dependencies:** Checkpoint 2
**Files:** depends on the request (likely `app/extract.py`, `app/verify.py`, `app/static/*`, a test)
**Scope:** S–M

---

## Phase 4: Debrief (minutes 48–60)

### Task 7: NOTES.md  (written in idle minutes, finished here)

**Acceptance criteria:**
- [x] Roadmap: 3 next steps, each with a written result, one owner and a review date
- [x] Endgame: 2–3 sentences: what it becomes, who uses it weekly, which number it moves
- [x] Note to the coach: ≤120 words, no jargon, what it does / doesn't, trust level with the eval numbers, what you need from them

**Verification:**
- [x] Read the note aloud; count words; every number in it matches a saved eval run

**Dependencies:** Task 3 (numbers), Task 6 (before/after)
**Files:** `NOTES.md`
**Scope:** XS

### Task 8: Unseen transcript dry run

**Description:** Practise the debrief: write (or have a subagent write) a third transcript in
the same format with new traps, paste it in the screen, and list what it got wrong without fixing it.

**Acceptance criteria:**
- [x] The run finishes within a minute
- [x] A plain list of errors: missed, invented, wrong owner, wrong review, false unverified

**Verification:**
- [x] Manual: compare cards to the transcript by hand

**Dependencies:** Task 5
**Files:** `samples/transcript_C.txt` (practice only, not in the eval)
**Scope:** XS

## Checkpoint: Complete
- [x] Must 1–5 met; eval before/after saved; NOTES.md written
- [ ] Time per phase recorded vs. the budget in tasks/plan.md, to tune the real attempt
