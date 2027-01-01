"""Directed integer intervals for the one-row zero-failure example.

The profile uses exact decimals. This checks mathematical thresholds,
independent of exp, log, lgamma and the training programs.
"""
import json
from fractions import Fraction as Q
from math import comb


def check(valid, reason):
    if not valid:
        raise ValueError(reason)


def exp_enclosure(x, terms):
    # Sum from 0 through terms. The remaining ratio is at most x/(terms+2).
    check(0 < x < terms + 2, "series")
    term = total = Q(1)
    for k in range(1, terms + 1):
        term *= x / k
        total += term
    first = term * x / (terms + 1)
    return total, total + first / (1 - x / (terms + 2))


def switch(terms):
    # Multiply the difference ratio by exp(1.5).
    a, b = exp_enclosure(Q(11, 10), terms)
    c, d = exp_enclosure(Q(19, 2), terms)
    return (a - 1) / (d - 1), (b - 1) / (c - 1)


def bounds(lo, hi, scale):
    check(0 <= lo <= hi, "positive interval")
    return (scale * lo.numerator // lo.denominator,
            -(-scale * hi.numerator // hi.denominator))


def power(interval, n, scale):
    # All endpoints are nonnegative and scaled by scale.
    def product(a, b):
        return a[0] * b[0] // scale, -(-a[1] * b[1] // scale)
    result = scale, scale
    while n:
        if n % 2:
            result = product(result, interval)
        interval = product(interval, interval)
        n //= 2
    return result


def certificate(digits, terms):
    scale = 10 ** digits
    lo, hi = switch(terms)
    check(0 < lo < hi < 1, "critical probability")
    survival = bounds(1-hi, 1-lo, scale)
    # Compare the fixed-time probability with alpha = 1/20.
    fixed = {}
    for n in (19966, 19967):
        a, b = power(survival, n, scale)
        fixed[n] = [20*a - scale, 20*b - scale]
    check(fixed[19966][0] > 0 and fixed[19967][1] < 0, "fixed bracket")
    # Compare E_n with 20 by multiplying both sides by (1-p)^n.
    # E_n = C(2n,n) / (4^n * (1-p)^n).
    mixture = {}
    for n in (60471, 60472):
        beta = Q(comb(2*n, n), 4**n)
        x, y = bounds(beta, beta, scale)
        a, b = power(survival, n, scale)
        mixture[n] = [x - 20*b, y - 20*a]
    check(mixture[60471][1] < 0 and mixture[60472][0] > 0, "mixture bracket")
    # E_0=1. Consecutive ratios increase with n, so the largest E
    # on [0,60471] is attained at one of those two endpoints.
    return dict(scale=scale, terms=terms, switch=bounds(lo, hi, scale),
                fixed_residual=fixed, mixture_residual=mixture,
                fixed_count=19967, mixture_count=60472)


if __name__ == "__main__":
    print(json.dumps([certificate(24, 72), certificate(48, 112)],
                     sort_keys=True, indent=2))
