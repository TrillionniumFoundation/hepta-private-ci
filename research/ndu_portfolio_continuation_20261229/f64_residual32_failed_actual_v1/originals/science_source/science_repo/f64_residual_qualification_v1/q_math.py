"""Independent bounded rational checks; no sqrt, log, kernel or root solver."""
from fractions import Fraction
from .q_contract import READER_INTEGER_BITS, READER_WORK_LIMIT
from .q_io import require


class Audit:
    def __init__(self, checkpoint, progress):
        self.checkpoint, self.progress = checkpoint, progress
        self.attempts = 0
        self.by_kind = {}
        self.checked = 0
        self.max_bits = 0

    def tick(self, kind):
        self.attempts += 1
        self.by_kind[kind] = self.by_kind.get(kind, 0) + 1
        self.progress["reader_work"] = self.receipt()
        self.checkpoint()
        require(self.attempts <= READER_WORK_LIMIT, "READER_WORK_LIMIT")

    def check(self, condition, code):
        self.tick("check")
        require(condition, code)
        self.checked += 1

    def integers(self, *values):
        for value in values:
            require(type(value) is int, "READER_INTEGER_TYPE")
            bits = abs(value).bit_length()
            require(bits <= READER_INTEGER_BITS, "READER_INTEGER_BITS")
            self.max_bits = max(self.max_bits, bits)

    def fraction(self, value):
        require(type(value) is Fraction, "READER_RATIONAL_TYPE")
        self.integers(value.numerator, value.denominator)

    def q(self, numerator, denominator=1):
        self.tick("rational")
        self.integers(numerator, denominator)
        require(denominator != 0, "READER_ZERO_DENOMINATOR")
        value = Fraction(numerator, denominator)
        self.fraction(value)
        return value

    def add(self, left, right):
        self.tick("add")
        self.fraction(left); self.fraction(right)
        require(max(abs(left.numerator).bit_length() + right.denominator.bit_length(),
                    abs(right.numerator).bit_length() + left.denominator.bit_length()) + 1
                <= READER_INTEGER_BITS, "READER_ADD_RAW_BITS")
        require(left.denominator.bit_length() + right.denominator.bit_length()
                <= READER_INTEGER_BITS, "READER_ADD_DEN_BITS")
        value = left + right
        self.fraction(value)
        return value

    def neg(self, value):
        self.tick("negate")
        self.fraction(value)
        return -value

    def sub(self, left, right):
        return self.add(left, self.neg(right))

    def mul(self, left, right):
        self.tick("multiply")
        self.fraction(left); self.fraction(right)
        require(abs(left.numerator).bit_length() + abs(right.numerator).bit_length()
                <= READER_INTEGER_BITS and left.denominator.bit_length()
                + right.denominator.bit_length() <= READER_INTEGER_BITS, "READER_MUL_RAW_BITS")
        value = left * right
        self.fraction(value)
        return value

    def div(self, left, right):
        self.tick("divide")
        self.fraction(left); self.fraction(right)
        require(right.numerator != 0 and abs(left.numerator).bit_length()
                + right.denominator.bit_length() <= READER_INTEGER_BITS
                and left.denominator.bit_length() + abs(right.numerator).bit_length()
                <= READER_INTEGER_BITS, "READER_DIV_RAW_BITS")
        value = left / right
        self.fraction(value)
        return value

    def cmp(self, left, right):
        self.tick("compare")
        self.fraction(left); self.fraction(right)
        require(max(abs(left.numerator).bit_length() + right.denominator.bit_length(),
                    abs(right.numerator).bit_length() + left.denominator.bit_length())
                <= READER_INTEGER_BITS, "READER_COMPARE_RAW_BITS")
        return (left > right) - (left < right)

    def eq(self, left, right, code):
        self.check(self.cmp(left, right) == 0, code)

    def le(self, left, right, code):
        self.check(self.cmp(left, right) <= 0, code)

    def absolute(self, value):
        self.tick("absolute")
        self.fraction(value)
        return abs(value)

    def minimum(self, left, right):
        return left if self.cmp(left, right) <= 0 else right

    def maximum(self, left, right):
        return left if self.cmp(left, right) >= 0 else right

    def receipt(self):
        return {"attempts": self.attempts, "limit": READER_WORK_LIMIT,
                "by_kind": dict(sorted(self.by_kind.items())), "checks": self.checked,
                "max_observed_integer_bits": self.max_bits,
                "integer_bits_cap": READER_INTEGER_BITS,
                "count_scope": "source-level bounded reader operations; not CPU or core work"}
