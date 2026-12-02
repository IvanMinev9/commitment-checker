# NOTES

## Where it stands (2 December 2026)

- Must 1–5 done; nice-to-haves done: highlight the quote in the transcript, copy the list
  as a follow-up email, flag an owner who is not on the attendee list.
- `pytest -q`: 55 tests, no model calls. `python -m eval.run --repeat 3`: **29/29 in 3 of 3 runs**.
- Runs on Claude Sonnet 5.5 through Claude Code (`EXTRACTOR=cli`, no API key); the API backend
  (`EXTRACTOR=api`) is written but **not run yet** (no key).
- One check takes about 9 s (A) to 15 s (B).

## Eval before / after

| Run | A /13 | B /16 | Total /29 (mean of 3) | What changed |
|---|---|---|---|---|
| First prompt (CLI by hand) | 0 complete | 0 complete | n/a | the model wrote "2026-10-29" instead of "on 29 October" and joined quotes with "[...]"; verify marked all 9 unverified |
| Baseline (`20261202-162120`, `-162256`) | 13, 13, 13 | 16, 15, 15 | **28.3** | after the prompt fix; one miss left: "soon" taken as a review |
| After (`20261202-162430`) | 13, 13, 13 | 16, 16, 16 | **29.0** | code rule: vague timing ("soon", "next week", …) never counts as a review |

`python -m eval.run --compare` printed `BETTER B/SMB churn/review: 1/3 -> 3/3`.

## Code from the agent I changed or threw away, and why

1. **Thrown away: "forced tool call, temperature 0"** from the first spec. Sonnet 5.5 rejects
   both (400), so the API backend uses structured outputs (`output_config.format`) instead.
2. **Changed: the prompt.** The first version let the model "help": it worked out calendar
   dates, added commentary, glued quotes from two turns. Verify caught every case, but the
   coach would have got 0 complete. Fix: field descriptions in the schema, "copy only the words
   said", no meeting date in the message.
3. **Added in code, not in the prompt: "soon" is never a review.** The prompt already said so
   and the model still did it in 2 of 3 runs. A rule from the method belongs in code, where
   it holds every time.

## Practice run on an unseen transcript (`samples/practice/transcript_C.txt`)

Right: two people on one task → no owner; "next week" → not a review; the idea that got
"maybe later" and the survey that was dropped are not on the list.
Wrong or debatable:
- "Maria from finance will prepare the discount rules": owner came back empty with no note.
  The prompt says "use the attendee list names", so a person outside the room is silently
  dropped and the "not on the attendee list" flag never shows.
- "We will all review the quarter plan at the offsite" came back as a commitment with no
  owner. It is arguably a meeting date, not a task.

## Known limits

- Review words are checked to exist in the transcript, not that they belong to this commitment.
- Relative days ("Monday", "the 27th") are not turned into dates.
- Two sample meetings are a small test; the eval says nothing about long or messy real ones.

## Roadmap

1. **Owners outside the room are named and flagged.** Result: "Maria from finance" shows as
   owner "Maria (not on the attendee list)" in transcript C, and A/B stay 29/29.
   Owner: me. Review: 9 December 2026.
2. **Tested on real meetings.** Result: 5 real transcripts with the coach's own expected
   answers added to `samples/`, eval run, every miss listed. Owner: me (transcripts from the
   coach). Review: 16 December 2026.
3. **Review dates as calendar dates.** Result: "on Monday" shows as "Mon 12 Oct 2026",
   worked out in code from the meeting date, with an eval check for it.
   Owner: me. Review: 6 January 2027.

## Endgame

The coach's follow-up tool for every session: transcript in, follow-up email out before the
team leaves the room, and the same list checked again on each review date. Every Fast Track
coach uses it after every working session. The number it moves: the share of commitments
that leave the room with a result, one owner and a review date.

## Note to the coach (≤120 words)

Paste a meeting transcript and in about 15 seconds you get every commitment, with its owner
and review date, and what is missing, in plain words. Each one is checked against the exact
words said; anything that does not match is marked "unverified". On our two test meetings
it got every check right, three runs out of three. It does not yet turn "Monday" into a
date, and when the owner is someone outside the room it leaves the owner empty instead of
naming them. Use it as a first draft you skim before sending, not a final list: two meetings
is a small test. What I need from you: five real transcripts and your own list of their
commitments.
