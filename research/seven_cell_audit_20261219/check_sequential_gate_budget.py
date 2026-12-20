"""Exact finite-distribution audit of a summable fresh-gate error budget.

This enumerates a declared Bernoulli fixture. It does not sample data, train
models, inspect confirmation results, or estimate Hepta task-level error rates.
All probability arithmetic is Fraction; only display summaries use float.
"""

import argparse
from functools import lru_cache
import hashlib
import json
from math import comb
from pathlib import Path
import platform
import time
from fractions import Fraction as F


ALPHA = F(1, 20)


def log_upper(x):
    """ln(x) <= ceil(log2(x))*7/10, without evaluating a transcendental."""
    if x <= 1:
        raise ValueError("x must exceed one")
    k = 0
    while 2**k < x:
        k += 1
    return F(7 * k, 10)


def cutoff(n, allocation):
    # D_i is +1 with probability p and -1 otherwise. Accept only at the
    # fixed full n: mean(D) + sqrt(2*log(1/allocation)/n) < 0.
    # Use a rigorous conservative log upper bound and compare squares exactly.
    r_squared = 2 * log_upper(1 / allocation) / n
    accepted = [
        k for k in range(n + 1) if 2 * k < n and F(2 * k - n, n) ** 2 > r_squared
    ]
    maximum = max(accepted, default=-1)
    if accepted != list(range(maximum + 1)):
        raise AssertionError("acceptance set is not an initial segment")
    return maximum, r_squared


@lru_cache(maxsize=None)
def tail(n, maximum, p):
    return sum(
        (F(comb(n, k)) * p**k * (1 - p) ** (n - k) for k in range(maximum + 1)), F(0)
    )


def run_case(n, rounds, schedule):
    survive_null, spend, expected_accept_better = F(1), F(0), F(0)
    details = []
    for t in range(1, rounds + 1):
        allocation = ALPHA if schedule == "reset" else ALPHA / (t * (t + 1))
        threshold, radius_squared = cutoff(n, allocation)
        false_accept = tail(n, threshold, F(1, 2))
        better_accept = tail(n, threshold, F(2, 5))
        if false_accept > allocation:
            raise AssertionError(
                "declared single-round bound fails on the exact fixture"
            )
        survive_null *= 1 - false_accept
        spend += allocation
        expected_accept_better += better_accept
        details.append(
            dict(
                round=t,
                allocation=str(allocation),
                maximum_positive_outcomes=threshold,
                radius_squared=str(radius_squared),
                null_accept_probability=str(false_accept),
                better_accept_probability=str(better_accept),
            )
        )
    risk = 1 - survive_null
    if schedule == "summable":
        if spend != ALPHA * rounds / (rounds + 1) or risk > spend or spend >= ALPHA:
            raise AssertionError("summable exact risk/spending bound failed")
    return dict(
        n=n,
        rounds=rounds,
        schedule=schedule,
        total_independent_units=n * rounds,
        alpha_total=str(ALPHA),
        allocated_error_sum=str(spend),
        any_null_accept_probability=float(risk),
        any_null_accept_exact_numerator_bits=risk.numerator.bit_length(),
        any_null_accept_exact_denominator_bits=risk.denominator.bit_length(),
        expected_better_accept_count=float(expected_accept_better),
        better_mean_difference="-1/5",
        null_mean_difference="0",
        exact_comparison_any_null_risk_le_alpha=risk <= ALPHA,
        rounds_detail=details,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("output must be absent")
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    # Positive Taylor terms give exp(7/10) > 1+x+x^2/2+x^3/6 > 2.
    # Therefore ln(2)<7/10, justifying the rational upper radius.
    x = F(7, 10)
    if 1 + x + x * x / 2 + x * x * x / 6 <= 2:
        raise AssertionError("logarithm bound proof check")
    rows = [
        run_case(n, rounds, schedule)
        for n in (32, 128)
        for rounds in (1, 10, 100, 1000)
        for schedule in ("reset", "summable")
    ]
    if not any(
        r["schedule"] == "reset" and not r["exact_comparison_any_null_risk_le_alpha"]
        for r in rows
    ):
        raise AssertionError("counterexample absent")
    summary = dict(
        schema="hepta.sequential-gate-budget.v1",
        status="EXACT_FINITE_FIXTURE_VERIFIED",
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        cases=len(rows),
        python=platform.python_version(),
        wall_seconds=time.perf_counter() - started_wall,
        process_cpu_seconds=time.process_time() - started_cpu,
        all_probabilities_computed_with_exact_fractions=True,
        independent_rounds_only_for_fixture_product=True,
        adaptive_conditional_guarantee_uses_union_bound_not_this_product=True,
        model_training_performed=False,
        confirmation_data_read=False,
        empirical_hepta_false_accept_rate=False,
    )
    with args.output.open("x") as stream:
        for row in [summary, *rows]:
            stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps(summary, sort_keys=True))
    for row in rows:
        print(
            json.dumps(
                {key: value for key, value in row.items() if key != "rounds_detail"},
                sort_keys=True,
            )
        )


if __name__ == "__main__":
    main()
