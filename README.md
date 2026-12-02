# Commitment Checker

Paste a meeting transcript and get every commitment with its result, owner and review date,
plus what each one is missing. Every quote is checked word for word against the transcript.

## Requirements

- Python 3.14 (built and tested with it)
- One way to reach Claude:
  - [Claude Code](https://claude.com/claude-code) installed and logged in (no API key needed), or
  - an Anthropic API key

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # macOS/Linux: cp .env.example .env
```

In `.env`, keep `EXTRACTOR=cli` to use Claude Code, or set `EXTRACTOR=api` and `ANTHROPIC_API_KEY`.

## Run

```bash
uvicorn app.server:app
```

Open http://127.0.0.1:8000, click **Sample B**, then **Run check** (or Ctrl+Enter).

## Test

```bash
pytest -q                                    # unit tests, no model calls
python -m eval.run                           # score samples A and B against the expected answers (/29)
python -m eval.run --repeat 3                # 3 runs each: min / mean / max
python -m eval.run --compare                 # what changed between the last two runs
python -m app.cli samples/transcript_B.txt   # check one file in the terminal
```

See `SPEC.md` for the rules and `NOTES.md` for results and known limits.
