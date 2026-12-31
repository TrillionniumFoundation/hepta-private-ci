"""SOURCE_ONLY. Directed dyadic interval arithmetic; no float arithmetic.

Every finite endpoint is an integer divided by 2**bits. Arithmetic uses Python
integers and Fraction only. Limits are explicit failures, never truncation.
"""
from dataclasses import dataclass
from fractions import Fraction


class IntervalFailure(Exception):
    pass


@dataclass(frozen=True)
class Box:
    lo: int
    hi: int


class Grid:
    def __init__(self, bits, operation_limit=1000000, integer_bits=16384):
        if type(bits) is not int or not 40 <= bits <= 192:
            raise IntervalFailure("working precision outside [40,192]")
        if type(operation_limit) is not int or not 1 <= operation_limit <= 1000000:
            raise IntervalFailure("operation limit outside [1,1000000]")
        if type(integer_bits) is not int or not 4096 <= integer_bits <= 16384:
            raise IntervalFailure("integer limit outside [4096,16384]")
        self.bits = bits
        self.scale = 1 << bits
        self.operation_limit = operation_limit
        self.integer_bits = integer_bits
        self.operations = 0
        self.max_integer_bits = 0

    def touch(self, *values):
        self.operations += 1
        if self.operations > self.operation_limit:
            raise IntervalFailure("dyadic operation budget exhausted")
        for value in values:
            if type(value) is not int:
                raise IntervalFailure("internal integer required")
            size = abs(value).bit_length()
            self.max_integer_bits = max(self.max_integer_bits, size)
            if size > self.integer_bits:
                raise IntervalFailure("integer bit budget exhausted")

    def rational(self, value):
        if type(value) is not Fraction:
            raise IntervalFailure("explicit Fraction required")
        if max(abs(value.numerator).bit_length(),
               value.denominator.bit_length()) > 4096:
            raise IntervalFailure("input rational bit budget exhausted")
        return value

    def box(self, lo, hi):
        self.touch(lo, hi)
        if lo > hi:
            raise IntervalFailure("empty interval")
        return Box(lo, hi)

    def point(self, value):
        value = self.rational(value)
        n = value.numerator * self.scale
        d = value.denominator
        self.touch(n, d)
        return self.box(n // d, -((-n) // d))

    def endpoints(self, value):
        self.valid(value)
        return Fraction(value.lo, self.scale), Fraction(value.hi, self.scale)

    def valid(self, value):
        if type(value) is not Box or value.lo > value.hi:
            raise IntervalFailure("valid Box required")
        self.touch(value.lo, value.hi)

    def add(self, left, right):
        self.valid(left)
        self.valid(right)
        return self.box(left.lo + right.lo, left.hi + right.hi)

    def sub(self, left, right):
        self.valid(left)
        self.valid(right)
        return self.box(left.lo - right.hi, left.hi - right.lo)

    def mul_div(self, left, right, divisor=1):
        self.valid(left)
        self.valid(right)
        if type(divisor) is not int or divisor <= 0:
            raise IntervalFailure("positive integer divisor required")
        values = (left.lo * right.lo, left.lo * right.hi,
                  left.hi * right.lo, left.hi * right.hi)
        denominator = self.scale * divisor
        self.touch(*values, denominator)
        low, high = min(values), max(values)
        return self.box(low // denominator, -((-high) // denominator))

    def scale_by(self, value, factor):
        self.valid(value)
        factor = self.rational(factor)
        a, b = value.lo * factor.numerator, value.hi * factor.numerator
        low, high = min(a, b), max(a, b)
        self.touch(low, high, factor.denominator)
        return self.box(low // factor.denominator,
                        -((-high) // factor.denominator))

    def clip(self, value, proved_low, proved_high):
        # This operation needs a mathematical enclosure proved by the caller.
        self.valid(value)
        low = self.point(proved_low)
        high = self.point(proved_high)
        return self.box(max(value.lo, low.lo), min(value.hi, high.hi))

    def width(self, value):
        self.valid(value)
        return Fraction(value.hi - value.lo, self.scale)

    def metadata(self):
        return {
            "working_bits": self.bits,
            "operations": self.operations,
            "operation_limit": self.operation_limit,
            "maximum_integer_bits": self.max_integer_bits,
            "integer_bits_limit": self.integer_bits,
        }
