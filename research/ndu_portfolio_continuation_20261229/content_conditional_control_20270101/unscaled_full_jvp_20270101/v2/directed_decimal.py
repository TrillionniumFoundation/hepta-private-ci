"""Directed Decimal intervals with explicit contexts; no ambient-context arithmetic."""
from dataclasses import dataclass
from decimal import (Decimal as D, Context, ROUND_FLOOR, ROUND_CEILING,
                     ROUND_HALF_EVEN, DecimalException, Underflow)
from fractions import Fraction as F

PRECISION = 96
FLOOR = Context(prec=PRECISION, rounding=ROUND_FLOOR, Emin=-999999, Emax=999999)
CEILING = Context(prec=PRECISION, rounding=ROUND_CEILING, Emin=-999999, Emax=999999)
NEAREST = Context(prec=PRECISION, rounding=ROUND_HALF_EVEN, Emin=-999999, Emax=999999)
for _context in (FLOOR, CEILING, NEAREST):
    _context.traps[Underflow] = True
ZERO, ONE, TWO = D(0), D(1), D(2)


class IntervalBound(ArithmeticError):
    pass


def fraction_decimal(value, context):
    if type(value) is not F:
        value = F(value)
    result = context.divide(D(value.numerator), D(value.denominator))
    if not result.is_finite():
        raise IntervalBound("nonfinite directed Fraction conversion")
    return result


@dataclass(frozen=True)
class I:
    lo: D
    hi: D

    def __post_init__(self):
        if (type(self.lo) is not D or type(self.hi) is not D
                or not self.lo.is_finite() or not self.hi.is_finite()
                or self.lo > self.hi):
            raise IntervalBound("finite ordered Decimal endpoints")

    @classmethod
    def rational(cls, value):
        return cls(fraction_decimal(value, FLOOR), fraction_decimal(value, CEILING))

    @classmethod
    def point(cls, value):
        if type(value) is not D or not value.is_finite():
            raise IntervalBound("finite exact Decimal point")
        return cls(value, value)

    def __neg__(self):
        return I(self.hi.copy_negate(), self.lo.copy_negate())

    def __add__(self, other):
        return I(FLOOR.add(self.lo, other.lo), CEILING.add(self.hi, other.hi))

    def __sub__(self, other):
        return I(FLOOR.subtract(self.lo, other.hi), CEILING.subtract(self.hi, other.lo))

    def __mul__(self, other):
        pairs = [(a, b) for a in (self.lo, self.hi) for b in (other.lo, other.hi)]
        return I(min(FLOOR.multiply(a, b) for a, b in pairs),
                 max(CEILING.multiply(a, b) for a, b in pairs))

    def __truediv__(self, other):
        if other.lo <= ZERO <= other.hi:
            raise IntervalBound("division interval contains zero")
        pairs = [(a, b) for a in (self.lo, self.hi) for b in (other.lo, other.hi)]
        return I(min(FLOOR.divide(a, b) for a, b in pairs),
                 max(CEILING.divide(a, b) for a, b in pairs))

    def intersect(self, other):
        return I(max(self.lo, other.lo), min(self.hi, other.hi))

    def maxabs(self):
        return max(self.lo.copy_abs(), self.hi.copy_abs())

    def json(self):
        return {"lower": str(self.lo), "upper": str(self.hi)}

    def midpoint(self):
        return NEAREST.add(self.lo, NEAREST.divide(NEAREST.subtract(self.hi, self.lo), TWO))


Z, O, T = I.point(ZERO), I.point(ONE), I.point(TWO)
TAIL = I.rational(F(1, 2**4096))


def sqrt_interval(x, work):
    if x.lo < ZERO:
        raise IntervalBound("negative square-root interval")
    lo, hi = x.lo, x.hi
    if x.lo not in (ZERO, ONE):
        work.sqrt_endpoint_evaluations += 1
        lo = FLOOR.next_minus(NEAREST.sqrt(x.lo))
    if x.hi not in (ZERO, ONE):
        work.sqrt_endpoint_evaluations += 1
        hi = CEILING.next_plus(NEAREST.sqrt(x.hi))
    return I(lo, hi)


def log_interval(x, work):
    if x.lo <= ZERO:
        raise IntervalBound("nonpositive logarithm interval")
    lo, hi = ZERO, ZERO
    if x.lo != ONE:
        work.log_endpoint_evaluations += 1
        lo = FLOOR.next_minus(NEAREST.ln(x.lo))
    if x.hi != ONE:
        work.log_endpoint_evaluations += 1
        hi = CEILING.next_plus(NEAREST.ln(x.hi))
    return I(lo, hi)


def exp_nonpositive_interval(x, work):
    if x.hi > ZERO:
        raise IntervalBound("positive exponential argument")
    cutoff = D(-4096)
    if x.hi <= cutoff:
        work.exp_tail_enclosures += 1
        return I(ZERO, TAIL.hi)
    lo, hi = (ZERO if x.lo <= cutoff else ONE), ONE
    if cutoff < x.lo < ZERO:
        work.exp_endpoint_evaluations += 1
        lo = FLOOR.next_minus(NEAREST.exp(x.lo))
    if x.hi != ZERO:
        work.exp_endpoint_evaluations += 1
        hi = min(ONE, CEILING.next_plus(NEAREST.exp(x.hi)))
    return I(max(ZERO, lo), hi)


def log_shift_and_slope(u, log2, work):
    """L=log((1+exp(2u))/2), L'=2exp(2u)/(1+exp(2u)), for u<=0."""
    if u.hi > ZERO:
        raise IntervalBound("root enclosure must be nonpositive")
    if u.lo == ZERO and u.hi == ZERO:
        return Z, O
    e = exp_nonpositive_interval(u*T, work)
    if u.hi <= D(-2048):
        shifted = -log2 + I(ZERO, TAIL.hi)
    else:
        shifted = log_interval((O+e)/T, work)
        square_upper = CEILING.divide(CEILING.multiply(u.lo, u.lo), TWO)
        near_zero = I(u.lo, min(ZERO, CEILING.add(u.hi, square_upper)))
        shifted = shifted.intersect(near_zero)
    slope = (T*e)/(O+e)
    return shifted, slope.intersect(I(ZERO, ONE))
