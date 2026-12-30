"""Exact checks on synthetic event laws; this does not measure model quality."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import random
import time

from editor import coefficients, edit_one_event_row, moments, ndu_interval


def row(rng, n):
    weights = [rng.randrange(1, 8) for _ in range(n)]
    mass = F(rng.randrange(1, 4), 4)
    result = [(j, mass * F(w, sum(weights)), F(rng.randrange(1, 5), 4),
               F(rng.randrange(-4, 5), 4)) for j, w in enumerate(weights)]
    result.append((None, 1 - mass, F(0), F(rng.randrange(-4, 5), 2)))
    return result


def main():
    started = time.monotonic()
    rng = random.Random(20261230)
    checked, minimum_denominator = 0, None
    for n in (1, 2, 3, 4):
        for case in range(32):
            edges = [row(rng, n) for _ in range(n)]
            before, fast, candidate, denominators = edit_one_event_row(edges, case % n, row(rng, n))
            assert fast == moments(candidate)
            assert before == moments(coefficients(edges))
            assert all(d > 0 for d in denominators)
            smallest = min(denominators)
            minimum_denominator = smallest if minimum_denominator is None else min(minimum_denominator, smallest)
            value = ndu_interval(fast, [F(1, n)] * n)
            assert value["variance"] >= 0 and value["interval"][0] <= value["interval"][1]
            checked += 1
    base = [[(None, F(1), F(0), F(0))]]
    change = [(None, F(51, 100), F(0), F(1)), (None, F(49, 100), F(0), F(-1))]
    before, after, _, _ = edit_one_event_row(base, 0, change)
    old, new = ndu_interval(before, [F(1)]), ndu_interval(after, [F(1)])
    assert new["mean"] == F(1, 50) and new["variance"] == F(2499, 2500)
    assert new["mean"] > old["mean"] and new["interval"][1] < old["interval"][0]
    report = {"schema": "hepta.finite-event-moment-editor.reference-check.v1", "status": "PASSED",
        "exact_synthetic_row_edits": checked, "state_counts": [1, 2, 3, 4],
        "full_solve_matches_rank_one": checked, "mean_improves_but_NDU_degrades": True,
        "counterexample_mean": str(new["mean"]), "counterexample_variance": str(new["variance"]),
        "counterexample_NDU_interval": [str(x) for x in new["interval"]],
        "counterexample_NDU_display": float(sum(new["interval"]) / 2),
        "smallest_rank_one_denominator": str(minimum_denominator),
        "neural_checkpoint_calls": 0, "gradient_calls": 0, "HIA_execution": False,
        "production_eligible": False, "wall_seconds": time.monotonic() - started,
        "sources": {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
                    for name in ("editor.py", "verify_reference.py")}}
    target = Path(__file__).parent / "RESULT.reference.json"
    with target.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True); stream.write("\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
