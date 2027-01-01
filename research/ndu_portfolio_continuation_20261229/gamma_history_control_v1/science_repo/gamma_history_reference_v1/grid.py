"""Independent P512 directed arithmetic, with finite raw integer bounds."""
from dataclasses import dataclass
from fractions import Fraction
from math import isqrt
from .guard import integer

BITS = 512
SCALE = 1 << BITS


def ceiling(numerator, denominator):
    if denominator <= 0:
        raise ValueError("positive divisor")
    return -((-numerator) // denominator)


@dataclass(frozen=True)
class Interval512:
    lo: int
    hi: int

    def __post_init__(self):
        integer(self.lo)
        integer(self.hi)
        if not -16 * SCALE < self.lo <= self.hi < 16 * SCALE:
            raise ValueError("reference intermediate interval bound")


class Grid:
    def __init__(self, meter):
        self.meter = meter

    def begin(self, name, units=1):
        self.meter.tick("P512." + name, units)

    def end(self, lo, hi):
        result = Interval512(lo, hi)
        self.meter.work.check()
        return result

    def point(self, units):
        self.begin("point")
        return self.end(units, units)

    def exact(self, value):
        self.begin("exact")
        if (type(value) is not Fraction or value.numerator.bit_length() > 512
                or value.denominator.bit_length() > 512):
            raise ValueError("bounded exact reference fraction")
        raw = integer(value.numerator * SCALE, 1024)
        return self.end(raw // value.denominator, ceiling(raw, value.denominator))

    def add(self, a, b):
        self.begin("add")
        return self.end(a.lo + b.lo, a.hi + b.hi)

    def sub(self, a, b):
        self.begin("sub")
        return self.end(a.lo - b.hi, a.hi - b.lo)

    def mul(self, a, b):
        self.begin("mul")
        values = tuple(integer(x * y, 1032) for x in (a.lo, a.hi) for y in (b.lo, b.hi))
        return self.end(min(values) // SCALE, ceiling(max(values), SCALE))

    def divide(self, a, b):
        self.begin("divide")
        if b.lo <= 0:
            raise ValueError("positive interval divisor")
        corners = tuple((integer(x * SCALE, 1032), y)
                        for x in (a.lo, a.hi) for y in (b.lo, b.hi))
        return self.end(min(n // d for n, d in corners),
                        max(ceiling(n, d) for n, d in corners))

    def divide_integer(self, a, denominator):
        self.begin("divide_integer")
        integer(denominator, 32)
        if denominator <= 0:
            raise ValueError("positive finite series denominator")
        return self.end(a.lo // denominator, ceiling(a.hi, denominator))

    def square(self, a):
        self.begin("square")
        products = (integer(a.lo * a.lo, 1032), integer(a.hi * a.hi, 1032))
        lower = 0 if a.lo <= 0 <= a.hi else min(products)
        return self.end(lower // SCALE, ceiling(max(products), SCALE))

    def sqrt(self, a):
        self.begin("integer_isqrt", 2)
        if a.lo < 0:
            raise ValueError("nonnegative radicand")
        lo_raw, hi_raw = integer(a.lo * SCALE, 1032), integer(a.hi * SCALE, 1032)
        lo, hi = isqrt(lo_raw), isqrt(hi_raw)
        hi += int(hi * hi < hi_raw)
        if not lo * lo <= lo_raw < (lo + 1) ** 2:
            raise ArithmeticError("lower integer square-root check")
        if (hi_raw == 0 and hi != 0) or (hi_raw > 0 and not (hi - 1) ** 2 < hi_raw <= hi * hi):
            raise ArithmeticError("upper integer square-root check")
        return self.end(lo, hi)

    def intersect(self, a, lo, hi):
        self.begin("intersect")
        return self.end(max(a.lo, lo), min(a.hi, hi))
