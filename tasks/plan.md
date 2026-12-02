# Implementation Plan: Commitment Checker — V1

Source spec: SPEC.md

## Overview

One screen where a coach pastes a meeting transcript and gets every commitment as a card
(result, owner, review date), with missing parts named in words and every quote verified
in code; plus one command that scores the extractor against the expected answers.
This is a rehearsal of the 60-minute test: the plan follows the real clock.

## Time budget (rehearsal clock)

| Minute | Phase | Done when |
|---|---|---|
| before 0 | Phase 0: Setup (off the clock) | venv, deps, key, samples in place |
| 0–5 | Read PRD, ask questions | — |
| 5–22 | Phase 1: Pipeline + eval | CLI prints verified JSON; eval prints a baseline X/29 |
| 22–35 | Phase 2: Screen | Part 1 runs in the browser, keyboard only |
| 35–48 | Phase 3: Change request | eval before + after, both saved |
| any idle minute | NOTES.md | roadmap, endgame, note to coach |
| 48–60 | Phase 4: Debrief | unseen transcript run, errors listed plainly |

## Dependency graph

```
models.py (contract: Commitment, CheckResult)
   │
   ├── parse.py ─────────┐
   ├── verify.py ────────┤
   │                     ▼
   │               extract.py (Claude, forced tool call)
   │                     │
   │                  cli.py ──────────────┐
   │                     │                 │
   ├── eval/score.py ──► eval/run.py       server.py ──► static/index.html + app.js
   │                  (baseline score)     (POST /api/check)
   ▼
 tests/ (parse, verify, score — no network)
```

Build order: contract → pure functions → model call → **eval first** → screen.
The eval comes before the UI because the judging criteria weigh "proof it works" and
"nothing invented" above the screen, and the change request in Part 2 needs a baseline.

## Architecture Decisions

- **Eval before UI.** The riskiest part is extraction quality (transcript B's traps), not
  the page. A baseline score by minute ~22 means every later change is measured.
- **One contract file (`app/models.py`) written first.** Extract, verify, eval and server all
  speak Pydantic `Commitment`. That makes the eval and the UI independent → two subagents.
- **Forced tool call for structured output, temperature 0.** The schema allows `null` for
  owner and review, so "not said" has a legal value and the model is not pushed to guess.
- **Verification is pure code, deliberately strict.** Only quote/dash/whitespace
  normalisation. Paraphrase → unverified. We prefer a false "unverified" to a false "verified".
- **Complete = three parts + verified** (decided by the user).
- **Vanilla HTML/JS.** No build step to break during the hour; native controls give
  keyboard support for free.
- **Two model backends, one function.** `extract(parsed)` hides whether the call goes through
  the API (key) or `claude -p --json-schema` (Claude Code login). The rehearsal runs on `cli`;
  the real test can use either. Tests inject a stub instead, so nothing in `tests/` needs a model.

## Preparing for the change request (Part 2)

Unknown until minute 35, but the inputs hint at it. Where each likely request would land:

| Likely request | Hint | Where it lands |
|---|---|---|
| Turn "on Monday" / "the 15th" into a real date | `meeting_date` is in both expected files but unused by the eval | new field `review_date` (ISO, or null if unclear) in the schema + prompt; resolve against `parsed.date` in code, not by the model; eval checks it |
| Keep the delivery deadline as its own field | B mixes "by Friday" with "on Monday" | new field `deadline` in schema + prompt; card shows it; not part of "complete" |
| Flag two owners / "we" as owner | the method's "one owner" | prompt rule + a `flags` entry |
| Copy as follow-up email | nice-to-have | frontend only: text built from `CheckResult` |
| Highlight the quote in the transcript | nice-to-have | frontend only: `said_at` already identifies the turn |

Rule for every change: eval **before** (saved), 3-line delta in SPEC.md, a test, the change,
eval **after**, `--compare`. If the change alters what is "correct", change the expected
files/scorer in a separate, named step.

## Honesty about preparation

The PRD allows "your own stack and templates". At the real test, say up front what was
prepared off the clock (venv, skeleton, this spec as a template) and build the rest live.
Do not present pre-built feature code as written during the hour.

## Parallelization

- Sequential: Task 1 → Task 2 (contract and pipeline).
- After Task 2: **Task 3 (eval) and Task 4 (screen) run as two subagents in parallel**,
  both reading `app/models.py` only. The main session reviews both diffs.
- NOTES.md is written by hand while agents are busy.

## Cut list (say it out loud if behind)

Cut in this order: 1) `--repeat`, 2) `--compare` flag (diff the two run files by eye instead),
3) loading/error polish on the screen, 4) the owner/review checks in verify (keep the quote
check). **Never cut:** quote verification, the eval command, missing parts named in words.

## Task List

See `tasks/todo.md` for the full tasks with acceptance criteria.

### Phase 0: Setup (off the clock)
- [x] Task 0: Environment and samples

### Phase 1: Pipeline + eval
- [x] Task 1: Contract, parse and verify (pure, tested)
- [x] Task 1b: Verify against turns + owner flag (spec change of 2026-12-02)
- [x] Task 2: Extract one transcript end to end from the CLI (api + cli backends)
- [x] Task 3: Eval command with baseline score  *(subagent A)*

### Checkpoint 1 (~minute 22)
- [x] `pytest -q` green, `python -m eval.run` prints X/29 and saves a run

### Phase 2: Screen
- [x] Task 4: Check from the browser: paste/load → cards + summary  *(subagent B)*
- [x] Task 5: Keyboard and accessibility pass

### Checkpoint 2 (minute 35, hard stop)
- [x] Part 1 runs on A and B in the browser, keyboard only

### Phase 3: Change request
- [x] Task 6: Change request with eval before/after

### Phase 4: Debrief
- [x] Task 7: NOTES.md
- [x] Task 8: Unseen transcript dry run

### Checkpoint: Complete
- [x] All Must 1–5 met, eval before/after saved, NOTES.md written

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Model names Petar as owner of "build green" (he only checks) | High | Owner/reviewer rule in the prompt; eval catches it |
| Model treats a deadline ("by Friday", "the 20th") as the review | High | Prompt separates deadline from review; B's onboarding case in eval |
| Model invents an owner for "pricing page" or a review for "soon" | High | Schema allows null; prompt says never guess; verify checks review words exist |
| Model returns straight `'` where B has `’` → false unverified | Med | `normalize()` + a unit test with B's apostrophes |
| Run-to-run variance hides a real regression | Med | temperature 0 (api); `--repeat 3` and compare min/mean (cli has no temperature) |
| No API key on the day | High | `cli` backend through Claude Code; get a key before the real test anyway (the PRD asks for one) |
| `claude -p` is slow to start (~2–3 s) or its output format changes | Low | measured: 2.5 s for a tiny call; eval prints seconds per transcript; `api` backend as fallback |
| Review words exist in the transcript but belong to another commitment | Med | known gap: verify only checks the words exist; say it in the debrief; possible fix = review must be within a few turns of the quote |
| Model returns first name only ("Petar") | Med | Attendee list in the prompt, "use the full name as written there"; eval owner is exact match |
| Python 3.14 wheel missing for a dependency | Med | Install in Phase 0, off the clock; fall back to 3.12/3.13 if pip fails |
| Change request lands before Checkpoint 2 | Med | Stop at minute 35 regardless; unfinished screen items go on the cut list |

## Open Questions

- None blocking. Model choice (Sonnet vs Opus) can be compared in Phase 0 with one eval run each.
- To confirm: the three "Proposed" rules in SPEC Definitions (two owners / "we", taken back,
  "next week").
- For the interviewers (after the hour, or at minute 0–5): is a Claude Code login acceptable
  instead of an API key for the feature's calls?
