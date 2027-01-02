"""Directed Decimal intervals for the five-probability scalar inverse."""
from dataclasses import dataclass
from decimal import Decimal, localcontext, ROUND_FLOOR, ROUND_CEILING

PRECISION = 80


@dataclass(frozen=True)
class Interval:
    lo: Decimal
    hi: Decimal

    def __post_init__(self):
        if not self.lo.is_finite() or not self.hi.is_finite() or self.lo > self.hi:
            raise ValueError("invalid finite interval")

    @classmethod
    def point(cls, value):
        d = value if isinstance(value, Decimal) else Decimal(str(value))
        return cls(d, d)

    def __add__(self, other):
        with localcontext() as c:
            c.prec = PRECISION
            c.rounding = ROUND_FLOOR
            lo = self.lo + other.lo
            c.rounding = ROUND_CEILING
            hi = self.hi + other.hi
        return Interval(lo, hi)

    def __neg__(self):
        return Interval(self.hi.copy_negate(), self.lo.copy_negate())

    def __sub__(self, other):
        return self + (-other)

    def __mul__(self, other):
        pairs = [(a, b) for a in (self.lo, self.hi) for b in (other.lo, other.hi)]
        with localcontext() as c:
            c.prec = PRECISION
            c.rounding = ROUND_FLOOR
            lo = min(a*b for a, b in pairs)
            c.rounding = ROUND_CEILING
            hi = max(a*b for a, b in pairs)
        return Interval(lo, hi)

    def __truediv__(self, other):
        if other.lo <= 0 <= other.hi:
            raise ValueError("division by an interval containing zero")
        pairs = [(a, b) for a in (self.lo, self.hi) for b in (other.lo, other.hi)]
        with localcontext() as c:
            c.prec = PRECISION
            c.rounding = ROUND_FLOOR
            lo = min(a/b for a, b in pairs)
            c.rounding = ROUND_CEILING
            hi = max(a/b for a, b in pairs)
        return Interval(lo, hi)

    def ln(self):
        if self.lo <= 0:
            raise ValueError("log interval must be positive")
        # Decimal.ln is correctly rounded HALF_EVEN; expand by one Decimal ulp.
        with localcontext() as c:
            c.prec = PRECISION
            lo = self.lo.ln().next_minus(c)
            hi = self.hi.ln().next_plus(c)
        return Interval(lo, hi)

    def exp(self):
        with localcontext() as c:
            c.prec = PRECISION
            lo = self.lo.exp().next_minus(c)
            hi = self.hi.exp().next_plus(c)
        return Interval(lo, hi)

    def intersect(self, lo, hi):
        return Interval(max(self.lo, Decimal(str(lo))), min(self.hi, Decimal(str(hi))))

    def record(self):
        return {"lower": str(self.lo), "upper": str(self.hi)}


def cosine_point(value):
    """Enclose cos(value) for exact Decimal |value| <= 1.5 by alternating series."""
    if abs(value) > Decimal("1.5"):
        raise ValueError("cosine interval is outside the frozen domain")
    x = Interval.point(value)
    minus_square = -(x*x)
    term = total = Interval.point(1)
    for k in range(1, 40):
        term = term*minus_square/Interval.point((2*k-1)*(2*k))
        total = total+term
    omitted = term*minus_square/Interval.point(79*80)
    radius = max(omitted.lo.copy_abs(), omitted.hi.copy_abs())
    return total+Interval(radius.copy_negate(), radius)
