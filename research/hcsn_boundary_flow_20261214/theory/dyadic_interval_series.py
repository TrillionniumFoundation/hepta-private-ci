"""Small exact-integer directed interval backend for the fixed micro probe.

All endpoints are integer multiples of 2**-384.  Addition is exact;
multiplication/division round their rational extrema outward.  Scalar exp
uses a bounded real Taylor remainder and repeated squaring.  Formal-series
truncation supplies derivative coefficients only, not a function remainder.
The separate Taylor-Lagrange residual argument supplies that remainder.
"""

from fractions import Fraction as F
from math import factorial


BITS = 384
UNIT = 1 << BITS
EXP_DEGREE = 80
EXP_MAX_ABSOLUTE_ARGUMENT = 16
COUNTS = {"scalar_add": 0, "scalar_multiply": 0, "scalar_divide": 0,
          "scalar_exp": 0, "series_add": 0, "series_multiply": 0,
          "series_inverse": 0, "series_exp": 0, "convolution_products": 0}


def reset_counts():
    for name in COUNTS:
        COUNTS[name] = 0


def ceil_div(numerator, denominator):
    if denominator == 0:
        raise ZeroDivisionError("integer interval division by zero")
    return -((-numerator)//denominator)


def fraction(value):
    if isinstance(value, tuple) and len(value) == 2:
        integer, exponent = map(int, value)
        return F(integer << exponent) if exponent >= 0 else F(integer, 1 << (-exponent))
    return F(value)


class ExactDyadic:
    __slots__ = ("integer", "exponent")

    def __init__(self, integer, exponent):
        self.integer, self.exponent = int(integer), int(exponent)

    def man_exp(self):
        return self.integer, self.exponent


class DyadicBall:
    __slots__ = ("lo", "hi")

    def __init__(self, mid=0, rad=None):
        if isinstance(mid, DyadicBall) and rad is None:
            self.lo, self.hi = mid.lo, mid.hi
            return
        midpoint = fraction(mid)
        radius = F(0) if rad is None else fraction(rad)
        if radius < 0:
            raise ValueError("nonnegative radius required")
        left, right = (midpoint-radius)*UNIT, (midpoint+radius)*UNIT
        self.lo = left.numerator//left.denominator
        self.hi = ceil_div(right.numerator, right.denominator)

    @classmethod
    def endpoints(cls, lo, hi):
        if lo > hi:
            raise ValueError("ordered integer endpoints required")
        answer = object.__new__(cls)
        answer.lo, answer.hi = int(lo), int(hi)
        return answer

    def is_finite(self):
        return True  # Every represented endpoint is a finite Python integer.

    def is_exact(self):
        return self.lo == self.hi

    def man_exp(self):
        if not self.is_exact():
            raise ValueError("exact point required")
        return self.lo, -BITS

    def mid(self):
        return ExactDyadic(self.lo+self.hi, -BITS-1)

    def lower(self):
        return ExactDyadic(self.lo, -BITS)

    def upper(self):
        return ExactDyadic(self.hi, -BITS)

    def abs_upper(self):
        return ExactDyadic(max(abs(self.lo), abs(self.hi)), -BITS)

    def __neg__(self):
        return self.endpoints(-self.hi, -self.lo)

    def __add__(self, other):
        if isinstance(other, DyadicSeries):
            return NotImplemented
        other = other if isinstance(other, DyadicBall) else DyadicBall(other)
        COUNTS["scalar_add"] += 1
        return self.endpoints(self.lo+other.lo, self.hi+other.hi)

    __radd__ = __add__

    def __sub__(self, other):
        if isinstance(other, DyadicSeries):
            return NotImplemented
        return self+(-other if isinstance(other, DyadicBall) else -DyadicBall(other))

    def __rsub__(self, other):
        return DyadicBall(other)-self

    def __mul__(self, other):
        if isinstance(other, DyadicSeries):
            return NotImplemented
        COUNTS["scalar_multiply"] += 1
        if isinstance(other, int):
            a, b = self.lo*other, self.hi*other
            return self.endpoints(min(a, b), max(a, b))
        other = other if isinstance(other, DyadicBall) else DyadicBall(other)
        lo, hi = product_bounds(self, other)
        return self.endpoints(lo//UNIT, ceil_div(hi, UNIT))

    __rmul__ = __mul__

    def __truediv__(self, other):
        if isinstance(other, DyadicSeries):
            return NotImplemented
        COUNTS["scalar_divide"] += 1
        if isinstance(other, int):
            if other == 0:
                raise ZeroDivisionError("scalar integer divisor is zero")
            if other < 0:
                return (-self)/(-other)
            return self.endpoints(self.lo//other, ceil_div(self.hi, other))
        other = other if isinstance(other, DyadicBall) else DyadicBall(other)
        return self*other.inv()

    def __rtruediv__(self, other):
        return DyadicBall(other)/self

    def inv(self):
        if self.lo <= 0 <= self.hi:
            raise ZeroDivisionError("interval reciprocal contains zero")
        return self.endpoints((UNIT*UNIT)//self.hi, ceil_div(UNIT*UNIT, self.lo))

    def exp(self):
        COUNTS["scalar_exp"] += 1
        if max(abs(self.lo), abs(self.hi)) > EXP_MAX_ABSOLUTE_ARGUMENT*UNIT:
            raise ValueError("fixed exp argument contract exceeded")
        # At |u|<=1/8, the omitted tail after degree80 is at most
        # (8/7)*(1/8)^81/81! < 2^-384. The exact integer comparison is a
        # check of this fixed analytical inequality, not a numerical fit.
        if not UNIT < 7*(8**80)*factorial(81):
            raise ArithmeticError("declared scalar exp tail inequality failed")
        shift, reduced = 0, self
        while max(abs(reduced.lo), abs(reduced.hi)) > UNIT//8:
            shift += 1
            reduced = self/(1 << shift)
        term = total = DyadicBall(1)
        for k in range(1, EXP_DEGREE+1):
            term = (term*reduced)/k
            total = total+term
        total = self.endpoints(total.lo-1, total.hi+1)
        for _ in range(shift):
            total = total*total
        return total


def product_bounds(left, right):
    """Exact extrema in units 2^-768 before directed rounding."""
    if left.lo == left.hi and right.lo == right.hi:
        product = left.lo*right.lo
        return product, product
    values = (left.lo*right.lo, left.lo*right.hi, left.hi*right.lo, left.hi*right.hi)
    return min(values), max(values)


def convolution(left, right, k, *, start=0, derivative_weights=False, divide=1):
    """Accumulate exact product endpoints, then round the whole sum once."""
    lower_sum = upper_sum = 0
    for j in range(start, k+1):
        a, b = left[j], right[k-j]
        if (a.lo == a.hi == 0) or (b.lo == b.hi == 0):
            continue
        low, high = product_bounds(a, b)
        factor = j if derivative_weights else 1
        lower_sum += factor*low
        upper_sum += factor*high
        COUNTS["convolution_products"] += 1
    denominator = UNIT*divide
    return DyadicBall.endpoints(lower_sum//denominator, ceil_div(upper_sum, denominator))


class DyadicSeries:
    __slots__ = ("values", "prec")

    def __init__(self, val=None, prec=None):
        if prec is None or not isinstance(prec, int) or prec < 1:
            raise ValueError("explicit positive series order required")
        raw = [] if val is None else list(val)
        self.prec = prec
        self.values = tuple((v if isinstance(v, DyadicBall) else DyadicBall(v))
                            for v in raw[:prec])+tuple(DyadicBall(0) for _ in range(max(0, prec-len(raw))))

    @classmethod
    def made(cls, values):
        answer = object.__new__(cls)
        answer.values, answer.prec = tuple(values), len(values)
        return answer

    def coeffs(self):
        return list(self.values)

    def __neg__(self):
        return self.made([-v for v in self.values])

    def __add__(self, other):
        COUNTS["series_add"] += 1
        if isinstance(other, DyadicSeries):
            order = min(self.prec, other.prec)
            return self.made([self.values[k]+other.values[k] for k in range(order)])
        return self.made([self.values[0]+other]+list(self.values[1:]))

    __radd__ = __add__

    def __sub__(self, other):
        return self+(-other if isinstance(other, (DyadicSeries, DyadicBall)) else -DyadicBall(other))

    def __rsub__(self, other):
        return (-self)+other

    def __mul__(self, other):
        COUNTS["series_multiply"] += 1
        if isinstance(other, DyadicSeries):
            order = min(self.prec, other.prec)
            return self.made([convolution(self.values, other.values, k) for k in range(order)])
        return self.made([value*other for value in self.values])

    __rmul__ = __mul__

    def __truediv__(self, other):
        if isinstance(other, DyadicSeries):
            return self*other.inv()
        return self.made([value/other for value in self.values])

    def __rtruediv__(self, other):
        return self.inv()*other

    def inv(self):
        COUNTS["series_inverse"] += 1
        leading = self.values[0].inv()
        values = [leading]
        for k in range(1, self.prec):
            # Only indices1..k of the input and0..k-1 of its inverse occur.
            remainder = convolution(self.values, values, k, start=1)
            values.append(-leading*remainder)
        return self.made(values)

    def exp(self):
        COUNTS["series_exp"] += 1
        values = [self.values[0].exp()]
        for k in range(1, self.prec):
            values.append(convolution(self.values, values, k, start=1,
                                      derivative_weights=True, divide=k))
        return self.made(values)
