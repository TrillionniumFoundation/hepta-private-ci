"""Outward log-cosh and implicit NDU inverse for the categorical256 M9 parameters."""
from .interval_fixed import (
    BITS, SCALE, Interval, ZERO, ONE, add, sub, mul, div, scale,
    divide_integer, point, rational, sqrt_bounds, RHO, LAMBDA,
)

COSH_TERMS = 80
LOG_TERMS = 128
ROOT_BITS = 160
ROOT_WIDTH_UNITS = 1 << (BITS - ROOT_BITS)
MAX_ROOT_STEPS = 128
WORK = {"h_evaluations": 0, "cosh_series_terms": 0, "log_series_terms": 0,
        "inverse_calls": 0, "inverse_point_calls": 0, "inverse_iterations": 0}

def cosh_point(units):
    if type(units) is not int or abs(units) > 9 * SCALE:
        raise ValueError("fixed abs(x) <= 9 domain required")
    if units == 0:
        return ONE
    x = point(abs(units))
    x2 = mul(x, x)
    term, total = ONE, ONE
    for n in range(1, COSH_TERMS + 1):
        term = divide_integer(mul(term, x2), (2 * n - 1) * (2 * n))
        total = add(total, term)
        WORK["cosh_series_terms"] += 1
    n = COSH_TERMS
    first_tail = divide_integer(mul(term, x2), (2 * n + 1) * (2 * n + 2))
    ratio = divide_integer(x2, (2 * n + 3) * (2 * n + 4))
    tail = div(first_tail, sub(ONE, ratio))
    return Interval(total.lo, total.hi + tail.hi)

def log_cosh_point(units):
    if type(units) is not int or abs(units) > 9 * SCALE:
        raise ValueError("fixed abs(x) <= 9 domain required")
    if units == 0:
        return ZERO
    w = cosh_point(units)
    for _ in range(4):
        w = sqrt_bounds(w)
    if w.lo < SCALE or w.hi > 2 * SCALE:
        raise ValueError("log range reduction failed")
    z = div(sub(w, ONE), add(w, ONE))
    z2 = mul(z, z)
    term, total = z, z
    WORK["log_series_terms"] += 1
    for n in range(1, LOG_TERMS):
        term = mul(term, z2)
        total = add(total, divide_integer(term, 2 * n + 1))
        WORK["log_series_terms"] += 1
    first_tail = mul(term, z2)
    tail = div(divide_integer(first_tail, 2 * LOG_TERMS + 1), sub(ONE, z2))
    log_w = Interval(2 * total.lo, 2 * (total.hi + tail.hi))
    return scale(log_w, 16)

def h_point(units):
    """h(x) = (1+rho)x + lambda*log(cosh(x)); exact frozen binary64 parameters."""
    if type(units) is not int or not -9 * SCALE <= units <= 0:
        raise ValueError("fixed inverse domain [-9,0] required")
    WORK["h_evaluations"] += 1
    if units == 0:
        return ZERO
    return add(mul(add(ONE, RHO), point(units)),
               mul(LAMBDA, log_cosh_point(units)))

def _inverse_point(target_units):
    WORK["inverse_point_calls"] += 1
    if target_units == 0:
        return ZERO
    lo, hi = -9 * SCALE, 0
    slope = Interval(add(ONE, sub(RHO, LAMBDA)).lo, add(ONE, add(RHO, LAMBDA)).hi)
    target = point(target_units)
    for _ in range(MAX_ROOT_STEPS):
        if hi - lo <= ROOT_WIDTH_UNITS:
            return Interval(lo, hi)
        midpoint = (lo + hi) // 2
        residual = sub(target, h_point(midpoint))
        correction = div(residual, slope)
        candidate = add(point(midpoint), correction)
        new_lo, new_hi = max(lo, candidate.lo), min(hi, candidate.hi)
        if new_lo > new_hi:
            raise ArithmeticError("empty inverse enclosure")
        WORK["inverse_iterations"] += 1
        if new_lo == lo and new_hi == hi:
            raise ArithmeticError("inverse width stagnated above declared tolerance")
        lo, hi = new_lo, new_hi
    raise ArithmeticError("fixed inverse iteration cap exhausted")

def inverse(target):
    """Enclose g(target); reject any target not proved inside h([-9,0])."""
    if not isinstance(target, Interval):
        raise TypeError("Interval target required")
    WORK["inverse_calls"] += 1
    left = h_point(-9 * SCALE)
    if target.lo < left.hi or target.hi > 0:
        raise ValueError("entire target interval must lie in the invariant image")
    lower = _inverse_point(target.lo)
    upper = lower if target.lo == target.hi else _inverse_point(target.hi)
    return Interval(lower.lo, upper.hi)
