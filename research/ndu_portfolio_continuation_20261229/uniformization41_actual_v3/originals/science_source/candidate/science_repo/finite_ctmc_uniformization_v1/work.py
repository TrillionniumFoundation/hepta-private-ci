"""Bounded rational operations for finite CTMC uniformization; no model work at import.
Derived from reviewed joint_mass_sensitivity_v1/work.py; see BASIS_V1.json.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import gcd
from time import monotonic_ns

MAX_INPUT_BITS = 64
MAX_RESULT_BITS = 524288
MAX_OPERATIONS = 65536
MAX_CALL_NS = 5_000_000_000
ZERO = Fraction(0)
ONE = Fraction(1)
TWO = Fraction(2)
FOUR = Fraction(4)


@dataclass(frozen=True, slots=True)
class WorkSnapshot:
    attempts: int
    by_kind: tuple[tuple[str, int], ...]
    completed_terms: int
    operation_limit: int
    elapsed_ns: int
    deadline_ns: int
    expired: bool


class UniformizationError(ValueError):
    """No partial semigroup result is attached to this exception."""

    def __init__(self, code: str, work: WorkSnapshot):
        self.code = code
        self.work = work
        super().__init__(code)


class UniformizationDeadline(TimeoutError):
    def __init__(self, work: WorkSnapshot):
        self.code = "DEADLINE"
        self.work = work
        super().__init__(self.code)


class Work:
    def __init__(self, deadline_ns: int, operation_limit: int):
        if type(deadline_ns) is not int or deadline_ns < 0:
            raise TypeError("deadline_ns must be a nonnegative exact int")
        if (type(operation_limit) is not int
                or not 1 <= operation_limit <= MAX_OPERATIONS):
            raise ValueError("operation_limit outside fixed bound")
        self.started_ns = monotonic_ns()
        self.deadline_ns = min(deadline_ns, self.started_ns + MAX_CALL_NS)
        self.operation_limit = operation_limit
        self.attempts = 0
        self.counts: dict[str, int] = {}
        self.completed_terms = 0
        self.expired = False

    def snapshot(self) -> WorkSnapshot:
        return WorkSnapshot(
            self.attempts, tuple(sorted(self.counts.items())),
            self.completed_terms, self.operation_limit,
            monotonic_ns() - self.started_ns, self.deadline_ns, self.expired,
        )

    def tick(self, kind: str) -> None:
        self.attempts += 1
        self.counts[kind] = self.counts.get(kind, 0) + 1
        if self.expired or monotonic_ns() >= self.deadline_ns:
            self.expired = True
            raise UniformizationDeadline(self.snapshot())
        if self.attempts > self.operation_limit:
            raise UniformizationError("WORK_LIMIT", self.snapshot())

    def require(self, condition: bool, code: str) -> None:
        self.tick("require")
        if not condition:
            raise UniformizationError(code, self.snapshot())

    def fraction(self, value: object) -> Fraction:
        self.tick("input_fraction")
        if type(value) is not Fraction:
            raise UniformizationError("FRACTION_TYPE", self.snapshot())
        numerator, denominator = value.numerator, value.denominator
        if type(numerator) is not int or type(denominator) is not int:
            raise UniformizationError("FRACTION_INTERNAL_TYPE", self.snapshot())
        if (denominator <= 0 or numerator.bit_length() > MAX_INPUT_BITS
                or denominator.bit_length() > MAX_INPUT_BITS):
            raise UniformizationError("INPUT_BITS_OR_DENOMINATOR", self.snapshot())
        # The size gate precedes gcd, including for a corrupted Fraction object.
        if gcd(abs(numerator), denominator) != 1:
            raise UniformizationError("NONCANONICAL_FRACTION", self.snapshot())
        return value

    def _operand(self, value: Fraction) -> None:
        if type(value) is not Fraction:
            raise UniformizationError("INTERNAL_FRACTION_TYPE", self.snapshot())
        numerator, denominator = value.numerator, value.denominator
        if (type(numerator) is not int or type(denominator) is not int
                or denominator <= 0):
            raise UniformizationError("INTERNAL_FRACTION_FORM", self.snapshot())
        if (numerator.bit_length() > MAX_RESULT_BITS
                or denominator.bit_length() > MAX_RESULT_BITS):
            raise UniformizationError("ARITHMETIC_BITS", self.snapshot())

    def _binary(self, kind: str, left: Fraction, right: Fraction) -> Fraction:
        self.tick(kind)
        self._operand(left)
        self._operand(right)
        if kind == "add":
            result = left + right
        elif kind == "sub":
            result = left - right
        elif kind == "mul":
            result = left * right
        elif kind == "div":
            if right.numerator == 0:
                raise UniformizationError("ZERO_DIVISOR", self.snapshot())
            result = left / right
        else:
            raise UniformizationError("INTERNAL_OPERATION", self.snapshot())
        self._operand(result)
        return result

    def add(self, left: Fraction, right: Fraction) -> Fraction:
        return self._binary("add", left, right)

    def sub(self, left: Fraction, right: Fraction) -> Fraction:
        return self._binary("sub", left, right)

    def mul(self, left: Fraction, right: Fraction) -> Fraction:
        return self._binary("mul", left, right)

    def div(self, left: Fraction, right: Fraction) -> Fraction:
        return self._binary("div", left, right)

    def compare(self, left: Fraction, right: Fraction, relation: str) -> bool:
        self.tick("compare")
        self._operand(left)
        self._operand(right)
        if relation == "eq":
            return left == right
        if relation == "le":
            return left <= right
        if relation == "lt":
            return left < right
        raise UniformizationError("INTERNAL_RELATION", self.snapshot())

    def total(self, values: tuple[Fraction, ...]) -> Fraction:
        result = ZERO
        for value in values:
            result = self.add(result, value)
        return result

    def dot(self, left: tuple[Fraction, ...],
            right: tuple[Fraction, ...]) -> Fraction:
        self.require(len(left) == len(right), "INTERNAL_DOT_SHAPE")
        result = ZERO
        for a, b in zip(left, right):
            result = self.add(result, self.mul(a, b))
        return result

    def finish(self) -> WorkSnapshot:
        self.tick("finish")
        receipt = self.snapshot()
        if self.expired or monotonic_ns() >= self.deadline_ns:
            self.expired = True
            raise UniformizationDeadline(self.snapshot())
        return receipt
