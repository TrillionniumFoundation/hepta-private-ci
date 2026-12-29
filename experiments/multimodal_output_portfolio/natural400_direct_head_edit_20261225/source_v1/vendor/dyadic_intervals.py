"""Outward dyadic exp/log intervals. Fixed arithmetic; no floating transcendental."""
from dataclasses import dataclass
from fractions import Fraction
from math import factorial

BITS = 192
SCALE = 1 << BITS
EXP_TERMS = 32
LOG_TERMS = 96


def ceildiv(a, b):
    if b <= 0:
        raise ValueError("positive divisor required")
    return -((-a) // b)


@dataclass(frozen=True)
class Interval:
    lo: int
    hi: int

    def __post_init__(self):
        if type(self.lo) is not int or type(self.hi) is not int or self.lo > self.hi:
            raise ValueError("ordered integer endpoints required")

    @staticmethod
    def rational(value):
        value = Fraction(value)
        return Interval(value.numerator * SCALE // value.denominator,
                        ceildiv(value.numerator * SCALE, value.denominator))

    def __add__(self, other):
        return Interval(self.lo + other.lo, self.hi + other.hi)

    def __neg__(self):
        return Interval(-self.hi, -self.lo)

    def __sub__(self, other):
        return self + (-other)

    def __mul__(self, other):
        products = (self.lo * other.lo, self.lo * other.hi,
                    self.hi * other.lo, self.hi * other.hi)
        return Interval(min(products) // SCALE, ceildiv(max(products), SCALE))

    def times_integer(self, n):
        if type(n) is not int:
            raise ValueError("integer multiplier")
        return Interval(min(n * self.lo, n * self.hi), max(n * self.lo, n * self.hi))

    def divided_integer(self, n):
        if type(n) is not int or n <= 0:
            raise ValueError("positive integer divisor")
        return Interval(self.lo // n, ceildiv(self.hi, n))

    def reciprocal_positive(self):
        if self.lo <= 0:
            raise ValueError("positive interval required")
        return Interval(SCALE * SCALE // self.hi, ceildiv(SCALE * SCALE, self.lo))

    def __truediv__(self, other):
        return self * other.reciprocal_positive()

    def minimum(self, other):
        return Interval(min(self.lo, other.lo), min(self.hi, other.hi))

    def contains_fraction(self, value):
        value = Fraction(value)
        return self.lo * value.denominator <= SCALE * value.numerator <= self.hi * value.denominator

    def record(self):
        return {"lo_numerator": str(self.lo), "hi_numerator": str(self.hi),
                "denominator": str(SCALE), "lower_decimal": decimal_out(self.lo, False),
                "upper_decimal": decimal_out(self.hi, True)}


def decimal_out(n, upper, places=30):
    if type(n) is not int or type(upper) is not bool or type(places) is not int or not 1 <= places <= 60:
        raise ValueError("integer numerator, boolean direction and 1..60 decimal places required")
    q = ceildiv(n * 10**places, SCALE) if upper else n * 10**places // SCALE
    sign = "-" if q < 0 else ""
    v = str(abs(q)).rjust(places + 1, "0")
    return sign + v[:-places] + "." + v[-places:]


def fraction_record(x):
    x = Fraction(x)
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}


class Engine:
    """Caches exact rationals; successful requests/results go to sink.

    Callers separately retain invocation intents, rejected inputs and exceptions.
    """
    def __init__(self, sink):
        self.sink = sink
        self.exp_cache = {}
        self.log_cache = {}
        self.ln2 = None
        self.counts = {"exp_requests": 0, "exp_evaluations": 0, "exp_taylor_terms": 0,
                       "exp_squarings": 0, "log_requests": 0, "log_point_evaluations": 0,
                       "log_series_evaluations": 0, "log_series_terms": 0}

    @staticmethod
    def bounded_fraction(value):
        if type(value) is not Fraction:
            raise TypeError("exact Fraction argument required")
        if max(value.numerator.bit_length(), value.denominator.bit_length()) > 4096:
            raise ValueError("rational input size")
        return value

    def exp(self, value):
        value = self.bounded_fraction(value)
        if abs(value) > 16:
            raise ValueError("fixed exp domain [-16,16]")
        self.counts["exp_requests"] += 1
        if self.counts["exp_requests"] > 2048:
            raise ValueError("fixed exp request budget")
        cached = value in self.exp_cache
        if cached:
            result = self.exp_cache[value]
        else:
            if len(self.exp_cache) >= 256:
                raise ValueError("fixed unique exp budget")
            self.counts["exp_evaluations"] += 1
            if value == 0:
                result = Interval(SCALE, SCALE)
            else:
                y = abs(value)
                k = 0
                while y > Fraction(1, 8):
                    y /= 2
                    k += 1
                if k > 7:
                    raise ValueError("range reduction budget")
                yi = Interval.rational(y)
                term = result = Interval(SCALE, SCALE)
                for n in range(1, EXP_TERMS + 1):
                    term = (term * yi).divided_integer(n)
                    result = result + term
                    self.counts["exp_taylor_terms"] += 1
                tail = Fraction(1, 8)**(EXP_TERMS + 1) / factorial(EXP_TERMS + 1)
                tail /= 1 - Fraction(1, 8 * (EXP_TERMS + 2))
                upper_tail = ceildiv(tail.numerator * SCALE, tail.denominator)
                result = Interval(result.lo, result.hi + upper_tail)
                for unused in range(k):
                    result = result * result
                    self.counts["exp_squarings"] += 1
                if value < 0:
                    result = result.reciprocal_positive()
            self.exp_cache[value] = result
        self.sink("exp_return", {"input": fraction_record(value), "cached": cached,
                                "value": result.record()})
        return result

    def _atanh_log(self, z):
        if not 0 <= z <= Fraction(1, 3):
            raise ValueError("atanh series domain")
        self.counts["log_series_evaluations"] += 1
        if self.counts["log_series_evaluations"] > 512:
            raise ValueError("fixed log series budget")
        if z == 0:
            return Interval(0, 0)
        zi = Interval.rational(z)
        z2 = zi * zi
        term = zi
        total = Interval(0, 0)
        for j in range(LOG_TERMS):
            total = total + term.divided_integer(2 * j + 1)
            term = term * z2
            self.counts["log_series_terms"] += 1
        total = total.times_integer(2)
        n = 2 * LOG_TERMS + 1
        tail = 2 * Fraction(1, 3)**n / (n * (1 - Fraction(1, 9)))
        return Interval(total.lo, total.hi + ceildiv(tail.numerator * SCALE, tail.denominator))

    def _log_point(self, x):
        x = self.bounded_fraction(x)
        if not Fraction(1, 1 << 16) <= x <= 1 << 16:
            raise ValueError("fixed log domain [2^-16,2^16]")
        if x in self.log_cache:
            return self.log_cache[x]
        if len(self.log_cache) >= 256:
            raise ValueError("fixed log point budget")
        self.counts["log_point_evaluations"] += 1
        t, k = x, 0
        while t < 1:
            t *= 2
            k -= 1
        while t >= 2:
            t /= 2
            k += 1
        core = self._atanh_log((t - 1) / (t + 1))
        if k:
            if self.ln2 is None:
                self.ln2 = self._atanh_log(Fraction(1, 3))
            core = core + self.ln2.times_integer(k)
        self.log_cache[x] = core
        return core

    def log(self, value):
        if type(value) is not Interval or value.lo <= 0:
            raise ValueError("positive dyadic interval")
        self.counts["log_requests"] += 1
        if self.counts["log_requests"] > 512:
            raise ValueError("fixed log request budget")
        left = self._log_point(Fraction(value.lo, SCALE))
        right = self._log_point(Fraction(value.hi, SCALE))
        result = Interval(left.lo, right.hi)
        self.sink("log_return", {"input": value.record(), "value": result.record()})
        return result
