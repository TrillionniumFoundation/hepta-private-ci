"""Independent exact arithmetic for the signed block-exponential reference."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import gcd
from time import monotonic_ns

INPUT_BITS = 64
RESULT_BITS = 196608
MAX_OPERATIONS = 76000
MAX_CALL_NS = 5_000_000_000
KINDS = ("input", "check", "compare", "abs", "add", "sub", "mul", "div")


@dataclass(frozen=True, slots=True)
class ReferenceWork:
    attempts: int
    completed_operations: int
    by_kind: tuple[tuple[str, int], ...]
    series_terms_completed: int
    tail_terms_completed: int
    operation_limit: int
    deadline_ns: int
    elapsed_ns: int
    expired: bool


class ReferenceFailure(ValueError):
    def __init__(self, code: str, work: ReferenceWork):
        self.code, self.work = code, work
        super().__init__(code)


class ReferenceDeadline(TimeoutError):
    def __init__(self, work: ReferenceWork):
        self.code, self.work = "REFERENCE_DEADLINE", work
        super().__init__(self.code)


class Ledger:
    """Counts this reference's primitives, never the candidate's Work."""

    def __init__(self, deadline_ns: int, operation_limit: int):
        if type(deadline_ns) is not int or deadline_ns < 0:
            raise TypeError("deadline_ns must be a nonnegative exact int")
        if (type(operation_limit) is not int
                or not 1 <= operation_limit <= MAX_OPERATIONS):
            raise ValueError("reference operation_limit outside fixed range")
        self.started_ns = monotonic_ns()
        self.deadline_ns = min(deadline_ns, self.started_ns + MAX_CALL_NS)
        self.operation_limit = operation_limit
        self.attempts = 0
        self.completed = 0
        self.counts = dict.fromkeys(KINDS, 0)
        self.series_terms_completed = 0
        self.tail_terms_completed = 0
        self.expired = False

    def snapshot(self) -> ReferenceWork:
        return ReferenceWork(
            self.attempts, self.completed, tuple(self.counts.items()),
            self.series_terms_completed, self.tail_terms_completed,
            self.operation_limit, self.deadline_ns,
            monotonic_ns() - self.started_ns, self.expired,
        )

    def checkpoint(self) -> None:
        if self.expired or monotonic_ns() >= self.deadline_ns:
            self.expired = True
            raise ReferenceDeadline(self.snapshot())

    def _tick(self, kind: str) -> None:
        self.attempts += 1
        self.counts[kind] += 1
        self.checkpoint()
        if self.attempts > self.operation_limit:
            self.fail("REFERENCE_WORK_LIMIT")

    def fail(self, code: str) -> None:
        raise ReferenceFailure(code, self.snapshot())

    def check(self, condition: bool, code: str) -> None:
        self._tick("check")
        if condition is not True:
            self.fail(code)
        self.completed += 1

    def input(self, value: object) -> Fraction:
        self._tick("input")
        if type(value) is not Fraction:
            self.fail("REFERENCE_FRACTION_TYPE")
        numerator, denominator = value.numerator, value.denominator
        if type(numerator) is not int or type(denominator) is not int:
            self.fail("REFERENCE_FRACTION_INTERNAL_TYPE")
        if (denominator <= 0 or numerator.bit_length() > INPUT_BITS
                or denominator.bit_length() > INPUT_BITS):
            self.fail("REFERENCE_INPUT_BITS_OR_DENOMINATOR")
        if gcd(abs(numerator), denominator) != 1:
            self.fail("REFERENCE_NONCANONICAL_FRACTION")
        self.completed += 1
        return value

    def _operand(self, value: Fraction) -> None:
        if type(value) is not Fraction:
            self.fail("REFERENCE_INTERNAL_TYPE")
        numerator, denominator = value.numerator, value.denominator
        if (type(numerator) is not int or type(denominator) is not int
                or denominator <= 0):
            self.fail("REFERENCE_INTERNAL_FORM")
        if (numerator.bit_length() > RESULT_BITS
                or denominator.bit_length() > RESULT_BITS):
            self.fail("REFERENCE_RESULT_BITS")

    def compare(self, left: Fraction, right: Fraction, relation: str) -> bool:
        self._tick("compare")
        self._operand(left)
        self._operand(right)
        if relation == "eq":
            result = left == right
        elif relation == "le":
            result = left <= right
        elif relation == "lt":
            result = left < right
        else:
            self.fail("REFERENCE_RELATION")
        self.completed += 1
        return result

    def absolute(self, value: Fraction) -> Fraction:
        self._tick("abs")
        self._operand(value)
        result = abs(value)
        self._operand(result)
        self.completed += 1
        return result

    def binary(self, kind: str, left: Fraction, right: Fraction) -> Fraction:
        self._tick(kind)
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
                self.fail("REFERENCE_ZERO_DIVISOR")
            result = left / right
        else:
            self.fail("REFERENCE_OPERATION")
        self._operand(result)
        self.completed += 1
        return result

    def finish(self) -> ReferenceWork:
        self.checkpoint()
        receipt = self.snapshot()
        self.checkpoint()
        return receipt
