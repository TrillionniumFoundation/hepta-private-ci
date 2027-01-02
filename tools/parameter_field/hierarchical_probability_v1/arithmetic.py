"""Bounded exact arithmetic for the hierarchical probability reference profile."""
from fractions import Fraction
import hashlib

PROFILE = "hierarchical-fixed-rational-gates-v1"
MAX_OPS = 2_000_000
MAX_INPUT_BITS, MAX_VALUE_BITS, MAX_TEMP_BITS = 1024, 4096, 8194
MAX_BYTES = 32 * 1024 * 1024
ZERO, ONE = Fraction(0), Fraction(1)


class Refusal(ValueError):
    """Invalid or over-budget request; never triggers an approximate fallback."""


def require(condition, message):
    if not condition:
        raise Refusal(message)


def bits(value):
    return max(abs(value.numerator).bit_length(), value.denominator.bit_length())


class Budget:
    """One cumulative arithmetic budget shared by all stages of a task."""
    def __init__(self, limit=MAX_OPS):
        require(type(limit) is int and 1 <= limit <= MAX_OPS, "operation limit")
        self.limit, self.operations, self.peak_bits = limit, 0, 1

    def value(self, value, *, input_value=False):
        require(type(value) in (int, Fraction), "exact rational required")
        if type(value) is int:
            require(abs(value).bit_length() <= MAX_VALUE_BITS, "integer bits")
            value = Fraction(value)
        size = bits(value)
        require(size <= (MAX_INPUT_BITS if input_value else MAX_VALUE_BITS), "value bits")
        self.peak_bits = max(self.peak_bits, size)
        return value

    def op(self, kind, x, y):
        x, y = self.value(x), self.value(y)
        self.operations += 1
        require(self.operations <= self.limit, "operation budget exhausted")
        require(bits(x) + bits(y) + 1 <= MAX_TEMP_BITS, "temporary bits")
        if kind == "add":
            return self.value(x + y)
        if kind == "sub":
            return self.value(x - y)
        if kind == "mul":
            return self.value(x * y)
        if kind == "div":
            require(y != ZERO, "zero divisor")
            return self.value(x / y)
        require(kind == "compare", "arithmetic operation")
        return (x > y) - (x < y)

    def add(self, x, y):
        return self.op("add", x, y)

    def sub(self, x, y):
        return self.op("sub", x, y)

    def mul(self, x, y):
        return self.op("mul", x, y)

    def div(self, x, y):
        return self.op("div", x, y)

    def compare(self, x, y):
        return self.op("compare", x, y)

    def total(self, values):
        result = ZERO
        for value in values:
            result = self.add(result, value)
        return result

    def receipt(self):
        return {"profile": PROFILE, "arithmetic_operations": self.operations,
                "peak_value_bits": self.peak_bits, "operation_limit": self.limit,
                "input_bits_limit": MAX_INPUT_BITS, "value_bits_limit": MAX_VALUE_BITS,
                "temporary_bits_limit": MAX_TEMP_BITS,
                "operation_scope": "Budget.op calls; parsing, control flow, hashing and IO require wall accounting"}


def identity(parts):
    """Length-delimited identity with a bounded serialized input."""
    digest, size = hashlib.sha256(), 0
    for part in parts:
        raw = str(part).encode("ascii")
        framed = str(len(raw)).encode("ascii") + b":" + raw
        size += len(framed)
        require(size <= MAX_BYTES, "identity bytes")
        digest.update(framed)
    return digest.hexdigest()
