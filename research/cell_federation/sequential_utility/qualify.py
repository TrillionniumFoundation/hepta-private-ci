#!/usr/bin/env python3
"""Execute the preregistered finite-model check with exact rational arithmetic."""

import argparse
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/cell_learning"))
from sequential_utility import Contract, CostAxis, PairedUnit, replay


def encoded(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "decimal_display": float(value)}


def first_crossing(horizon, probability, boundary):
    live = {0: F(1)}
    crossed = []
    for time_index in range(1, horizon + 1):
        next_live = {}
        first = F(0)
        for successes, mass in live.items():
            for increment, chance in ((0, 1 - probability), (1, probability)):
                h = successes + increment
                amount = mass * chance
                if boundary(time_index, h):
                    first += amount
                else:
                    next_live[h] = next_live.get(h, F(0)) + amount
        live = next_live
        crossed.append(first)
    total = sum(crossed, F(0))
    never = sum(live.values(), F(0))
    if total + never != 1:
        raise AssertionError("probability mass was not preserved")
    return total, never, crossed


def publish_create_only(output, value):
    """Publish complete result bytes once; never replace an existing result.

    Atomic visibility uses a same-directory hard link after flushing the file.
    This does not claim directory-metadata durability across power failure.
    """
    output = Path(output)
    payload = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode("utf-8")
    with tempfile.TemporaryDirectory(prefix=".result-stage-", dir=output.parent) as temporary:
        staged = Path(temporary) / "result.json"
        with staged.open("xb") as handle:
            if handle.write(payload) != len(payload):
                raise OSError("short result write")
            handle.flush()
            os.fsync(handle.fileno())
        os.link(staged, output)
    if output.read_bytes() != payload:
        raise OSError("published result readback mismatch")


def run(output):
    output = Path(output)
    if output.exists():
        raise FileExistsError("refusing to overwrite an existing experimental result")
    start = time.monotonic_ns()
    protocol_path = Path(__file__).with_name("PROTOCOL.json")
    protocol_raw = protocol_path.read_bytes()
    protocol = json.loads(protocol_raw)
    stakes = tuple(F(value) for value in protocol["stakes"])
    alpha = F(protocol["alpha"])
    maximum = max(protocol["horizons"])
    positive = [[(1 + stake) ** n for n in range(maximum + 1)] for stake in stakes]
    negative = [[(1 - stake) ** n for n in range(maximum + 1)] for stake in stakes]

    def capital(n, h):
        return sum((positive[j][h] * negative[j][n - h] for j in range(len(stakes))), F(0)) / len(stakes)

    table = {(n, h): capital(n, h) for n in range(1, maximum + 1) for h in range(n + 1)}
    tail = {}
    for n in range(1, maximum + 1):
        cumulative = 0
        for h in range(n, -1, -1):
            cumulative += math.comb(n, h)
            tail[n, h] = F(cumulative, 2**n)
    cases = []
    for probability_text in protocol["positive_sign_probabilities"]:
        probability = F(probability_text)
        for horizon in protocol["horizons"]:
            for name, boundary in (
                ("mixture", lambda n, h: table[n, h] >= 1 / alpha),
                ("reused_fixed_time_binomial", lambda n, h: tail[n, h] <= alpha),
            ):
                total, never, crossed = first_crossing(horizon, probability, boundary)
                if name == "mixture" and probability <= F(1, 2) and total > alpha:
                    raise AssertionError("null crossing exceeds the exact declared alpha")
                cases.append({
                    "method": name, "positive_sign_probability": probability_text,
                    "horizon": horizon, "probability_ever_crossed": encoded(total),
                    "probability_never_crossed": encoded(never),
                    "first_crossing_mass": [encoded(value) for value in crossed],
                })

    parent, candidate = "a" * 64, "b" * 64
    plan = Contract("exact-prefix-check", parent, candidate, "sign-model",
                    "complete-toy-cost", "source-component", alpha, F(0), maximum,
                    (CostAxis("cost", "utility", F(1), F(1)),), stakes)
    checked = []
    for n in (1, 2, 5, 16, 32):
        for h in sorted({0, n // 2, n}):
            signs = [1] * h + [-1] * (n - h)
            rows = tuple(PairedUnit(
                ordinal=i + 1, unit_id=f"unit-{i + 1}",
                source_components=(f"source-{i + 1:04}",),
                parent_sha256=parent, candidate_sha256=candidate,
                parent_quality=F(sign < 0), candidate_quality=F(sign > 0),
                parent_costs=(F(sign > 0),), candidate_costs=(F(sign < 0),),
            ) for i, sign in enumerate(signs))
            observed = replay(plan, rows)
            if observed.mixture != table[n, h]:
                raise AssertionError("replay disagrees with independent count formula")
            checked.append({"n": n, "positive": h, "mixture": encoded(observed.mixture)})

    hindsight_horizon = 12
    hindsight_needed = 5
    hindsight_probability = F(sum(math.comb(hindsight_horizon, h)
                                 for h in range(hindsight_needed, hindsight_horizon + 1)),
                              2**hindsight_horizon)
    result = {
        "schema": "hepta-sequential-utility-finite-model-v1",
        "experiment_kind": protocol["kind"],
        "protocol_sha256": hashlib.sha256(protocol_raw).hexdigest(),
        "source_sha256": {
            str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (Path(__file__), Path(__file__).with_name("test_publication.py"),
                         ROOT / "tools/cell_learning/sequential_utility.py",
                         ROOT / "tools/cell_learning/test_sequential_utility.py")
        },
        "python": sys.version, "platform": platform.platform(),
        "source_head": subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                                               text=True).strip(),
        "alpha": encoded(alpha), "stakes": [encoded(value) for value in stakes],
        "cases": cases, "independent_formula_prefix_comparisons": checked,
        "future_looking_stake_counterexample": {
            "invalid_rule": "stake 1 after seeing a positive score, otherwise stake 0",
            "null_positive_probability": "1/2", "horizon": hindsight_horizon,
            "threshold": 20, "needed_positive_scores": hindsight_needed,
            "probability_ever_crossed": encoded(hindsight_probability),
            "reason_invalid": "the stake is not measurable before the observed score",
        },
        "runtime_ns": time.monotonic_ns() - start,
        "production_reward_authorized": False,
    }
    publish_create_only(output, result)
    print(json.dumps({
        "output": str(output), "cases": len(cases),
        "null_at_512": [
            {"method": case["method"], "ever_crossed": case["probability_ever_crossed"]["decimal_display"]}
            for case in cases if case["horizon"] == 512 and case["positive_sign_probability"] == "1/2"
        ],
        "hindsight_invalid_crossing": float(hindsight_probability),
        "runtime_ns": result["runtime_ns"],
    }))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("refusing to overwrite an existing experimental result")
    run(args.output)
