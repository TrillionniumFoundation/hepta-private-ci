"""Bounded exact dyadic preparation; importing performs no numerical work."""
from fractions import Fraction
from math import isqrt
import re

from enclosure.arithmetic import Interval, MAX_INTEGER_BITS, PRECISION

MAX_DECIMAL_DIGITS = 1234
_WORD = re.compile(r"[0-9a-f]{16}\Z")
_INTEGER = re.compile(r"-?(?:0|[1-9][0-9]*)\Z")


def rational_wire(value):
    return {"numerator": str(value.numerator),
            "denominator": str(value.denominator)}


class Exact:
    def __init__(self, work):
        self.work = work
        self.operations = 0

    def _pre(self, kind, values=(), raw_bits=None):
        self.operations += 1
        self.work.hit("radial_exact_" + kind, *values)
        if raw_bits is not None and raw_bits > MAX_INTEGER_BITS:
            raise ValueError("radial exact raw integer bound")

    def _post(self, value):
        self.work.hit("radial_exact_result", value.numerator, value.denominator)
        return value

    def fraction(self, numerator, denominator=1):
        if type(numerator) is not int or type(denominator) is not int or denominator <= 0:
            raise ValueError("integer fraction with positive denominator required")
        self._pre("fraction", (numerator, denominator))
        return self._post(Fraction(numerator, denominator))

    def word(self, text):
        if type(text) is not str or not _WORD.fullmatch(text):
            raise ValueError("canonical finite binary64 hex word required")
        self._pre("word")
        bits = int(text, 16)
        exponent = (bits >> 52) & 2047
        mantissa = bits & ((1 << 52) - 1)
        if exponent == 2047:
            raise ValueError("nonfinite binary64 word")
        if exponent:
            mantissa |= 1 << 52
            power = exponent - 1075
        else:
            power = -1074
        if bits >> 63:
            mantissa = -mantissa
        if power >= 0:
            return self.fraction(mantissa << power)
        return self.fraction(mantissa, 1 << (-power))

    def recorded_fraction(self, row):
        if type(row) is not dict or set(row) != {"numerator", "denominator"}:
            raise ValueError("exact recorded fraction schema")
        values = []
        for field in ("numerator", "denominator"):
            text = row[field]
            if (type(text) is not str or len(text.lstrip("-")) > MAX_DECIMAL_DIGITS
                    or not _INTEGER.fullmatch(text) or text == "-0"):
                raise ValueError("bounded canonical fraction integer")
            self._pre("parse_integer")
            values.append(int(text))
        value = self.fraction(*values)
        if rational_wire(value) != row:
            raise ValueError("recorded fraction is not reduced canonical form")
        return value

    def add(self, left, right):
        bits = max(abs(left.numerator).bit_length() + right.denominator.bit_length(),
                   abs(right.numerator).bit_length() + left.denominator.bit_length()) + 1
        bits = max(bits, left.denominator.bit_length() + right.denominator.bit_length())
        self._pre("add", (left.numerator, left.denominator,
                          right.numerator, right.denominator), bits)
        return self._post(left + right)

    def sub(self, left, right):
        self._pre("negate", (right.numerator,))
        return self.add(left, -right)

    def mul(self, left, right):
        bits = max(abs(left.numerator).bit_length() + abs(right.numerator).bit_length(),
                   left.denominator.bit_length() + right.denominator.bit_length())
        self._pre("multiply", (left.numerator, left.denominator,
                               right.numerator, right.denominator), bits)
        return self._post(left * right)

    def div(self, left, right):
        if right == 0:
            raise ZeroDivisionError("exact radial denominator")
        bits = max(abs(left.numerator).bit_length() + right.denominator.bit_length(),
                   left.denominator.bit_length() + abs(right.numerator).bit_length())
        self._pre("divide", (left.numerator, left.denominator,
                             right.numerator, right.denominator), bits)
        return self._post(left / right)

    def equal(self, left, right):
        bits = max(abs(left.numerator).bit_length() + right.denominator.bit_length(),
                   abs(right.numerator).bit_length() + left.denominator.bit_length())
        self._pre("compare", (left.numerator, left.denominator,
                              right.numerator, right.denominator), bits)
        return left == right

    def sqrt_grid(self, value):
        if value <= 0:
            raise ValueError("strictly positive radial scale square")
        raw_bits = value.numerator.bit_length() + 2 * PRECISION
        self._pre("sqrt_grid_prepare", (value.numerator, value.denominator), raw_bits)
        numerator = value.numerator << (2 * PRECISION)
        self._pre("sqrt_grid_floor", (numerator, value.denominator))
        quotient = numerator // value.denominator
        self._pre("isqrt", (quotient,))
        floor = isqrt(quotient)
        raw_bits = 2 * floor.bit_length() + value.denominator.bit_length()
        self._pre("sqrt_exact_check", (floor, value.denominator), raw_bits)
        exact = floor * floor * value.denominator == numerator
        denominator = 1 << PRECISION
        return (self.fraction(floor, denominator),
                self.fraction(floor if exact else floor + 1, denominator))

    def outward(self, lower, upper):
        if lower > upper:
            raise ValueError("radial endpoint order")
        lo = Interval.ratio(lower.numerator, lower.denominator, self.work)
        hi = Interval.ratio(upper.numerator, upper.denominator, self.work)
        return (lo.lo, hi.hi)
