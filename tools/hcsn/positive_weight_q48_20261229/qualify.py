"""Qualify the frozen Q48 construction without rerunning its source experiments."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import random
import time

import numpy as np
from compiler import BITS, MASS, SIZE, STATE_LIMIT, compile_weights, load_source, round_scaled_integer, weighted_state

HERE = Path(__file__).resolve().parent


def run():
    started = time.perf_counter()
    protocol = json.loads((HERE / "PROTOCOL.json").read_text())
    source = load_source()
    old = source["weights"]["final_positive"]
    rates = np.asarray(source["weights"]["rates"], dtype=np.float64)
    q, meta = compile_weights(old)
    exact = [Fraction.from_float(w) for w in old]
    distance = sum(abs(Fraction(v, MASS) - w) for v, w in zip(q, exact))
    bound = Fraction(meta["exact_l1_bound"])
    checks = []

    def check(name, passed, **details):
        checks.append({"name": name, "passed": bool(passed), **details})

    check("precision_is_minimum_from_bound", Fraction(SIZE, MASS) < Fraction(1, 10**12) <= Fraction(SIZE, MASS // 2))
    check("positive_exact_mass", len(q) == SIZE and min(q) > 0 and sum(q) == MASS)
    check("actual_rational_l1", distance <= bound < Fraction(1, 10**12), actual=float(distance), bound=float(bound))
    q24 = [round(w * (1 << 24)) for w in exact]
    check("q24_negative_control", min(q24) == 0, zero_weights=sum(v == 0 for v in q24))
    new = np.asarray(q, dtype=np.float64) / MASS
    anchors = np.exp(-np.outer([0., .2], rates))
    before = anchors @ np.asarray(source["weights"]["baseline"], dtype=np.float64)[:, None]
    after = anchors @ new[:, None]
    anchor_error = float(np.max(np.abs(after - before)))
    check("actual_two_anchors", anchor_error <= protocol["gates"]["actual_two_anchor_absolute_drift_max"], maximum_absolute_drift=anchor_error)
    dates = np.asarray(source["fixed_grid"]["dates"], dtype=np.float64)
    design = np.exp(-np.outer(dates, rates))
    direct_old = design @ np.asarray(old, dtype=np.float64)[:, None]
    direct_new = design @ new[:, None]
    observed = float(np.max(np.abs(direct_new - direct_old)))
    check("fixed_grid_perturbation", observed <= float(bound) + protocol["gates"]["fixed_grid_extra_allowance"], points=len(dates), maximum_absolute_difference=observed)
    vectors = [[0] * SIZE, [STATE_LIMIT] * SIZE, [-STATE_LIMIT] * SIZE,
               [STATE_LIMIT if i % 2 else -STATE_LIMIT for i in range(SIZE)]]
    vectors += [[STATE_LIMIT if i == k else 0 for i in range(SIZE)] for k in range(SIZE)]
    rng = random.Random(protocol["random_seed"])
    vectors += [[rng.randrange(-STATE_LIMIT, STATE_LIMIT + 1) for _ in range(SIZE)] for _ in range(16)]
    assert len(vectors) == protocol["gates"]["aggregate_cases"]
    maximum_accumulator = 0
    for i, state in enumerate(vectors):
        reference = sum(Fraction(weight, MASS) * x for weight, x in zip(q, state))
        value = weighted_state(q, state)
        maximum_accumulator = max(maximum_accumulator, abs(sum(w * x for w, x in zip(q, state))))
        check(f"aggregate_{i:03d}", value == round(reference) and abs(value) <= STATE_LIMIT)
    rounding = [sign * v for sign in (-1, 1) for v in
                (MASS // 2 - 1, MASS // 2, MASS // 2 + 1, 3 * MASS // 2 - 1, 3 * MASS // 2, 3 * MASS // 2 + 1)]
    for i, value in enumerate(rounding):
        check(f"rounding_{i:02d}", round_scaled_integer(value) == round(Fraction(value, MASS)))
    bad_weights = [old[:-1], [0.] + old[1:], [float("nan")] + old[1:], [-1.] + old[1:]]
    invalid = [lambda w=w: compile_weights(w) for w in bad_weights]
    invalid += [lambda: weighted_state(q, [STATE_LIMIT + 1] + [0] * (SIZE - 1)),
                lambda: weighted_state([q[0] + 1] + q[1:], [0] * SIZE)]
    for i, operation in enumerate(invalid):
        try:
            operation()
            rejected = False
        except ValueError:
            rejected = True
        check(f"invalid_{i}", rejected)
    assert len(invalid) == protocol["gates"]["invalid_input_cases"]
    return {"schema": "hepta.hcsn.positive-weight-q48.results.v1", "environment": {"python": platform.python_version(), "numpy": np.__version__},
            "checked": len(checks), "passed": sum(c["passed"] for c in checks), "all_checks_passed": all(c["passed"] for c in checks),
            "checks": checks, "metadata": meta, "integer_weights": q, "rates_unchanged": source["weights"]["rates"],
            "maximum_observed_abs_accumulator": maximum_accumulator, "proved_abs_accumulator_bound": 1 << 112,
            "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (HERE / "compiler.py", HERE / "qualify.py", HERE / "PROTOCOL.json")},
            "input_result_sha256": protocol["source_sha256"], "elapsed_seconds": time.perf_counter() - started,
            "limits": ["Reference integer arithmetic only; no HIA machine execution.", "Decay rates, exponentials, temporal dynamics and their quantization remain unchanged/unqualified here.", "This bounds perturbation of the fixed weight bank, not target-relative error, long-tail relative error or task quality."]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({k: result[k] for k in ("checked", "passed", "all_checks_passed", "metadata", "elapsed_seconds")}))
    raise SystemExit(0 if result["all_checks_passed"] else 1)
