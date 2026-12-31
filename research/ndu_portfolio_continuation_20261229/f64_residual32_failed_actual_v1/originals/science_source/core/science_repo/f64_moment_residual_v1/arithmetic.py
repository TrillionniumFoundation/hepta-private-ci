"""Bounded exact rational primitives; no numerical code runs on import."""
from dataclasses import dataclass
from fractions import Fraction
from time import monotonic_ns

NORMAL_BITS = 524288
RAW_BITS = 1048576
MAX_OPERATIONS = 4096
MAX_DURATION_NS = 5000000000


@dataclass(frozen=True)
class WorkReceipt:
    attempts: int
    completed: int
    operation_limit: int | None
    deadline_ns: int | None
    elapsed_ns: int
    expired: bool
    by_kind: tuple


class ResidualError(Exception):
    def __init__(self, code, work):
        self.code = code
        self.work = work
        super().__init__(code)


class ResidualDeadline(TimeoutError):
    def __init__(self, work):
        self.code = "DEADLINE"
        self.work = work
        super().__init__(self.code)


class Work:
    def __init__(self, deadline_ns, operation_limit):
        self.start = monotonic_ns()
        self.deadline = None
        self.limit = None
        self.attempts = 0
        self.completed = 0
        self.expired = False
        self.kinds = {}
        if type(operation_limit) is not int or not 1 <= operation_limit <= MAX_OPERATIONS:
            self.fail("OPERATION_LIMIT_DOMAIN")
        self.limit = operation_limit
        if type(deadline_ns) is not int or not 0 <= deadline_ns < 1 << 63:
            self.fail("DEADLINE_DOMAIN")
        self.deadline = deadline_ns
        if deadline_ns > self.start + MAX_DURATION_NS:
            self.fail("DEADLINE_TOO_DISTANT")

    def snapshot(self):
        return WorkReceipt(self.attempts, self.completed, self.limit, self.deadline,
                           max(0, monotonic_ns() - self.start), self.expired,
                           tuple(sorted(self.kinds.items())))

    def fail(self, code):
        raise ResidualError(code, self.snapshot())

    def time_gate(self):
        if self.expired or monotonic_ns() >= self.deadline:
            self.expired = True
            raise ResidualDeadline(self.snapshot())

    def begin(self, kind):
        self.attempts += 1
        self.kinds[kind] = self.kinds.get(kind, 0) + 1
        self.time_gate()
        if self.attempts > self.limit:
            self.fail("OPERATION_LIMIT")

    def done(self):
        self.completed += 1
        self.time_gate()

    def check(self, condition, code):
        self.begin("admission")
        if not condition:
            self.fail(code)
        self.done()

    def finish(self):
        self.begin("finish")
        self.done()
        return self.snapshot()


class Arithmetic:
    def __init__(self, work):
        self.work = work

    def _int(self, value, cap):
        if type(value) is not int or abs(value).bit_length() > cap:
            self.work.fail("INTEGER_BITS")

    def _q(self, value):
        if type(value) is not Fraction:
            self.work.fail("RATIONAL_TYPE")
        self._int(value.numerator, NORMAL_BITS)
        self._int(value.denominator, NORMAL_BITS)

    def _result(self, numerator, denominator):
        self._int(numerator, RAW_BITS)
        self._int(denominator, RAW_BITS)
        if denominator == 0:
            self.work.fail("ZERO_DENOMINATOR")
        value = Fraction(numerator, denominator)
        self._q(value)
        self.work.done()
        return value

    def rational(self, numerator, denominator=1):
        self.work.begin("rational")
        return self._result(numerator, denominator)

    def add(self, left, right):
        self.work.begin("add")
        self._q(left)
        self._q(right)
        n1, d1 = left.numerator, left.denominator
        n2, d2 = right.numerator, right.denominator
        if max(abs(n1).bit_length() + d2.bit_length(),
               abs(n2).bit_length() + d1.bit_length()) + 1 > RAW_BITS:
            self.work.fail("RAW_BITS")
        if d1.bit_length() + d2.bit_length() > RAW_BITS:
            self.work.fail("RAW_BITS")
        return self._result(n1 * d2 + n2 * d1, d1 * d2)

    def negate(self, value):
        self.work.begin("negate")
        self._q(value)
        return self._result(-value.numerator, value.denominator)

    def subtract(self, left, right):
        return self.add(left, self.negate(right))

    def multiply(self, left, right):
        self.work.begin("multiply")
        self._q(left)
        self._q(right)
        if (abs(left.numerator).bit_length() + abs(right.numerator).bit_length() > RAW_BITS
                or left.denominator.bit_length() + right.denominator.bit_length() > RAW_BITS):
            self.work.fail("RAW_BITS")
        return self._result(left.numerator * right.numerator,
                            left.denominator * right.denominator)

    def divide(self, left, right):
        self.work.begin("divide")
        self._q(left)
        self._q(right)
        if right.numerator == 0:
            self.work.fail("ZERO_DENOMINATOR")
        if (abs(left.numerator).bit_length() + right.denominator.bit_length() > RAW_BITS
                or left.denominator.bit_length() + abs(right.numerator).bit_length() > RAW_BITS):
            self.work.fail("RAW_BITS")
        return self._result(left.numerator * right.denominator,
                            left.denominator * right.numerator)

    def compare(self, left, right):
        self.work.begin("compare")
        self._q(left)
        self._q(right)
        if (abs(left.numerator).bit_length() + right.denominator.bit_length() > RAW_BITS
                or abs(right.numerator).bit_length() + left.denominator.bit_length() > RAW_BITS):
            self.work.fail("RAW_BITS")
        a = left.numerator * right.denominator
        b = right.numerator * left.denominator
        result = (a > b) - (a < b)
        self.work.done()
        return result

    def absolute(self, value):
        self.work.begin("absolute")
        self._q(value)
        return self._result(abs(value.numerator), value.denominator)

    def minimum(self, left, right):
        return left if self.compare(left, right) <= 0 else right

    def maximum(self, left, right):
        return left if self.compare(left, right) >= 0 else right
