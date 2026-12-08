"""Exact new inequalities on immutable, previously solved query-tree moments.

No model grid is rerun, no random tree is sampled, and no neural library is used.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


SOURCE_PIN = "8591f06a47372734ee104581db7fe7144edfbe7d2317161ddbc5a1660b4a70dc"
RESULT_PIN = "36d807ba1e43476dbc9ca79ff4aef613071585a5e23099eca5fb5f5e1f79c1a9"


def decode(value):
    numerator, denominator = value.split("/")
    return F(int(numerator, 16), int(denominator, 16))


def encode(value):
    value = F(value)
    return f"{value.numerator:#x}/{value.denominator:#x}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence-directory", type=Path, default=Path(__file__).parent)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    files = {
        "recursive_bernoulli_actor_reference.py": SOURCE_PIN,
        "recursive_bernoulli_actor_reference_results.json": RESULT_PIN,
    }
    for name, pin in files.items():
        assert hashlib.sha256((args.evidence_directory / name).read_bytes()).hexdigest() == pin
    old = json.loads((args.evidence_directory / next(reversed(files))).read_bytes())
    assert old["status"] == "passed" and len(old["cases"]) == 36
    bound = (F(1, 100) + F(1, 144)) / F(1, 5) ** 2
    assert bound == F(61, 144)
    rows = []
    for case in old["cases"]:
        h = case["horizon"]
        second = decode(case["successful_tree_score_second_moment"])
        work = decode(case["cost"]["K"]["all_failed_and_success_queries_mean"])
        assert 0 <= second <= bound * work <= bound * 2 * h
        rows.append({
            "horizon": h,
            "index": case["index"],
            "success_tree_second": encode(second),
            "martingale_upper": encode(bound * work),
            "linear_horizon_upper": encode(bound * 2 * h),
        })
    constant_examples = [{
        "horizon": h,
        "whole_success_tree_variance": encode(F(h, 4)),
        "fixed_half_fresh_outer_variance": encode((1 - F(1, 2) ** h) / 4),
        "true_gradient": encode(0),
    } for h in (0, 1, 2, 5)]
    result = {
        "schema": "hepta.success-query-martingale.cached-exact-check.v1",
        "status": "passed",
        "scope": "New inequalities on 36 immutable old exact rows; no grid rerun or random/native call.",
        "input_sha256": files,
        "score_square_bound": encode(bound),
        "checked_rows": rows,
        "constant_terminal_counterexamples": constant_examples,
    }
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
