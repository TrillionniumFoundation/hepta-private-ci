#!/usr/bin/env python3
"""Check two explicit mathematical examples; no model, sampling, or training.

All proof comparisons use Fraction. Floats are display fields only. Logarithm
intervals use the atanh series with a rational upper bound on its omitted tail.
"""
from __future__ import annotations

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

LOG_TERMS = 64


def fraction_record(value: F) -> dict[str, object]:
    return {"numerator": str(value.numerator),
            "denominator": str(value.denominator), "display_float": float(value)}


def log_interval(x: F, terms: int = LOG_TERMS) -> tuple[F, F]:
    """ln(x)=2 sum(k>=0) z**(2*k+1)/(2*k+1), z=(x-1)/(x+1)."""
    if not isinstance(x, F) or x <= 0 or terms < 1:
        raise ValueError("positive Fraction and positive term count required")
    z = (x - 1) / (x + 1)
    center = 2 * sum((z ** (2 * k + 1) / (2 * k + 1)
                      for k in range(terms)), F(0))
    tail = 2 * abs(z) ** (2 * terms + 1) / (
        (2 * terms + 1) * (1 - z * z))
    return center - tail, center + tail


def log_loss_interval(p: F, q: F) -> tuple[F, F]:
    if not (0 <= p <= 1 and 0 < q < 1):
        raise ValueError("Bernoulli probabilities outside their domains")
    low_q, high_q = log_interval(q)
    low_other, high_other = log_interval(1 - q)
    return (-p * high_q - (1 - p) * high_other,
            -p * low_q - (1 - p) * low_other)


def interval_record(bounds: tuple[F, F]) -> dict[str, object]:
    lower, upper = bounds
    if lower > upper:
        raise AssertionError("inverted interval")
    return {"lower": fraction_record(lower), "upper": fraction_record(upper),
            "width": fraction_record(upper - lower)}


def uniform_upper_half_moment(degree: int) -> F:
    if degree < 0:
        raise ValueError("nonnegative degree required")
    return 2 * (1 - F(1, 2) ** (degree + 1)) / (degree + 1)


def brier(p: F, q: F) -> F:
    return p * (1 - q) ** 2 + (1 - p) * q ** 2


def threshold_reward(p: F, q: F) -> tuple[int, F]:
    if q == F(1, 2):
        raise ValueError("example does not specify tie breaking")
    action = int(q > F(1, 2))
    return action, p if action else 1 - p


def verify() -> dict[str, object]:
    checks: list[str] = []

    def require(condition: bool, name: str) -> None:
        if not condition:
            raise AssertionError(name)
        checks.append(name)

    first = uniform_upper_half_moment(1)
    second = uniform_upper_half_moment(2)
    node = F(3, 4)
    posterior_predictive = second / first
    require(uniform_upper_half_moment(0) == 1, "continuous prior normalized")
    require(first == node, "one-node first moment is exact")
    require(second == F(7, 12), "continuous second moment is 7/12")
    require(node * node == F(9, 16), "node second moment is 9/16")
    require(second - node * node == F(1, 48), "two-observation gap is 1/48")
    require(posterior_predictive == F(7, 9), "posterior predictive is 7/9")
    require(posterior_predictive - node == F(1, 36), "conditional predictive gap is 1/36")

    truth, baseline, candidate = F(51, 100), F(9, 10), F(49, 100)
    base_action, base_reward = threshold_reward(truth, baseline)
    cand_action, cand_reward = threshold_reward(truth, candidate)
    base_brier, cand_brier = brier(truth, baseline), brier(truth, candidate)
    base_log = log_loss_interval(truth, baseline)
    cand_log = log_loss_interval(truth, candidate)
    require(base_action == 1 and cand_action == 0, "the threshold actions differ")
    require(base_reward == F(51, 100) and cand_reward == F(49, 100),
            "both decision rewards match their exact probabilities")
    require(cand_reward - base_reward == -F(1, 50), "candidate reward decreases by 1/50")
    require(base_brier == F(201, 500), "baseline expected Brier is 0.402")
    require(cand_brier == F(2503, 10000), "candidate expected Brier is 0.2503")
    require(cand_brier < base_brier, "candidate strictly improves expected Brier")
    require(cand_log[1] < base_log[0], "candidate strictly improves expected log loss")
    require(abs(truth - candidate) < abs(truth - baseline),
            "candidate Bernoulli law is closer in total variation")
    for name, bounds in (("baseline", base_log), ("candidate", cand_log)):
        require(0 < bounds[0] <= bounds[1], name + " log interval is ordered and positive")
        require(bounds[1] - bounds[0] < F(1, 10**12),
                name + " rational log interval width is below 1e-12")

    return {
        "schema": "hepta-explicit-observable-action-examples-v1",
        "scope": "two deterministic mathematical examples, not model evaluation",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "model_imports": 0, "stochastic_samples": 0, "training_or_candidate_runs": 0,
        "log_series_terms": LOG_TERMS, "all_checks_passed": True,
        "check_count": len(checks), "checks": checks,
        "one_node_example": {
            "first_moment": fraction_record(first),
            "continuous_second_moment": fraction_record(second),
            "node_second_moment": fraction_record(node * node),
            "joint_probability_gap": fraction_record(second - node * node),
            "continuous_next_after_positive": fraction_record(posterior_predictive),
            "node_next_after_positive": fraction_record(node)},
        "proper_score_example": {
            "truth": fraction_record(truth), "baseline_forecast": fraction_record(baseline),
            "candidate_forecast": fraction_record(candidate),
            "baseline_action": base_action, "candidate_action": cand_action,
            "baseline_reward": fraction_record(base_reward),
            "candidate_reward": fraction_record(cand_reward),
            "reward_change": fraction_record(cand_reward - base_reward),
            "baseline_brier": fraction_record(base_brier),
            "candidate_brier": fraction_record(cand_brier),
            "baseline_log_loss": interval_record(base_log),
            "candidate_log_loss": interval_record(cand_log),
            "strict_log_improvement_lower_bound": fraction_record(base_log[0] - cand_log[1])}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = verify()
    encoded = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output is None:
        print(encoded, end="")
    else:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(encoded)
        print(json.dumps({"all_checks_passed": result["all_checks_passed"],
                          "check_count": result["check_count"],
                          "result_bytes": len(encoded.encode()),
                          "result_sha256": hashlib.sha256(encoded.encode()).hexdigest(),
                          "source_sha256": result["source_sha256"]}, sort_keys=True))


if __name__ == "__main__":
    main()
