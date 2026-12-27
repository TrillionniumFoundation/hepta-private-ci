"""Rational interval algebra for a declared real-expression reverse graph.

Source-only design. This is neither an IEEE derivative nor a new transcendental
implementation. Transcendentals come from the separately pinned strict module.
"""
from fractions import Fraction as F
from dependencies.action_ce_intervals import Interval

MAX_BITS = 32768
ROUND_BITS = 192


def rational(x):
    if type(x) is not F:
        raise TypeError("Exact Fraction required; floats are not implicit inputs")
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > MAX_BITS:
        raise ValueError("Fixed rational bit limit")
    return x


def box(x):
    if type(x) is F:
        return Interval(rational(x), x)
    if type(x) is not Interval:
        raise TypeError("Fraction or exact Interval required")
    rational(x.lo); rational(x.hi)
    return x


def interval(lo, hi):
    lo, hi = rational(lo), rational(hi)
    if lo > hi:
        raise ValueError("Reversed exact interval")
    if lo == hi:
        return Interval(lo, hi)
    # Fixed outward reduction controls denominator growth in a recursive VJP.
    # Exact points remain exact. No endpoint is rounded toward the interior.
    scale = 1 << ROUND_BITS
    lower, upper = lo*scale, hi*scale
    return Interval(F(lower.numerator // lower.denominator, scale),
                    F(-((-upper.numerator) // upper.denominator), scale))


def add(a, b):
    a, b = box(a), box(b)
    return interval(a.lo + b.lo, a.hi + b.hi)


def neg(a):
    a = box(a)
    return interval(-a.hi, -a.lo)


def sub(a, b):
    return add(a, neg(b))


def mul(a, b):
    a, b = box(a), box(b)
    corners = (a.lo*b.lo, a.lo*b.hi, a.hi*b.lo, a.hi*b.hi)
    return interval(min(corners), max(corners))


def reciprocal(a):
    a = box(a)
    if a.lo <= 0 <= a.hi:
        raise ValueError("Division interval contains zero")
    return interval(1/a.hi, 1/a.lo)


def div(a, b):
    return mul(a, reciprocal(b))


def square(a):
    a = box(a)
    return interval(F() if a.lo <= 0 <= a.hi else min(a.lo*a.lo, a.hi*a.hi),
                    max(a.lo*a.lo, a.hi*a.hi))


def cube(a):
    a = box(a)
    return interval(a.lo**3, a.hi**3)


def intersect(a, b):
    """Caller supplies an independently proved range, never a desired sign."""
    a, b = box(a), box(b)
    return interval(max(a.lo, b.lo), min(a.hi, b.hi))


def total(values):
    result = box(F())
    for value in values:
        result = add(result, value)
    return result


def exact_tuple(values, n, label):
    if type(values) is not tuple or len(values) != n:
        raise ValueError(label + " exact tuple shape")
    return tuple(rational(x) for x in values)


def project(value):
    """Explicit typed JSON projection; a tuple is not silently a JSON list."""
    if type(value) is F:
        return {"fraction": [str(value.numerator), str(value.denominator)]}
    if type(value) is Interval:
        return {"interval": [project(value.lo), project(value.hi)]}
    if type(value) is tuple:
        return {"tuple": [project(x) for x in value]}
    if type(value) is list:
        return {"list": [project(x) for x in value]}
    if type(value) is dict:
        if any(type(k) is not str for k in value):
            raise TypeError("String-key maps only in the pure return ABI")
        return {k: project(v) for k, v in value.items()}
    if value is None or type(value) in (bool, int, str):
        return value
    raise TypeError("Unknown object in full-retention projection")
