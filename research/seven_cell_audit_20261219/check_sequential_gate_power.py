"""Exact power checks at a conservatively planned fresh-gate sample budget.

Continues the fixed bounded Bernoulli fixture, not the Hepta confirmation study.
The declared target effect is fixed before any probability calculation.
"""

import argparse
from fractions import Fraction as F
import hashlib
import importlib.util
import json
from pathlib import Path
import time


BUDGET_SOURCE_SHA = "8726e53ed9354473db9462e14dca65f583378ff2b4207b8bcc104d57326a861c"


def binomial_cdf(n, maximum, probability):
    a, b = probability.numerator, probability.denominator
    if not 0 < a < b or not -1 <= maximum <= n:
        raise ValueError("invalid bounded binomial fixture")
    term, total = (b - a) ** n, 0
    for k in range(maximum + 1):
        total += term
        if k < maximum:
            term, remainder = divmod(term * (n - k) * a, (k + 1) * (b - a))
            if remainder:
                raise AssertionError("integer recurrence lost exactness")
    return F(total, b**n)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("output must be absent")
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    source = Path(__file__).with_name("check_sequential_gate_budget.py")
    if hashlib.sha256(source.read_bytes()).hexdigest() != BUDGET_SOURCE_SHA:
        raise ValueError("fixed budget implementation changed")
    spec = importlib.util.spec_from_file_location("fixed_gate_budget", source)
    budget = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(budget)
    comparisons = 0
    for n in (1, 4, 32, 128):
        for maximum in (-1, 0, n // 2, n):
            for p in (F(1, 2), F(2, 5)):
                if binomial_cdf(n, maximum, p) != budget.tail(n, maximum, p):
                    raise AssertionError("independent integer/direct-sum CDF mismatch")
                comparisons += 1
    target_improvement, margin, beta = F(1, 5), F(0), F(1, 20)
    rows = []
    for t in (1, 10, 100, 1000):
        allocation = budget.ALPHA / (t * (t + 1))
        upper_alpha = budget.log_upper(1 / allocation)
        upper_beta = budget.log_upper(1 / beta)
        lower_n = 4 * (upper_alpha + upper_beta) / (target_improvement - margin) ** 2
        n = (lower_n.numerator + lower_n.denominator - 1) // lower_n.denominator
        # (sqrt(a)+sqrt(b))^2 <= 2(a+b) makes this an exact rational
        # sufficient condition for r_alpha+r_beta <= improvement-margin.
        if F(4) * (upper_alpha + upper_beta) / n > (target_improvement - margin) ** 2:
            raise AssertionError("planned power radius is too large")
        threshold, radius_squared = budget.cutoff(n, allocation)
        null_accept = binomial_cdf(n, threshold, F(1, 2))
        better_accept = binomial_cdf(n, threshold, F(2, 5))
        if null_accept > allocation or better_accept < 1 - beta:
            raise AssertionError("exact fixture violates declared risk/power contract")
        rows.append(
            dict(
                round=t,
                n=n,
                allocation=str(allocation),
                beta=str(beta),
                target_improvement=str(target_improvement),
                margin=str(margin),
                logarithm_upper_alpha=str(upper_alpha),
                logarithm_upper_beta=str(upper_beta),
                radius_squared=str(radius_squared),
                maximum_positive_outcomes=threshold,
                null_accept_probability=float(null_accept),
                better_accept_probability=float(better_accept),
                null_accept_exact=str(null_accept),
                better_accept_exact=str(better_accept),
                exact_risk_bound_passed=True,
                exact_power_at_least_95_percent=True,
            )
        )
    if hashlib.sha256(source.read_bytes()).hexdigest() != BUDGET_SOURCE_SHA:
        raise ValueError("reference source changed during calculation")
    summary = dict(
        schema="hepta.sequential-gate-power.v1",
        status="EXACT_FINITE_FIXTURE_VERIFIED",
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        budget_source_sha256=BUDGET_SOURCE_SHA,
        cases=len(rows),
        independent_cdf_comparisons=comparisons,
        wall_seconds=time.perf_counter() - started_wall,
        process_cpu_seconds=time.process_time() - started_cpu,
        all_probability_and_budget_arithmetic_exact=True,
        model_training_performed=False,
        confirmation_data_read=False,
        empirical_hepta_power_estimate=False,
    )
    with args.output.open("x") as stream:
        for row in [summary, *rows]:
            stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps(summary, sort_keys=True))
    for row in rows:
        print(
            json.dumps(
                {k: v for k, v in row.items() if not k.endswith("_exact")},
                sort_keys=True,
            )
        )


if __name__ == "__main__":
    main()
