"""Exact-integer and rational controls for Cell circuit edit bounds.

These are finite mathematics controls, not trained-model quality measurements.
"""
import hashlib
import json
import math
import platform
import random
import time
from fractions import Fraction
from pathlib import Path

Q = 1 << 24
LIMIT = 8 * Q


def trunc_q(n):
    return (-1 if n < 0 else 1) * (abs(n) // Q)


def ceil_div(n, d):
    return (n + d - 1) // d


def score(weights, bias, features):
    result = trunc_q(bias * Q + sum(w * x for w, x in zip(weights, features)))
    assert abs(result) <= LIMIT
    return result


def delta_bounds(dw, db, features):
    triangle = ceil_div(abs(db) * Q + sum(abs(w * x) for w, x in zip(dw, features)), Q)
    square = (db * db + sum(w * w for w in dw)) * (Q * Q + sum(x * x for x in features))
    root = math.isqrt(square)
    root += root * root < square
    cauchy = ceil_div(root, Q)
    return triangle, cauchy


def routing_controls(trials=4096):
    rng = random.Random(2026123002)
    nonvacuous = 0
    comparisons = 0
    for trial in range(trials):
        width = (1, 2, 8, 32, 64)[trial % 5]
        features = [rng.randrange(-LIMIT, LIMIT + 1) for _ in range(width)]
        old, new, bounds = [], [], []
        for _ in range(3):
            w = [rng.randrange(-Q // (8 * width), Q // (8 * width) + 1) for _ in range(width)]
            b = rng.randrange(-Q, Q + 1)
            dw = [rng.randrange(-Q // (32 * width), Q // (32 * width) + 1) for _ in range(width)]
            db = rng.randrange(-Q // 64, Q // 64 + 1)
            before = score(w, b, features)
            after = score([a + d for a, d in zip(w, dw)], b + db, features)
            triangle, cauchy = delta_bounds(dw, db, features)
            assert abs(after - before) <= triangle
            assert abs(after - before) <= cauchy
            old.append(before)
            new.append(after)
            bounds.append(min(triangle, cauchy))
            comparisons += 1
        selected = max(range(3), key=lambda i: (old[i], -i))
        minimum_margin = Q // 1000
        condition = all(
            i == selected or old[selected] - old[i] >= minimum_margin + bounds[selected] + bounds[i]
            for i in range(3)
        )
        if condition:
            nonvacuous += 1
            assert max(range(3), key=lambda i: (new[i], -i)) == selected
            assert all(i == selected or new[selected] - new[i] >= minimum_margin for i in range(3))
    assert nonvacuous > 0
    return {"trials": trials, "row_bounds_checked": comparisons, "stable_route_premises_satisfied": nonvacuous}


def rational_feedback_controls():
    records = []
    for a in [Fraction(1, 4), Fraction(1, 2), Fraction(3, 4), Fraction(9, 10), Fraction(99, 100)]:
        for b in [Fraction(1, 4), Fraction(1, 2), Fraction(3, 4), Fraction(9, 10), Fraction(99, 100)]:
            eps = Fraction(1, 100)
            h1 = eps / (1 - a * b)
            h2 = b * h1
            assert h1 == a * h2 + eps and h2 == b * h1
            q = max(a, b)
            assert max(abs(h1), abs(h2)) <= eps / (1 - q)
            records.append({"a": str(a), "b": str(b), "h1": str(h1), "h2": str(h2), "bound": str(eps / (1 - q))})
    return records


def main():
    started = time.perf_counter()
    finite = routing_controls()
    feedback = rational_feedback_controls()
    # Keeping a non-strict zero margin is insufficient with first-index tie breaking.
    old = [1, 2]
    new = [2, 2]
    assert max(range(2), key=lambda i: (old[i], -i)) == 1
    assert max(range(2), key=lambda i: (new[i], -i)) == 0
    assert old[1] - old[0] == 1  # equals U_0 + U_1, yet the selected branch changes.
    # Per-product truncation changes the one-final-division CellHead semantics.
    whole = trunc_q(2 * (Q - 1))
    rounded_each = 2 * trunc_q(Q - 1)
    assert whole == 1 and rounded_each == 0
    # Two coherent decompositions agree; a mixed generation can reverse the result.
    before = (-1) * (-1)
    after = 1 * 1
    mixed = 1 * (-1)
    assert before == after == 1 and mixed == -1
    # Unit loop gain and a positive offset cannot have the proposed fixed point.
    assert Fraction(1, 100) != 0
    result = {
        "schema": "hepta.cell-circuit-edit-math-controls.v1",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "python": platform.python_version(),
        "seed": 2026123002,
        "integer_controls": finite,
        "rational_feedback_cases": feedback,
        "counterexamples": {
            "greedy_nonstrict_margin": {"old": old, "new": new, "old_winner": 1, "new_winner": 0},
            "round_once": {"one_final_division": whole, "sum_of_per_product_divisions": rounded_each},
            "mixed_generation": {"before": before, "after": after, "mixed": mixed, "squared_error": 4},
            "unit_feedback_gain": "h1=h2+1/100 and h2=h1 imply 0=1/100",
        },
        "elapsed_seconds": time.perf_counter() - started,
        "model_training": False,
        "global_model_quality_claim": False,
        "universal_proof_from_finite_controls": False,
    }
    target = Path(__file__).with_name("CIRCUIT_MATH_RESULTS.json")
    target.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "rational_feedback_cases"}, sort_keys=True))


if __name__ == "__main__":
    main()
