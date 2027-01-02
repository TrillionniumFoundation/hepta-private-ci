"""Directed Decimal intervals for finite first-passage probabilities.

Physical inputs remain exact rationals. Transcendental enclosures use
correctly rounded Decimal exp/sqrt with adjacent representable endpoints,
Machin's formula, and signed analytic remainders for erf/erfc.
"""

from decimal import Context, Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN
from fractions import Fraction
from functools import lru_cache
import math


def rational(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, Fraction, Decimal)):
        raise ValueError("finite numeric scalar required")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("finite numeric scalar required")
    if isinstance(value, Decimal) and not value.is_finite():
        raise ValueError("finite numeric scalar required")
    result = Fraction(value)
    if max(result.numerator.bit_length(), result.denominator.bit_length()) > 4096:
        raise ValueError("input rational exceeds the 4096-bit budget")
    return result


class Outward:
    """Explicit interval algebra that never changes the global context."""

    def __init__(self, precision=100):
        if type(precision) is not int or not 80 <= precision <= 200:
            raise ValueError("precision must be in [80, 200]")
        self.precision = precision
        self.down = Context(prec=precision, rounding=ROUND_FLOOR)
        self.up = Context(prec=precision, rounding=ROUND_CEILING)
        self.near = Context(prec=precision, rounding=ROUND_HALF_EVEN)
        self.zero, self.one = (Decimal(0), Decimal(0)), (Decimal(1), Decimal(1))
        self.tolerance = Decimal(f"1e-{precision-35}")
        self.pi = self._pi()
        self.sqrt_pi = self.sqrt(self.pi)
        self.passage_calls = 0
        self.series_terms = 0

    def point(self, value):
        f = rational(value)
        a, b = Decimal(f.numerator), Decimal(f.denominator)
        return self.down.divide(a, b), self.up.divide(a, b)

    def add(self, a, b):
        return self.down.add(a[0], b[0]), self.up.add(a[1], b[1])

    def neg(self, a):
        return a[1].copy_negate(), a[0].copy_negate()

    def sub(self, a, b):
        return self.add(a, self.neg(b))

    def mul(self, a, b):
        return (min(self.down.multiply(x, y) for x in a for y in b),
                max(self.up.multiply(x, y) for x in a for y in b))

    def div(self, a, b):
        if b[0] <= 0 <= b[1]:
            raise ArithmeticError("interval division contains zero")
        return (min(self.down.divide(x, y) for x in a for y in b),
                max(self.up.divide(x, y) for x in a for y in b))

    def sqrt(self, a):
        if a[0] < 0:
            raise ArithmeticError("negative square-root argument")
        lo, hi = self.near.sqrt(a[0]), self.near.sqrt(a[1])
        return max(Decimal(0), self.down.next_minus(lo)), self.up.next_plus(hi)

    def exp(self, a):
        if a[0] < -20000 or a[1] > 512:
            raise ValueError("exponential argument exceeds the admitted range")
        lo, hi = self.near.exp(a[0]), self.near.exp(a[1])
        return max(Decimal(0), self.down.next_minus(lo)), self.up.next_plus(hi)

    def probability(self, a):
        lo, hi = max(Decimal(0), a[0]), min(Decimal(1), a[1])
        if lo > hi:
            raise ArithmeticError("probability enclosure is empty")
        return lo, hi

    def _pi(self):
        def atan_inverse(q):
            total, term = Fraction(0), Fraction(1, q)
            for k in range(2048):
                total += term / (2*k+1)
                next_term = -term / (q*q)
                remainder = next_term / (2*k+3)
                if abs(remainder) < Fraction(1, 10**(self.precision+10)):
                    lo, hi = sorted((total, total+remainder))
                    return self.point(lo)[0], self.point(hi)[1]
                term = next_term
            raise ArithmeticError("Machin series exhausted its work budget")
        return self.sub(self.mul(self.point(16), atan_inverse(5)),
                        self.mul(self.point(4), atan_inverse(239)))

    @lru_cache(maxsize=4096)
    def erfcx_positive(self, x):
        """Scaled erfc for x>=8, with a signed integration-by-parts tail."""
        if not Decimal(8) <= x <= Decimal(64):
            raise ValueError("scaled-tail argument must be in [8, 64]")
        xx = (x, x)
        denominator = self.mul(self.point(2), self.mul(xx, xx))
        total, term = self.one, self.one
        previous_size = Decimal(1)
        for n in range(1024):
            following = self.neg(self.div(self.mul(term, self.point(2*n+1)), denominator))
            magnitude = max(following[0].copy_abs(), following[1].copy_abs())
            self.series_terms += 1
            if magnitude <= self.tolerance or magnitude >= previous_size:
                error = ((following[0], Decimal(0)) if n % 2 == 0
                         else (Decimal(0), following[1]))
                return self.div(self.add(total, error), self.mul(xx, self.sqrt_pi))
            total, term, previous_size = self.add(total, following), following, magnitude
        raise ArithmeticError("scaled erfc exhausted its work budget")

    @lru_cache(maxsize=4096)
    def erfc_point(self, x):
        if x.copy_abs() > 64:
            raise ValueError("erfc argument exceeds [-64, 64]")
        if x < 0:
            return self.sub(self.point(2), self.erfc_point(x.copy_negate()))
        if x == 0:
            return self.one
        xx = (x, x)
        if x >= 8:
            return self.mul(self.exp(self.neg(self.mul(xx, xx))), self.erfcx_positive(x))
        square = self.mul(xx, xx)
        total, term = xx, xx
        for n in range(1024):
            following = self.neg(self.div(self.mul(self.mul(term, square), self.point(2*n+1)),
                                          self.point((n+1)*(2*n+3))))
            self.series_terms += 1
            if max(following[0].copy_abs(), following[1].copy_abs()) <= self.tolerance:
                error = ((following[0], Decimal(0)) if n % 2 == 0
                         else (Decimal(0), following[1]))
                integral = self.add(total, error)
                return self.probability(self.sub(self.one,
                    self.div(self.mul(self.point(2), integral), self.sqrt_pi)))
            total, term = self.add(total, following), following
        raise ArithmeticError("erf series exhausted its work budget")

    def erfc(self, a):
        return self.erfc_point(a[1])[0], self.erfc_point(a[0])[1]

    def passage(self, beta, diffusion, distance, duration):
        """P(first hit <= duration) for dX=-beta dt+sqrt(2D)dW."""
        b, d, x, t = map(rational, (beta, diffusion, distance, duration))
        if d <= 0 or x <= 0:
            raise ValueError("diffusion and distance must be positive")
        if t <= 0:
            return self.zero
        self.passage_calls += 1
        scale = self.sqrt(self.point(4*d*t))
        z, w = self.div(self.point(x-b*t), scale), self.div(self.point(x+b*t), scale)
        first = self.erfc(z)
        if w[0] >= 8:
            scaled = (self.erfcx_positive(w[1])[0], self.erfcx_positive(w[0])[1])
            second = self.mul(self.exp(self.neg(self.mul(z, z))), scaled)
        else:
            second = self.mul(self.exp(self.point(b*x/d)), self.erfc(w))
        return self.probability(self.div(self.add(first, second), self.point(2)))


def encode(interval):
    return [str(interval[0]), str(interval[1])]
