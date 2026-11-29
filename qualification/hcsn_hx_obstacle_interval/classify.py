"""Directed-interval checks of the stationary obstacle on a fixed 108-contract panel."""

import itertools
import json
import math

import mpmath
from mpmath import iv


iv.dps = 50
ZERO = iv.mpf(0)
ONE = iv.mpf(1)
ROOT_TWO_PI = iv.sqrt(2 * iv.pi)


def maximum(x, y):
    return iv.mpf([max(x.a, y.a), max(x.b, y.b)])


def positive(x):
    return maximum(x, ZERO)


def normal(x):
    # The Taylor remainder of exp(-u), u>=0, has absolute value <= u**n/n!.
    # Integrate after expanding exp(-s*s/2) on the line segment between 0 and x.
    n = 64
    y = -(x * x) / 2
    term = ONE
    series = ONE
    for j in range(1, n):
        term *= y / j
        series += term / (2 * j + 1)
    remainder = abs(x) * abs(term * y / n) / ((2 * n + 1) * ROOT_TWO_PI)
    return ONE / 2 + x * series / ROOT_TWO_PI + iv.mpf([-remainder.b, remainder.b])


def boundary(delta, m, sigma, alpha, hazard, zero_hazard, *, r=None, total_p=None, total_c=None, tax=None):
    r = iv.mpf("0.05") if r is None else r
    total_p = iv.mpf(60) if total_p is None else total_p
    total_c = iv.mpf(4) if total_c is None else total_c
    tax = iv.mpf("0.25") if tax is None else tax
    q = r + hazard
    mu = r - delta - sigma**2 / 2
    a = mu / sigma**2
    z = iv.sqrt(a**2 + 2 * r / sigma**2)
    zhat = iv.sqrt(a**2 + 2 * q / sigma**2)
    eta, gamma = z - a, z + a
    u = sigma * iv.sqrt(m)
    tail = normal(-z * u)
    em = iv.exp(-q * m)

    def little_b(t):
        return (em * normal(t * u) - iv.exp(-hazard * m) * tail) / (z + t)

    def big_b(t):
        return (normal(t * u) - iv.exp((z**2 - t**2) * u**2 / 2) * tail) / (z + t)

    if zero_hazard:
        # Derivative of numerator w.r.t. t at t=-z, by l'Hopital.
        b_minus = u * iv.exp(-(z * u)**2 / 2) / ROOT_TWO_PI - z * u**2 * tail
    else:
        b_minus = big_b(-zhat)
    b_sum = b_minus + big_b(zhat)
    principal, coupon = total_p / m, total_c / m
    offset = principal - coupon / q
    numerator = ((1 - tax) * total_c + (1 - em) * offset) / eta
    numerator += offset * (little_b(-a) + little_b(a)) + coupon * b_sum / q
    denominator = sigma**2 * (gamma + 1) / 2 + alpha * b_sum / m
    return numerator / denominator


def domain(values):
    delta, m, sigma, alpha, hazard = map(iv.mpf, values)
    r = iv.mpf("0.05")
    q = r + hazard
    mu = r - delta - sigma**2 / 2
    b = boundary(delta, m, sigma, alpha, hazard, values[-1] == "0")
    assert b > 0
    p, c = 60 / m, 4 / m
    recovery = alpha * b / m
    cost = 3 + p
    f0 = delta * b + recovery - cost
    if recovery <= p and q * recovery <= c:
        return "monotone", b, None
    if f0 > 0:
        return "negative_continuation", b, f0

    # The maximum over all realizable bond cashflows, independently of margin.
    dmax = maximum(recovery, c / q + (maximum(p, recovery) - c / q) * iv.exp(-q * m))
    if not (cost - dmax > delta * b):
        return "unresolved", b, None
    x = iv.ln((cost - dmax) / (delta * b))
    partitions = 16

    def suppression(upper):
        return iv.exp(-positive(x - abs(mu) * upper)**2 / (2 * sigma**2 * upper))

    def envelope_integral(lower, upper):
        root_term = 2 * iv.sqrt(2 / iv.pi) * (iv.sqrt(upper) - iv.sqrt(lower)) / sigma
        drift_term = 2 * positive(mu) * (upper - lower) / sigma**2
        return iv.exp(-q * lower) * suppression(upper) * (root_term + drift_term)

    bound_u = sum(envelope_integral(j * m / partitions, (j + 1) * m / partitions) for j in range(partitions))
    bound_t = iv.exp(-q * m) * suppression(m) * (iv.sqrt(2 / (iv.pi * m)) / sigma + 2 * positive(mu) / sigma**2)
    lower_slope = cost - dmax - positive(q * recovery - c) * bound_u - positive(recovery - p) * bound_t
    if lower_slope > 0:
        return "single_crossing", b, lower_slope
    return "unresolved", b, lower_slope


def bounds(interval):
    # Widen to adjacent binary64 numbers for human-readable JSON. Decisions above use intervals.
    return [math.nextafter(float(interval.a), -math.inf), math.nextafter(float(interval.b), math.inf)]


def reference_family():
    r, delta, sigma, alpha, m, premium, coupon, tax = map(
        iv.mpf, ("0.08", "0.02", "0.23", "0.60", "1", "0.01", "6.39", "0.27")
    )
    rows = []
    for factor in ("0.72", "1.28"):
        principal = iv.mpf("61.68") * iv.mpf(factor)
        b = boundary(delta, m, sigma, alpha, premium, False, r=r, total_p=principal, total_c=coupon, tax=tax)
        recovery = alpha * b / m
        par_slack = principal / m - recovery
        coupon_slack = coupon / (m * (r + premium)) - recovery
        assert b > 0 and par_slack > 0 and coupon_slack > 0
        rows.append({"principal_multiplier": factor, "principal": bounds(principal), "b": bounds(b),
                     "principal_minus_recovery": bounds(par_slack), "coupon_over_q_minus_recovery": bounds(coupon_slack)})
    return rows


def run():
    rows = []
    counts = {}
    grid = itertools.product(("0.01", "0.03"), ("0.5", "2", "5"), ("0.15", "0.25"),
                             ("0.25", "0.6", "0.95"), ("0", "0.015", "0.2"))
    for values in grid:
        classification, b, margin = domain(values)
        counts[classification] = counts.get(classification, 0) + 1
        rows.append({"payout_maturity_volatility_recovery_premium": values,
                     "boundary_interval": bounds(b), "decision": classification,
                     "decisive_lower_slope_or_positive_boundary_flow": None if margin is None else bounds(margin)})
    assert counts == {"monotone": 72, "single_crossing": 14, "negative_continuation": 22}, counts
    minima = {key: min(row["decisive_lower_slope_or_positive_boundary_flow"][0] for row in rows if row["decision"] == key)
              for key in ("single_crossing", "negative_continuation")}
    return {"mpmath": mpmath.__version__, "precision_decimal_digits": iv.dps, "partitions": 16,
            "normal_series_terms": 64, "reference_7284_family_endpoints": reference_family(), "counts": counts, "minimum_decisive_lower_bounds": minima, "cases": rows}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
