"""Declared observed-gap scenarios; these are not power guarantees."""

from fractions import Fraction
import json
from pathlib import Path

from admission import ceil_log2, sqrt_upper


def radius(method, n, variance, alpha):
    if method == "hoeffding":
        return 6 * sqrt_upper(Fraction(ceil_log2(2/alpha), 2*n))
    log_upper = ceil_log2(4/alpha)
    return sqrt_upper(2*variance*log_upper/n) + Fraction(14*log_upper, n-1)


def required_blocks(method, gap, variance, alpha):
    lo, hi = 1, 2
    while radius(method, hi, variance, alpha) >= gap:
        hi *= 2
    while hi-lo > 1:
        mid = (lo+hi)//2
        if radius(method, mid, variance, alpha) < gap:
            hi = mid
        else:
            lo = mid
    return hi


def report():
    alpha = Fraction(1, 100*32*10)
    rows = []
    for gap in (Fraction(1,10), Fraction(1,20), Fraction(1,100)):
        for method, variance in (("hoeffding", Fraction(0)),
                                 ("empirical_bernstein", Fraction(0)),
                                 ("empirical_bernstein", Fraction(1,100))):
            n = required_blocks(method, gap, variance, alpha)
            rows.append({"method": method, "observed_mean_improvement": str(gap),
                         "observed_variance_scenario": None if method == "hoeffding" else str(variance),
                         "minimum_blocks_for_radius_below_observed_gap": n,
                         "complete_student_paths": 8*n, "core_transitions": 24*n,
                         "logical_service_credits": 1480*n,
                         "radius_at_n_upper": str(radius(method,n,variance,alpha))})
    return {"family_alpha": "1/100", "maximum_candidates": 32, "looks_per_candidate": 10,
            "single_look_alpha": str(alpha), "difference_range_width": 6, "rows": rows,
            "neural_calls": 0, "random_draws": 0,
            "interpretation": "Analytic planning scenarios for observed gaps; not future sample variance or power guarantees"}


if __name__ == "__main__":
    import sys
    result = report()
    with Path(sys.argv[1]).open("x") as handle:
        json.dump(result,handle,sort_keys=True,indent=2)
        handle.write("\n")
    print(json.dumps(result,indent=2))
