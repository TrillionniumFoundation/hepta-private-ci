"""Exact moment-ratio certificate; no exp/log or floating-point approximation."""
from fractions import Fraction as Q


def floor_moment_certificate(moments):
    if type(moments) is not tuple or len(moments) != 3:
        raise TypeError("three fixed action moments")
    for x in moments:
        if type(x) is not Q or x <= 0:
            raise ValueError("positive exact action moments")
        if max(x.numerator.bit_length(), x.denominator.bit_length()) > 4096:
            raise ValueError("moment bit cap")
    best = min(moments)
    optimal = sum(moments, Q()) / 16 + Q(13, 16) * best
    return {
        "best_pure_moment": best,
        "closed_floor_optimal_moment": optimal,
        "gap_log_argument": optimal / best,
        "span_exp_ratio": max(moments) / best,
        "span_bound_log_argument": Q(7, 8) + max(moments) / (8 * best),
        "eta": Q(4),
        "finite_shared_logits_optimality_claimed": False,
    }
