"""Run every sample transcript through the real pipeline and score it.

    python -m eval.run               score all samples, save eval/runs/<timestamp>.json
    python -m eval.run --repeat 3    run each transcript 3 times, print min / mean
    python -m eval.run --compare     compare the last two saved runs
"""

import argparse
import json
import statistics
import sys
from datetime import datetime
from pathlib import Path

from app.check import run_check
from app.extract import PROMPT_HASH, ExtractionError, backend_name, model_name
from eval.score import score

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
RUNS = ROOT / "eval" / "runs"


def load_cases() -> list[tuple[str, str, dict]]:
    cases = []
    for path in sorted(SAMPLES.glob("expected_*.json")):
        expected = json.loads(path.read_text(encoding="utf-8"))
        name = expected["transcript"]
        text = (SAMPLES / f"transcript_{name}.txt").read_text(encoding="utf-8")
        cases.append((name, text, expected))
    return cases


def run(repeat: int) -> dict:
    results = []
    for name, text, expected in load_cases():
        for attempt in range(1, repeat + 1):
            try:
                checked = run_check(text)
            except ExtractionError as e:
                print(f"{name} (run {attempt}): check failed: {e}", file=sys.stderr)
                scored = score(name, [], expected) | {"error": str(e), "seconds": None}
            else:
                scored = score(name, checked.commitments, expected) | {"seconds": checked.seconds}
            scored["attempt"] = attempt
            results.append(scored)
    return {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "backend": backend_name(),
        "model": model_name(),
        "prompt_hash": PROMPT_HASH,
        "repeat": repeat,
        "results": results,
    }


def summarise(run_data: dict) -> list[str]:
    lines = [f"backend={run_data['backend']} model={run_data['model']} prompt={run_data['prompt_hash']}"]
    by_name: dict[str, list[dict]] = {}
    for r in run_data["results"]:
        by_name.setdefault(r["name"], []).append(r)

    totals_per_attempt: dict[int, int] = {}
    max_total = 0
    for name, attempts in by_name.items():
        for r in attempts:
            label = f"{name}" + (f" run {r['attempt']}" if run_data["repeat"] > 1 else "")
            secs = f"{r['seconds']:.1f} s" if r.get("seconds") is not None else "error"
            lines.append(f"{label}: {r['points']}/{r['max']}   unverified={r['unverified']}   {secs}")
            for c in r["checks"]:
                if not c["passed"]:
                    lines.append(f"  FAIL {c['id']}: {c['detail']}")
            for extra in r["extras"]:
                lines.append(f"  extra (not scored): {extra}")
            totals_per_attempt[r["attempt"]] = totals_per_attempt.get(r["attempt"], 0) + r["points"]
        max_total += attempts[0]["max"]

    totals = list(totals_per_attempt.values())
    if len(totals) == 1:
        lines.append(f"TOTAL: {totals[0]}/{max_total} ({100 * totals[0] / max_total:.0f}%)")
    else:
        lines.append(
            f"TOTAL over {len(totals)} runs: min {min(totals)}/{max_total}, "
            f"mean {statistics.mean(totals):.1f}/{max_total} "
            f"({100 * statistics.mean(totals) / max_total:.0f}%), max {max(totals)}/{max_total}"
        )
    return lines


def pass_rates(run_data: dict) -> dict[str, tuple[int, int]]:
    rates: dict[str, tuple[int, int]] = {}
    for r in run_data["results"]:
        for c in r["checks"]:
            passed, seen = rates.get(c["id"], (0, 0))
            rates[c["id"]] = (passed + c["passed"], seen + 1)
    return rates


def compare() -> int:
    files = sorted(RUNS.glob("*.json"))
    if len(files) < 2:
        print("Need at least two saved runs in eval/runs/.")
        return 1
    before, after = (json.loads(f.read_text(encoding="utf-8")) for f in files[-2:])
    print(f"BEFORE {files[-2].name}  prompt={before['prompt_hash']}")
    print(f"AFTER  {files[-1].name}  prompt={after['prompt_hash']}")
    old, new = pass_rates(before), pass_rates(after)
    changed = False
    for check_id in sorted(old.keys() | new.keys()):
        o, n = old.get(check_id, (0, 0)), new.get(check_id, (0, 0))
        o_rate = o[0] / o[1] if o[1] else 0
        n_rate = n[0] / n[1] if n[1] else 0
        if o_rate != n_rate:
            changed = True
            word = "BETTER" if n_rate > o_rate else "WORSE "
            print(f"  {word} {check_id}: {o[0]}/{o[1]} -> {n[0]}/{n[1]}")
    if not changed:
        print("  no check changed")

    def total(d: dict) -> float:
        per_attempt: dict[int, int] = {}
        for r in d["results"]:
            per_attempt[r["attempt"]] = per_attempt.get(r["attempt"], 0) + r["points"]
        return statistics.mean(per_attempt.values())

    print(f"TOTAL (mean): {total(before):.1f} -> {total(after):.1f}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Score the extractor against the expected answers.")
    parser.add_argument("--repeat", type=int, default=1, help="runs per transcript (model is not deterministic)")
    parser.add_argument("--compare", action="store_true", help="compare the last two saved runs")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    if args.compare:
        return compare()

    run_data = run(max(1, args.repeat))
    for line in summarise(run_data):
        print(line)
    RUNS.mkdir(parents=True, exist_ok=True)
    path = RUNS / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    path.write_text(json.dumps(run_data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"saved {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
