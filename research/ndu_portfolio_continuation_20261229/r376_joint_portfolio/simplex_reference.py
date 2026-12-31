"""SOURCE_ONLY finite rational reference for a fixed-law monotone NDU envelope.

No model, learned law, or libm evaluation. Output uses one shared quadratic
field and rational bounds. This module is not an execution receipt.
"""
from fractions import Fraction as Q
from math import isqrt
import re

MAX_SUPPORT = 256
MAX_BITS = 16384
MAX_PRECISION = 512
_LITERAL = re.compile(r"-?(?:0|[1-9][0-9]*)(?:/[1-9][0-9]*)?\Z")


def bounded(x):
    x = Q(x)
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > MAX_BITS:
        raise ValueError("rational bit budget exceeded")
    return x


def rational(x):
    if isinstance(x, bool) or isinstance(x, float):
        raise ValueError("bool and float are not exact rational inputs")
    if isinstance(x, (int, Q)):
        return bounded(x)
    if isinstance(x, str) and _LITERAL.fullmatch(x):
        return bounded(Q(x))
    raise ValueError("expected integer or integer/fraction string")


def encoded(x):
    x = Q(x)
    return str(x.numerator) if x.denominator == 1 else str(x.numerator) + "/" + str(x.denominator)


def sqrt_interval(h, bits):
    h = bounded(h)
    if h < 0 or isinstance(bits, bool) or not isinstance(bits, int) or not 1 <= bits <= MAX_PRECISION:
        raise ValueError("invalid radical or precision")
    scale = 1 << bits
    n = h.numerator << (2 * bits)
    j = isqrt(n // h.denominator)
    lo = Q(j, scale)
    exact = j * j * h.denominator == n
    hi = lo if exact else Q(j + 1, scale)
    return lo, hi


def sign_quad(a, b, h):
    """Exact sign of a+b*sqrt(h), with h>=0; no radical approximation."""
    a, b, h = bounded(a), bounded(b), bounded(h)
    if h < 0:
        raise ValueError("negative radical")
    if b == 0 or h == 0:
        return (a > 0) - (a < 0)
    if a == 0:
        return (b > 0) - (b < 0)
    if (a > 0) == (b > 0):
        return (a > 0) - (a < 0)
    difference = bounded(a * a - b * b * h)
    if difference == 0:
        return 0
    return ((a > 0) - (a < 0)) * ((difference > 0) - (difference < 0))


def interval_quad(a, b, radical_interval):
    lo, hi = radical_interval
    ends = (bounded(a + b * lo), bounded(a + b * hi))
    return min(ends), max(ends)


def _bound_record(bounds):
    return [encoded(bounds[0]), encoded(bounds[1])]


def _quad_record(a, b, root_bounds):
    return {"constant": encoded(a), "root_coefficient": encoded(b),
            "interval": _bound_record(interval_quad(a, b, root_bounds))}


def _compare_root(mu, radius_squared, x):
    return sign_quad(mu - x, Q(1), radius_squared)


def solve(p_input, y_input, beta_input, delta_input, bits=112):
    """Grouped finite prefix scan plus one isqrt, with no root iteration."""
    if not isinstance(p_input, (list, tuple)) or not isinstance(y_input, (list, tuple)):
        raise ValueError("p and y must be finite lists")
    if len(p_input) != len(y_input) or not 1 <= len(p_input) <= MAX_SUPPORT:
        raise ValueError("invalid support length")
    p = [rational(x) for x in p_input]
    y = [rational(x) for x in y_input]
    beta, delta = rational(beta_input), rational(delta_input)
    if beta < 0 or delta <= 0 or any(x < 0 for x in p) or sum(p, Q(0)) != 1:
        raise ValueError("invalid probability/profile")
    if isinstance(bits, bool) or not isinstance(bits, int) or not 1 <= bits <= MAX_PRECISION:
        raise ValueError("invalid precision")
    positive = [i for i in range(len(p)) if p[i] > 0]
    mu = bounded(sum((p[i] * y[i] for i in positive), Q(0)))
    variance = bounded(sum((p[i] * (y[i] - mu) ** 2 for i in positive), Q(0)))
    psi_squared = bounded(1 + variance / delta)
    free_nonnegative = all(
        beta * (y[i] - mu) <= 0 or bounded(beta * beta * (y[i] - mu) ** 2) <= psi_squared
        for i in positive
    )
    common = {"schema": "fixed-law-monotone-ndu-exact-v1",
              "p": [encoded(x) for x in p], "y": [encoded(x) for x in y],
              "beta": encoded(beta), "delta": encoded(delta), "bits": bits,
              "mean": encoded(mu), "variance": encoded(variance),
              "zero_nominal_indices": [i for i in range(len(p)) if p[i] == 0],
              "original_free_probability_nonnegative": free_nonnegative,
              "equal_to_original_by_theorem": free_nonnegative,
              "root_bisections": 0, "model_calls": 0}
    if beta == 0:
        root_bounds = (Q(0), Q(0))
        common.update({"branch": "zero-beta", "active_indices": positive,
                       "prefixes_examined": 0, "isqrt_calls": 0,
                       "radical_squared": "0", "radical_interval": ["0", "0"],
                       "q": [_quad_record(x, Q(0), root_bounds) for x in p],
                       "value": _quad_record(mu, Q(0), root_bounds),
                       "threshold": None, "chi_squared": "0",
                       "norm_slack": "0", "norm_strictly_interior": False})
        return common
    groups = {}
    for i in positive:
        groups.setdefault(y[i], []).append(i)
    levels = sorted(groups)
    k = bounded(1 + beta * beta * delta)
    active, P, M1, M2 = [], Q(0), Q(0), Q(0)
    chosen = None
    examined = 0
    for group_index, level in enumerate(levels):
        for i in groups[level]:
            active.append(i)
            P = bounded(P + p[i])
            M1 = bounded(M1 + p[i] * y[i])
            M2 = bounded(M2 + p[i] * y[i] * y[i])
        examined += 1
        if k * P <= 1:
            continue
        mu_active = bounded(M1 / P)
        D = bounded(M2 - M1 * M1 / P)
        if D < 0:
            raise ArithmeticError("negative exact centered moment")
        radius_squared = bounded((D + delta) / (P * (k * P - 1)))
        if _compare_root(mu_active, radius_squared, level) <= 0:
            continue
        next_level = levels[group_index + 1] if group_index + 1 < len(levels) else None
        if next_level is not None and _compare_root(mu_active, radius_squared, next_level) > 0:
            continue
        chosen = (list(active), P, mu_active, D, next_level)
        break
    if chosen is None:
        raise ArithmeticError("finite positive-support root not located")
    active, P, mu_active, D, next_level = chosen
    active_set = set(active)
    h = bounded((k * P - 1) / (P * (D + delta)))
    if not 0 < h <= beta * beta:
        raise ArithmeticError("invalid strict interior scale")
    root_bounds = sqrt_interval(h, bits)
    qa, qb = [], []
    for i in range(len(p)):
        a = bounded(p[i] / P) if i in active_set else Q(0)
        b = bounded(p[i] * (mu_active - y[i])) if i in active_set else Q(0)
        if sign_quad(a, b, h) < 0:
            raise ArithmeticError("negative exact optimal probability")
        qa.append(a)
        qb.append(b)
    if sum(qa, Q(0)) != 1 or sum(qb, Q(0)) != 0:
        raise ArithmeticError("exact probability normalization failed")
    chi = bounded(1 / P - 1 + h * D)
    slack = bounded(beta * beta * delta - chi)
    if chi != delta * (beta * beta - h) or chi < 0 or slack != delta * h or slack <= 0:
        raise ArithmeticError("strict ball relation failed")
    value_a, value_b = bounded(mu_active + beta * delta), bounded(-(D + delta))
    threshold_a, threshold_b = mu_active, bounded(1 / (P * h))
    q_records = [_quad_record(a, b, root_bounds) for a, b in zip(qa, qb)]
    common.update({"branch": "positive-beta", "active_indices": sorted(active),
                   "active_mass": encoded(P), "active_mean": encoded(mu_active),
                   "active_centered_mass_moment": encoded(D),
                   "next_inactive_value": None if next_level is None else encoded(next_level),
                   "prefixes_examined": examined, "isqrt_calls": 1,
                   "radical_squared": encoded(h),
                   "radical_interval": _bound_record(root_bounds),
                   "q": q_records, "value": _quad_record(value_a, value_b, root_bounds),
                   "threshold": _quad_record(threshold_a, threshold_b, root_bounds),
                   "chi_squared": encoded(chi), "norm_slack": encoded(slack),
                   "norm_strictly_interior": True})
    return common


def linear_h_interval(value_interval, cost, reward, delta, rho):
    """Optional lambda=0 inverse only; no unsupported logcosh claim."""
    lo, hi = [rational(x) for x in value_interval]
    cost, reward, delta, rho = map(rational, (cost, reward, delta, rho))
    if lo > hi or cost < 0 or reward > 0 or delta <= 0 or rho <= 0:
        raise ValueError("linear-H boxed continuation contract violated")
    slope = bounded(1 + delta * rho)
    return [encoded(bounded((lo - cost + delta * reward) / slope)),
            encoded(bounded((hi - cost + delta * reward) / slope))]
