#!/usr/bin/env python3
"""Exact arithmetic witnesses for the source-pinned scalar NDU proof.

This is an independent integer/rational checker, not a production native call,
not a complete Rust crate test, and not a model-quality experiment. The proof
covers the full allowed domain; the finite checks exercise signed rounding,
extreme intermediates, clipping, and counterexamples to broader claims.
"""

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import random


Q = 1 << 32
MIN = -(1 << 63)
MAX = (1 << 63) - 1
SOURCE_PINS = {
    "recursive": ("codex-rs/hepta-ndu/src/recursive.rs", "e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d"),
    "fixed": ("codex-rs/hepta-ndu/src/fixed.rs", "eb6b1fe339c7ebdfc2d647cebebd899e7a0a507a"),
}
PRICE_SHA256 = "3d9457539ae4023e4c6d3bb76094277d981be220bdc6207a6a4da3aef53a58a4"
BRIDGE_GIT_BLOB = "11b0e6611ad20e775f74f5ea7c2a32d50584ec63"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def multiplication(d, value):
    # Python Fraction performs exact rational round-to-nearest/ties-to-even.
    assert 0 <= d <= Q and MIN <= value <= MAX
    answer = round(Fraction(d * value, Q))
    assert MIN <= answer <= MAX
    assert min(0, value) <= answer <= max(0, value)
    return answer


def aggregate(instant, discount, continuation, lower, upper):
    assert MIN <= lower < upper <= MAX
    assert lower <= instant <= upper and lower <= continuation <= upper
    raw = instant + multiplication(discount, continuation)
    assert -(1 << 64) <= raw <= (1 << 64) - 2
    return max(lower, min(upper, raw))


def path_value(instants, discounts, terminal=0, lower=-8 * Q, upper=8 * Q):
    assert 1 <= len(instants) == len(discounts) <= 512
    value = terminal
    values = [terminal]
    for instant, discount in reversed(list(zip(instants, discounts))):
        value = aggregate(instant, discount, value, lower, upper)
        values.append(value)
    return list(reversed(values))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ci-root", type=Path, required=True)
    parser.add_argument("--price-native", type=Path, required=True)
    parser.add_argument("--bridge", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source_pins = {}
    for name, (relative, expected) in SOURCE_PINS.items():
        raw = (args.ci_root / relative).read_bytes()
        assert git_blob(raw) == expected, "SOURCE_BLOB_CHANGED:" + name
        source_pins[name] = {"path": relative, "git_blob": expected, "sha256": sha(raw)}
    price = args.price_native.read_bytes()
    bridge = args.bridge.read_bytes()
    assert sha(price) == PRICE_SHA256, "PRICE_CALLER_CHANGED"
    assert git_blob(bridge) == BRIDGE_GIT_BLOB, "BRIDGE_CHANGED"
    source_pins["price_native"] = {"sha256": sha(price), "git_blob": git_blob(price)}
    source_pins["bridge"] = {"sha256": sha(bridge), "git_blob": git_blob(bridge)}

    discounts = sorted({0, 1, 2, Q // 4, Q // 2 - 1, Q // 2, Q // 2 + 1, Q - 2, Q - 1, Q})
    values = sorted({MIN, MIN + 1, MIN + Q - 1, -8 * Q, -Q - 1, -Q, -Q + 1,
                     -3, -2, -1, 0, 1, 2, 3, Q - 1, Q, Q + 1, 8 * Q, MAX - Q, MAX - 1, MAX})
    corner_pairs = 0
    for d in discounts:
        for i, first in enumerate(values):
            for second in values[i:]:
                assert multiplication(d, first) <= multiplication(d, second)
                corner_pairs += 1
    rng = random.Random(20261217)
    random_pairs = 50000
    for _ in range(random_pairs):
        d = rng.randrange(Q + 1)
        first, second = sorted((rng.randrange(MIN, MAX + 1), rng.randrange(MIN, MAX + 1)))
        assert multiplication(d, first) <= multiplication(d, second)
        lower = rng.randrange(MIN, first + 1)
        upper = rng.randrange(max(lower + 1, second), MAX + 1)
        instant = rng.randrange(lower, upper + 1)
        assert aggregate(instant, d, first, lower, upper) <= aggregate(instant, d, second, lower, upper)

    # These are exact permitted numeric-domain witnesses, not observed models.
    plateau = {
        "zero_discount": [aggregate(0, 0, 0, -Q, Q), aggregate(0, 0, Q, -Q, Q)],
        "ties_even_one_raw_unit": [aggregate(0, Q // 2, 0, -Q, Q), aggregate(0, Q // 2, 1, -Q, Q)],
        "clip": [aggregate(8 * Q, Q, 0, -8 * Q, 8 * Q), aggregate(8 * Q, Q, Q, -8 * Q, 8 * Q)],
    }
    assert all(pair[0] == pair[1] for pair in plateau.values())

    # Exact PRICE time mapping: two rows one hour apart, n fixed at two.
    discount = round(math.exp(-1.0) * Q)
    baseline_losses = [0.0, 2.0]
    candidate_losses = [0.75, 0.0]
    baseline_instants = [round(-loss / 2 * Q) for loss in baseline_losses]
    candidate_instants = [round(-loss / 2 * Q) for loss in candidate_losses]
    baseline_value = path_value(baseline_instants, [discount, Q])[0]
    candidate_value = path_value(candidate_instants, [discount, Q])[0]
    assert sum(candidate_losses) < sum(baseline_losses) and candidate_value < baseline_value
    mean_counterexample = {
        "synthetic_not_checkpoint_result": True,
        "n": 2, "time_gap_ms": 3600000, "discount_q32": discount,
        "baseline_brier": baseline_losses, "candidate_brier": candidate_losses,
        "baseline_mean_brier": sum(baseline_losses) / 2,
        "candidate_mean_brier": sum(candidate_losses) / 2,
        "baseline_utility_q32": baseline_value, "candidate_utility_q32": candidate_value,
        "baseline_utility": baseline_value / Q, "candidate_utility": candidate_value / Q,
    }

    # General nonmonotone G defeats the induction despite local certificates.
    nonmonotone_counterexample = {
        "synthetic_not_current_ndu_profile": True,
        "root_aggregator": "G_root(v)=-v",
        "old_child_value": 0, "new_child_value": 1,
        "old_root_value": 0, "root_one_step_value_on_old_children": 0,
        "new_root_value": -1,
        "all_one_step_conditions_hold": True,
        "current_q32_profile_rejects_negative_discount": True,
    }
    result = {
        "schema": "hepta.wsp.ndu-monotonicity-witnesses.v1",
        "scope": "SOURCE_PINNED_PROOF_AND_INDEPENDENT_INTEGER_RATIONAL_CHECKS",
        "native_rust_function_reexecuted": False,
        "production_model_or_native_binary_reexecuted": False,
        "full_domain_claim_basis": "ANALYTIC_MONOTONICITY_PROOF_NOT_FINITE_TEST_COVERAGE",
        "ci_source_commit": "78fdb0cf8537e3a84fc6e0a849707559c80881e8",
        "ci_comparison_commit": "07c9e395975298ac25d63885cd376c6a5548d489",
        "trader_source_commit": "ffec655e69c610e0c4af41c00e3565e84edeb940",
        "source_pins": source_pins,
        "corner_order_pairs": corner_pairs,
        "deterministic_random_order_pairs": random_pairs,
        "non_strict_monotonicity_witnesses_q32": plateau,
        "mean_brier_not_sufficient": mean_counterexample,
        "nonmonotone_aggregator_counterexample": nonmonotone_counterexample,
        "check_result": "PASS",
        "trade_requests_or_model_edits": 0,
    }
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
