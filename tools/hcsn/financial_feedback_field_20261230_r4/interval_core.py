"""Outward primitives for the fixed HX field; no calculations run at import."""
from fractions import Fraction
import math
from numbers import Real
import sys
import time

import mpmath as mp

DPS = 90
CF_DEPTH = 96
CENTRAL_TERMS = 160
DEGREE = 20
TOLERANCE = Fraction(1, 10**12)
PATCH_TOLERANCE = Fraction(1, 10**13)


class Budget:
    LIMITS = {
        "boundary_calls": 1, "field_jets": 2048, "cell_attempts": 511,
        "cdf_endpoints": 100000, "joint_calls": 40000, "phi_calls": 40000,
        "taylor_terms": 16000000, "cf_levels": 20000000,
        "reference_initializations": 1, "reference_calls": 32, "float_evaluations": 256,
    }

    def __init__(self, seconds=300.):
        self.started = time.perf_counter()
        self.seconds = real64(seconds)
        self.counts = {key: 0 for key in self.LIMITS}
        self.events = []
        self.primitive_ranges = {"cdf_min": None, "cdf_max": None}
        if not math.isfinite(self.seconds) or self.seconds <= 0:
            raise ValueError("Positive finite time budget required")

    def tick(self, name, amount=1):
        if time.perf_counter() - self.started > self.seconds:
            raise RuntimeError("Declared scientific time budget exhausted")
        if name not in self.LIMITS or self.counts[name] + amount > self.LIMITS[name]:
            raise RuntimeError("Declared operation budget exhausted: " + name)
        self.counts[name] += amount

    def checkpoint(self):
        if time.perf_counter() - self.started > self.seconds:
            raise RuntimeError("Declared scientific time budget exhausted")


def bounds(value):
    """Exact dyadic endpoints of an mpmath 1.3.x interval, with no float cast."""
    answer = []
    for sign, mantissa, exponent, bits in value._mpi_:
        if bits < 0:
            raise ArithmeticError("Nonfinite interval endpoint")
        numerator = -mantissa if sign else mantissa
        answer.append(Fraction(numerator * (1 << exponent), 1)
                      if exponent >= 0 else Fraction(numerator, 1 << (-exponent)))
    return tuple(answer)


def iv_fraction(value):
    value = Fraction(value)
    return mp.iv.mpf(value.numerator) / value.denominator


def hull(lower, upper):
    lower, upper = Fraction(lower), Fraction(upper)
    if lower > upper:
        raise ArithmeticError("Empty interval intersection")
    return mp.iv.mpf([iv_fraction(lower).a, iv_fraction(upper).b])


def intersect(value, lower=None, upper=None):
    lo, hi = bounds(value)
    return hull(lo if lower is None else max(lo, Fraction(lower)),
                hi if upper is None else min(hi, Fraction(upper)))


def magnitude(value):
    return max(map(abs, bounds(value)))


def interval_json(value):
    lo, hi = bounds(value)
    return [str(lo), str(hi)]


def midpoint_float(value):
    lo, hi = bounds(value)
    answer = float((lo + hi) / 2)
    if not math.isfinite(answer):
        raise ArithmeticError("Nonfinite binary64 midpoint")
    error = max(abs(Fraction.from_float(answer) - lo),
                abs(Fraction.from_float(answer) - hi))
    return answer, error


def real64(value):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError("Finite real binary64 input required")
    try:
        answer = float(value)
    except (ValueError, TypeError, OverflowError) as error:
        raise ValueError("Finite real binary64 input required") from error
    if not math.isfinite(answer):
        raise ValueError("Finite real binary64 input required")
    return answer


def require_binary64():
    info = sys.float_info
    if (info.radix, info.mant_dig, info.max_exp, info.min_exp, info.rounds) != (2, 53, 1024, -1021, 1):
        raise RuntimeError("IEEE binary64 round-to-nearest environment required")


class Gaussian:
    """Integrated central series and adjacent Mills continued fractions.

    All retained operations use mpmath.iv.  No SciPy CDF, clipped HIA domain,
    or finite sampled error is used to justify these inclusions.
    """
    def __init__(self, budget, depth=CF_DEPTH):
        if isinstance(depth, bool) or not isinstance(depth, int) or not 1 <= depth <= CF_DEPTH:
            raise ValueError("Continued-fraction depth outside the frozen range")
        self.budget, self.depth = budget, depth
        self.normalizer = 1 / mp.iv.sqrt(2 * mp.iv.pi)

    def _range(self, argument):
        lo, hi = bounds(argument)
        if lo < -72 or hi > 72:
            raise ValueError("Gaussian argument outside the declared [-72,72] domain")
        old = self.budget.primitive_ranges
        old["cdf_min"] = lo if old["cdf_min"] is None else min(lo, old["cdf_min"])
        old["cdf_max"] = hi if old["cdf_max"] is None else max(hi, old["cdf_max"])

    def mills(self, positive):
        if bounds(positive)[0] < 4:
            raise ValueError("Mills branch requires positive argument at least four")
        values = []
        for last in (self.depth - 1, self.depth):
            self.budget.tick("cf_levels", last)
            ratio = mp.iv.mpf(0)
            for index in range(last, 0, -1):
                ratio = index / (positive + ratio)
            values.append(1 / (positive + ratio))
        return hull(min(bounds(value)[0] for value in values),
                    max(bounds(value)[1] for value in values))

    def _endpoint(self, argument):
        self.budget.tick("cdf_endpoints")
        lo, hi = bounds(argument)
        if lo != hi:
            raise ValueError("CDF endpoint must be an exact interval endpoint")
        if hi <= -4:
            return self.normalizer * mp.iv.exp(-argument**2 / 2) * self.mills(-argument)
        if lo >= 4:
            return 1 - self.normalizer * mp.iv.exp(-argument**2 / 2) * self.mills(argument)
        if lo == 0:
            return mp.iv.mpf("0.5")
        self.budget.tick("taylor_terms", CENTRAL_TERMS)
        total, term = mp.iv.mpf(0), argument
        for index in range(CENTRAL_TERMS):
            total += term / (2 * index + 1)
            term *= -argument**2 / (2 * (index + 1))
        remainder = magnitude(self.normalizer * term / (2 * CENTRAL_TERMS + 1))
        return mp.iv.mpf("0.5") + self.normalizer * total + hull(-remainder, remainder)

    def cdf(self, argument):
        self._range(argument)
        lower = self._endpoint(argument.a)
        upper = self._endpoint(argument.b)
        return hull(max(Fraction(0), bounds(lower)[0]),
                    min(Fraction(1), bounds(upper)[1]))

    def exp_cdf(self, exponent, argument):
        self.budget.tick("joint_calls")
        self._range(argument)
        if magnitude(exponent) > 10000:
            raise ValueError("Joint exponential argument outside the frozen range")
        if bounds(argument)[1] <= -4:
            return (self.normalizer * mp.iv.exp(exponent - argument**2 / 2)
                    * self.mills(-argument))
        return mp.iv.exp(exponent) * self.cdf(argument)

    def exp_phi(self, exponent, argument):
        self.budget.tick("phi_calls")
        self._range(argument)
        return self.normalizer * mp.iv.exp(exponent - argument**2 / 2)
