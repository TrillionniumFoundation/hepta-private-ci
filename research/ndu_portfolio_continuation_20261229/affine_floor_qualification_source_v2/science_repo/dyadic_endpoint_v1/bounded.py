"""Counted bounded integer primitives; no candidate is called at import."""

from fractions import Fraction
from math import gcd
from time import monotonic_ns

from .contract import (
    MAX_CALL_NS, MAX_INTERMEDIATE_BITS, MAX_OPERATIONS, MAX_SOURCE_BITS,
    Ratio, WorkSnapshot,
)


class BridgeError(ValueError):
    def __init__(self, code: str, work: WorkSnapshot):
        self.code, self.work = code, work
        super().__init__(code)


class BridgeDeadline(TimeoutError):
    def __init__(self, work: WorkSnapshot):
        self.code, self.work = "DEADLINE", work
        super().__init__(self.code)


class Work:
    def __init__(self, deadline_ns: int, operation_limit: int):
        if type(deadline_ns) is not int or deadline_ns < 0:
            raise TypeError("deadline_ns must be a nonnegative exact int")
        if type(operation_limit) is not int or not 1 <= operation_limit <= MAX_OPERATIONS:
            raise ValueError("operation_limit outside fixed bound")
        self.started = monotonic_ns()
        self.deadline = min(deadline_ns, self.started + MAX_CALL_NS)
        self.limit = operation_limit
        self.attempts = self.completed = self.maximum_bits = 0
        self.counts = {}
        self.expired = False

    def snapshot(self) -> WorkSnapshot:
        return WorkSnapshot(
            self.attempts, self.completed,
            tuple((k, v[0], v[1]) for k, v in sorted(self.counts.items())),
            self.limit, monotonic_ns() - self.started, self.deadline,
            self.expired, self.maximum_bits,
        )

    def clock(self) -> None:
        if self.expired or monotonic_ns() >= self.deadline:
            self.expired = True
            raise BridgeDeadline(self.snapshot())

    def fail(self, code: str) -> None:
        raise BridgeError(code, self.snapshot())

    def enter(self, kind: str) -> None:
        self.attempts += 1
        self.counts.setdefault(kind, [0, 0])[0] += 1
        self.clock()
        if self.attempts > self.limit:
            self.fail("WORK_LIMIT")

    def done(self, kind: str) -> None:
        self.completed += 1
        self.counts[kind][1] += 1
        self.clock()

    def require(self, condition: bool, code: str) -> None:
        self.enter("require")
        self.done("require")
        if not condition:
            self.fail(code)

    def bound(self, value: int, cap: int = MAX_INTERMEDIATE_BITS) -> None:
        if type(value) is not int:
            self.fail("INTERNAL_INTEGER_TYPE")
        bits = value.bit_length()
        self.maximum_bits = max(self.maximum_bits, bits)
        if bits > cap:
            self.fail("INTERMEDIATE_BITS")

    def effect(self, kind: str, function):
        """Only internal callers supply these bounded encoding/hash operations."""
        self.enter(kind)
        result = function()
        self.done(kind)
        return result

    def integer(self, kind: str, left: int, right: int) -> int:
        self.enter(kind)
        self.bound(left)
        self.bound(right)
        if kind in ("integer_add", "integer_sub"):
            estimate = max(left.bit_length(), right.bit_length()) + 1
        elif kind == "integer_mul":
            estimate = left.bit_length() + right.bit_length()
        else:
            self.fail("INTERNAL_INTEGER_OPERATION")
        if estimate > MAX_INTERMEDIATE_BITS:
            self.fail("INTERMEDIATE_BITS")
        if kind == "integer_add":
            value = left + right
        elif kind == "integer_sub":
            value = left - right
        else:
            value = left * right
        self.completed += 1
        self.counts[kind][1] += 1
        self.bound(value)
        self.clock()
        return value

    def iadd(self, a: int, b: int) -> int:
        return self.integer("integer_add", a, b)

    def isub(self, a: int, b: int) -> int:
        return self.integer("integer_sub", a, b)

    def imul(self, a: int, b: int) -> int:
        return self.integer("integer_mul", a, b)

    def shift(self, value: int, places: int) -> int:
        self.enter("integer_shift")
        self.bound(value)
        if type(places) is not int or not 0 <= places <= 64:
            self.fail("INTERNAL_SHIFT")
        if value.bit_length() + places > MAX_INTERMEDIATE_BITS:
            self.fail("INTERMEDIATE_BITS")
        result = value << places
        self.done("integer_shift")
        self.bound(result)
        return result

    def idivmod(self, a: int, b: int) -> tuple[int, int]:
        self.enter("integer_divmod")
        self.bound(a)
        self.bound(b)
        if b <= 0:
            self.fail("INTERNAL_DIVISOR")
        result = divmod(a, b)
        self.done("integer_divmod")
        self.bound(result[0])
        self.bound(result[1])
        return result

    def igcd(self, a: int, b: int) -> int:
        self.enter("integer_gcd")
        self.bound(a)
        self.bound(b)
        result = gcd(a, b)
        self.done("integer_gcd")
        self.bound(result)
        return result

    def icmp(self, a: int, b: int) -> int:
        self.enter("integer_compare")
        self.bound(a)
        self.bound(b)
        value = (a > b) - (a < b)
        self.done("integer_compare")
        return value

    def source_fraction(self, value: object, cap: int = MAX_SOURCE_BITS) -> Ratio:
        self.require(type(value) is Fraction, "FRACTION_TYPE")
        n, d = value.numerator, value.denominator
        self.require(type(n) is int and type(d) is int, "FRACTION_INTERNAL_TYPE")
        self.require(d > 0 and n.bit_length() <= cap and d.bit_length() <= cap,
                     "INPUT_BITS_OR_DENOMINATOR")
        # Source width is checked before the first gcd on the supplied integers.
        self.require(self.igcd(n, d) == 1, "NONCANONICAL_FRACTION")
        return Ratio(n, d)

    def ratio(self, n: int, d: int) -> Ratio:
        self.bound(n)
        self.bound(d)
        if d <= 0:
            self.fail("INTERNAL_DENOMINATOR")
        divisor = self.igcd(n, d)
        nn, rn = self.idivmod(n, divisor)
        dd, rd = self.idivmod(d, divisor)
        if rn or rd:
            self.fail("INTERNAL_GCD_DIVISION")
        return Ratio(nn, dd)

    def add(self, a: Ratio, b: Ratio) -> Ratio:
        n = self.iadd(self.imul(a.numerator, b.denominator),
                      self.imul(b.numerator, a.denominator))
        return self.ratio(n, self.imul(a.denominator, b.denominator))

    def sub(self, a: Ratio, b: Ratio) -> Ratio:
        n = self.isub(self.imul(a.numerator, b.denominator),
                      self.imul(b.numerator, a.denominator))
        return self.ratio(n, self.imul(a.denominator, b.denominator))

    def mul(self, a: Ratio, b: Ratio) -> Ratio:
        return self.ratio(self.imul(a.numerator, b.numerator),
                          self.imul(a.denominator, b.denominator))

    def compare(self, a: Ratio, b: Ratio) -> int:
        return self.icmp(self.imul(a.numerator, b.denominator),
                         self.imul(b.numerator, a.denominator))

    def absolute(self, a: Ratio) -> Ratio:
        return Ratio(self.isub(0, a.numerator) if a.numerator < 0 else a.numerator,
                     a.denominator)

    def total(self, values: tuple[Ratio, ...]) -> Ratio:
        out = Ratio(0, 1)
        for value in values:
            out = self.add(out, value)
        return out

    def backend_fraction(self, numerator: int, denominator: int) -> Fraction:
        self.enter("backend_fraction_constructor")
        self.bound(numerator, 64)
        self.bound(denominator, 64)
        if denominator <= 0:
            self.fail("BACKEND_DENOMINATOR")
        result = Fraction(numerator, denominator)
        self.done("backend_fraction_constructor")
        self.bound(result.numerator, 64)
        self.bound(result.denominator, 64)
        return result

    def finish(self) -> WorkSnapshot:
        self.enter("finish")
        self.done("finish")
        result = self.snapshot()
        self.clock()
        return result
