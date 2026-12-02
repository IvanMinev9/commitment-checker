"""Score one checked result against one expected_*.json. Pure: no model, no files.

Per expected commitment (matched by `key` in result or quote, case-insensitive):
  found 1 point, owner exact 1 point (null must be null), review presence 1 point.
Per not_commitment: 1 point if no commitment mentions it.
"""

from dataclasses import asdict, dataclass

from app.models import CheckedCommitment


@dataclass
class Check:
    id: str        # stable name, used to compare runs: "B/build green/owner"
    passed: bool
    detail: str    # why it failed, in words ("" when it passed)


def _mentions(c: CheckedCommitment, words: str) -> bool:
    needle = words.lower()
    return needle in c.result.lower() or needle in c.quote.lower()


def score(name: str, commitments: list[CheckedCommitment], expected: dict) -> dict:
    checks: list[Check] = []
    matched: set[int] = set()

    for exp in expected["commitments"]:
        key = exp["key"]
        index = next((i for i, c in enumerate(commitments) if _mentions(c, key)), None)
        base = f"{name}/{key}"
        if index is None:
            checks.append(Check(f"{base}/found", False, f"'{key}' not found"))
            checks.append(Check(f"{base}/owner", False, "not found"))
            checks.append(Check(f"{base}/review", False, "not found"))
            continue
        matched.add(index)
        got = commitments[index]
        checks.append(Check(f"{base}/found", True, ""))

        owner_ok = got.owner == exp["owner"]
        checks.append(Check(
            f"{base}/owner", owner_ok,
            "" if owner_ok else f"owner expected {exp['owner']!r}, got {got.owner!r}",
        ))

        review_ok = (got.review is None) == (exp["review"] is None)
        checks.append(Check(
            f"{base}/review", review_ok,
            "" if review_ok else f"review expected {exp['review']!r}, got {got.review!r}",
        ))

    for term in expected.get("not_commitments", []):
        hit = next((c for c in commitments if _mentions(c, term)), None)
        checks.append(Check(
            f"{name}/not:{term}", hit is None,
            "" if hit is None else f"'{term}' came back as a commitment: {hit.result!r}",
        ))

    extras = [c.result for i, c in enumerate(commitments) if i not in matched]
    return {
        "name": name,
        "points": sum(c.passed for c in checks),
        "max": len(checks),
        "checks": [asdict(c) for c in checks],
        "extras": extras,
        "unverified": sum(not c.verified for c in commitments),
    }
