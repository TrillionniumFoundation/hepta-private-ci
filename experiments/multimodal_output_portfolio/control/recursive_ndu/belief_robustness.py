#!/usr/bin/env python3
"""Finite conditional entropic utility under a total-variation belief set.

These are mathematical finite-support references. Floating-point evaluations
are not outward-rounded certificates, and a calibrated TV radius is an input.
"""
import math


def _distribution(probability):
    p = tuple(float(x) for x in probability)
    if not p or len(p) > 4096 or any(not math.isfinite(x) or x < 0 for x in p):
        raise ValueError("invalid finite probability support")
    total = math.fsum(p)
    if abs(total - 1.0) > 2e-12:
        raise ValueError("probability mass must equal one")
    return tuple(x / total for x in p)


def _problem(values, probability, eta):
    p = _distribution(probability)
    u = tuple(float(x) for x in values)
    eta = float(eta)
    if len(u) != len(p) or any(not math.isfinite(x) for x in u):
        raise ValueError("invalid utility support")
    if not math.isfinite(eta) or eta < 0:
        raise ValueError("eta must be finite and nonnegative")
    return u, p, eta


def certainty_equivalent(values, probability, eta):
    u, p, eta = _problem(values, probability, eta)
    if eta == 0:
        return math.fsum(x * weight for x, weight in zip(u, p))
    positive = [(x, weight) for x, weight in zip(u, p) if weight > 0]
    anchor = min(x for x, weight in positive)
    spread = max(x for x, weight in positive) - anchor
    scaled = eta * spread
    if not math.isfinite(scaled):
        raise ValueError("scaled utility spread is outside this numeric profile")
    if scaled <= .5:
        difference = math.fsum(weight * math.expm1(-eta * (x - anchor))
                               for x, weight in positive)
        return anchor - math.log1p(difference) / eta
    logs = [math.log(weight) - eta * (x - anchor) for x, weight in positive]
    top = max(logs)
    moment_log = top + math.log(math.fsum(math.exp(x - top) for x in logs))
    return anchor - moment_log / eta


def tv_distance(p, q):
    p, q = _distribution(p), _distribution(q)
    if len(p) != len(q):
        raise ValueError("different support")
    return .5 * math.fsum(abs(a - b) for a, b in zip(p, q))


def sensitivity_bound(spread, eta, radius):
    """Uniform CE error bound from known population spread and actual TV radius."""
    spread, eta, radius = float(spread), float(eta), float(radius)
    if any(not math.isfinite(x) for x in (spread, eta, radius)):
        raise ValueError("nonfinite bound input")
    if spread < 0 or eta < 0 or not 0 <= radius <= 1:
        raise ValueError("invalid spread, eta or radius")
    if radius == 0 or spread == 0:
        return 0.0
    if eta == 0:
        return spread * radius
    scaled = eta * spread
    if not math.isfinite(scaled):
        raise ValueError("scaled spread outside numeric profile")
    if scaled <= 50:
        result = math.log1p(radius * math.expm1(scaled)) / eta
    elif radius == 1:
        result = spread
    else:
        a, b = math.log1p(-radius), math.log(radius) + scaled
        top = max(a, b)
        result = (top + math.log(math.exp(a-top) + math.exp(b-top))) / eta
    return min(spread, result)


def extremal_belief(values, probability, radius, minimize_utility=True):
    """Greedy transport solving a simplex/TV linear-moment problem.

For eta>0, CE is decreasing in E exp(-eta U), and exp(-eta U) is
decreasing in U. Thus the same sorted transport is optimal for every eta>=0.
The amount moved is at most radius; unused radius is legal.
"""
    u, p, _ = _problem(values, probability, 0)
    radius = float(radius)
    if not math.isfinite(radius) or not 0 <= radius <= 1:
        raise ValueError("TV radius must lie in [0,1]")
    order = sorted(range(len(u)), key=lambda i: (u[i], i),
                   reverse=not minimize_utility)
    q = list(p)
    left, right, remaining = 0, len(u)-1, radius
    transferred = 0.0
    while left < right and remaining > 0:
        receiver, donor = order[left], order[right]
        if u[receiver] == u[donor]:
            break
        if q[receiver] >= 1.0:
            left += 1
            continue
        if q[donor] <= 0.0:
            right -= 1
            continue
        amount = min(remaining, q[donor], 1.0-q[receiver])
        q[receiver] += amount
        q[donor] -= amount
        remaining -= amount
        transferred += amount
        if q[donor] == 0:
            right -= 1
        if q[receiver] == 1:
            left += 1
    return tuple(q), transferred


def robust_interval(values, probability, eta, radius):
    u, p, eta = _problem(values, probability, eta)
    worst, moved_low = extremal_belief(u, p, radius, True)
    best, moved_high = extremal_belief(u, p, radius, False)
    return {
        "lower": certainty_equivalent(u, worst, eta),
        "nominal": certainty_equivalent(u, p, eta),
        "upper": certainty_equivalent(u, best, eta),
        "worst_belief": list(worst),
        "best_belief": list(best),
        "worst_tv": tv_distance(p, worst),
        "best_tv": tv_distance(p, best),
        "mass_moved_lower": moved_low,
        "mass_moved_upper": moved_high,
        "known_spread_bound": sensitivity_bound(max(u)-min(u), eta, radius),
    }
