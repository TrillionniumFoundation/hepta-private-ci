"""SOURCE_ONLY independent finite Fraction check for seven rational anchors.

This checker uses the positive cosh series and binary range reduction of log,
not the candidate's exp(-2|x|), four squarings, or dyadic Horner evaluation.
It is a bounded reference, not a claim about arbitrary host libm.
"""
from fractions import Fraction
from strict_h import HProfile, IntervalFailure

ANCHORS = (Fraction(-4), Fraction(-3), Fraction(-2), Fraction(-1),
           Fraction(-1, 2), Fraction(-1, 128), Fraction(0))


class Reference:
    def __init__(self):
        self.operations = 0
        self.maximum_bits = 0
        self._log_two = None

    def keep(self, value):
        if type(value) is not Fraction:
            raise IntervalFailure("reference Fraction required")
        self.operations += 1
        self.maximum_bits = max(
            self.maximum_bits, abs(value.numerator).bit_length(),
            value.denominator.bit_length())
        if self.operations > 10000 or self.maximum_bits > 262144:
            raise IntervalFailure("independent reference budget exhausted")
        return value

    def atanh_series(self, z):
        if not Fraction(0) <= z <= Fraction(1, 3):
            raise IntervalFailure("reference atanh domain")
        square = self.keep(z * z)
        term = self.keep(z)
        total = Fraction(0)
        for j in range(48):
            total = self.keep(total + term / (2 * j + 1))
            term = self.keep(term * square)
        low = self.keep(2 * total)
        tail = self.keep(2 * term / (97 * (1 - square)))
        return low, self.keep(low + tail)

    def log_positive(self, value):
        if not Fraction(1) <= value <= Fraction(64):
            raise IntervalFailure("reference positive logarithm domain")
        exponent = 0
        reduced = value
        while reduced >= 2:
            reduced = self.keep(reduced / 2)
            exponent += 1
            if exponent > 6:
                raise IntervalFailure("reference range reduction budget")
        z = self.keep((reduced - 1) / (reduced + 1))
        low, high = self.atanh_series(z)
        if self._log_two is None:
            self._log_two = self.atanh_series(Fraction(1, 3))
        return (self.keep(low + exponent * self._log_two[0]),
                self.keep(high + exponent * self._log_two[1]))

    def cosh_interval(self, x):
        square = self.keep(x * x)
        term, total = Fraction(1), Fraction(1)
        for k in range(1, 33):
            term = self.keep(term * square / ((2 * k - 1) * (2 * k)))
            total = self.keep(total + term)
        first = self.keep(term * square / (65 * 66))
        ratio = self.keep(square / (67 * 68))
        if not 0 <= ratio < 1:
            raise IntervalFailure("reference tail ratio")
        upper = self.keep(total + first / (1 - ratio))
        return total, upper

    def h(self, x, target):
        if type(x) is not Fraction or x not in ANCHORS:
            raise IntervalFailure("reference only supports the fixed anchors")
        profile = HProfile.fixed(target)
        profile.validate()
        if x == 0:
            interval = (Fraction(0), Fraction(0))
        else:
            low_c, high_c = self.cosh_interval(x)
            low_log = self.log_positive(low_c)[0]
            high_log = self.log_positive(high_c)[1]
            interval = (self.keep(profile.a * x + profile.b * low_log),
                        self.keep(profile.a * x + profile.b * high_log))
        return {
            "interval": interval,
            "configured_positive_cosh_terms": 33,
            "configured_atanh_terms": 48,
            "operations": self.operations,
            "maximum_integer_bits": self.maximum_bits,
        }
