"""Exact binomial mass check for a separate bounded fresh-gate proposal.

No Hepta models are trained. Integer tail masses are exact for each reported
cutoff; the analytic cutoff is evaluated with 90-digit Decimal arithmetic.
This does not apply a probability claim to the frozen raw-NLL studies.
"""

import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import time


def cutoff(n, comparisons, alpha):
    with localcontext() as context:
        context.prec = 90
        log_argument = Decimal(comparisons * alpha.denominator) / alpha.numerator
        radius = (Decimal(2) * log_argument.ln() / n).sqrt()
        threshold = Decimal(n) * (1 + radius) / 2
        k = int(threshold.to_integral_value(rounding="ROUND_CEILING"))
        gap = min(threshold - int(threshold), k - threshold)
        if gap < Decimal("1e-60"):
            raise ValueError("cutoff too close to an integer for this numerical check")
        return k, str(radius), str(gap)


def exact_tail(n, k, probability):
    a, b = probability.numerator, probability.denominator
    numerator = sum(
        math.comb(n, j) * a**j * (b - a) ** (n - j) for j in range(k, n + 1)
    )
    denominator = b**n
    return numerator, denominator


def check():
    alpha, comparisons = Fraction(1, 20), 3
    rows = []
    for n in (32, 128, 512, 2048):
        k, radius, gap = cutoff(n, comparisons, alpha)
        for probability in (Fraction(1, 2), Fraction(49, 100), Fraction(3, 5)):
            numerator, denominator = exact_tail(n, k, probability)
            mean = 1 - 2 * probability
            harmful = mean >= 0
            within_bound = numerator * comparisons * alpha.denominator <= (
                denominator * alpha.numerator
            )
            if harmful and not within_bound:
                raise AssertionError("exact false-accept mass exceeds declared bound")
            rows.append(
                dict(
                    n=n,
                    probability_negative_difference=str(probability),
                    true_mean_difference=str(mean),
                    radius=radius,
                    accepted_negative_count_at_least=k,
                    cutoff_distance_from_integer=gap,
                    exact_tail_numerator=str(numerator),
                    exact_tail_denominator=str(denominator),
                    probability=float(Fraction(numerator, denominator)),
                    harmful_or_equal=harmful,
                    false_accept_bound_check=within_bound if harmful else None,
                )
            )
    return dict(
        schema="hepta.fresh-gate-exact-binomial-check.v1",
        alpha_per_round=str(alpha),
        simultaneous_comparisons=comparisons,
        score_difference_support=[-1, 1],
        adoption_margin=0,
        cost_offset=0,
        rows=rows,
        exact_false_accept_checks=sum(r["harmful_or_equal"] for r in rows),
        failed_checks=0,
        scope=(
            "Exact discrete probabilities for specified integer acceptance cutoffs; "
            "not model efficacy, current raw-NLL qualification, or a machine-checked "
            "transcendental interval proof. No simulated trial counts or training."
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    report = check()
    report["wall_seconds"] = time.perf_counter() - started
    report["script_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(
        json.dumps(
            dict(
                exact_false_accept_checks=report["exact_false_accept_checks"],
                failed_checks=report["failed_checks"],
                wall_seconds=report["wall_seconds"],
                rows=[
                    {
                        k: r[k]
                        for k in (
                            "n",
                            "true_mean_difference",
                            "accepted_negative_count_at_least",
                            "probability",
                        )
                    }
                    for r in report["rows"]
                ],
            )
        )
    )


if __name__ == "__main__":
    main()
