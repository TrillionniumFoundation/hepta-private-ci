"""One-use, caller-held partial work; no I/O, roots, or model calls."""

from fractions import Fraction
from math import gcd
from time import monotonic_ns

INPUT_BITS = 512
INTERMEDIATE_BITS = 8192
MAX_OPERATIONS = 128
MAX_SECONDS_NS = 5_000_000_000


class GapError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class GapDeadline(TimeoutError):
    code = "DEADLINE"


class GapWork:
    def __init__(self, *, deadline_ns, operation_limit=MAX_OPERATIONS, checkpoint=None):
        if type(deadline_ns) is not int or not 0 <= deadline_ns < 2**64:
            raise GapError("DEADLINE_CONFIG")
        if type(operation_limit) is not int or not 1 <= operation_limit <= MAX_OPERATIONS:
            raise GapError("BUDGET_CONFIG")
        if checkpoint is not None and not callable(checkpoint):
            raise GapError("CHECKPOINT_CONFIG")
        self.started_ns = monotonic_ns()
        self.deadline_ns = min(deadline_ns, self.started_ns + MAX_SECONDS_NS)
        self.operation_limit = operation_limit
        self._hook = checkpoint
        self.public_attempts = 0
        self.public_returns = 0
        self.attempts = 0
        self.completed = 0
        self.by_kind = {}
        self.trace = []
        self.pending = None
        self.admitted_input = None
        self.provisional_result = None
        self.primary = None
        self.secondary = []
        self.expired = False
        self.status = "NEW"
        self.checkpoint_attempts = 0
        self.checkpoint_completed = 0
        self.last_clock_ns = self.started_ns

    def claim(self):
        self.public_attempts += 1
        if self.public_attempts != 1:
            raise GapError("WORK_REUSED")
        self.status = "ENTERED"

    def check(self, stage):
        self.checkpoint_attempts += 1
        self.last_clock_ns = monotonic_ns()
        if self.expired or self.last_clock_ns >= self.deadline_ns:
            self.expired = True
            raise GapDeadline(stage)
        if self._hook is not None:
            try:
                self._hook(stage)
            except BaseException:
                try:
                    self.last_clock_ns = monotonic_ns()
                    self.expired |= self.last_clock_ns >= self.deadline_ns
                except BaseException as secondary:
                    self.secondary.append(secondary)
                raise
        self.last_clock_ns = monotonic_ns()
        if self.last_clock_ns >= self.deadline_ns:
            self.expired = True
            raise GapDeadline(stage)
        self.checkpoint_completed += 1

    def perform(self, kind, stage, function, operands=()):
        self.attempts += 1
        self.pending = (kind, stage)
        if self.attempts > self.operation_limit:
            raise GapError("OPERATION_BUDGET")
        self.check(stage + ":before")
        result = function()
        self.trace.append((kind, stage, operands, result))
        self.completed += 1
        self.by_kind[kind] = self.by_kind.get(kind, 0) + 1
        self.pending = None
        self.check(stage + ":after")
        return result

    def fail(self, primary):
        self.primary = primary
        self.status = "FAILED"


def _bits(number):
    return abs(number).bit_length()


def _width(numerator_bits, denominator_bits):
    if max(numerator_bits, denominator_bits) > INTERMEDIATE_BITS:
        raise GapError("INTERMEDIATE_BITS")


def _fraction(number, cap):
    if type(number) is not Fraction:
        raise GapError("FRACTION_TYPE")
    n, d = number.numerator, number.denominator
    if type(n) is not int or type(d) is not int:
        raise GapError("FRACTION_TYPE")
    if max(_bits(n), _bits(d)) > cap:
        raise GapError("INPUT_BITS" if cap == INPUT_BITS else "INTERMEDIATE_BITS")
    if d <= 0 or gcd(abs(n), d) != 1:
        raise GapError("FRACTION_CANONICAL")
    return number


def fraction_input(work, stage, value):
    return work.perform("input", stage, lambda: _fraction(value, INPUT_BITS))


def calculate(work, kind, left, right, stage):
    def operation():
        _fraction(left, INTERMEDIATE_BITS)
        _fraction(right, INTERMEDIATE_BITS)
        a, b = left.numerator, left.denominator
        c, d = right.numerator, right.denominator
        if kind == "mul":
            first, second = gcd(abs(a), d), gcd(abs(c), b)
            a, d, c, b = a // first, d // first, c // second, b // second
            _width(_bits(a) + _bits(c), _bits(b) + _bits(d))
            result = Fraction(a * c, b * d)
        elif kind in ("add", "sub"):
            common = gcd(b, d)
            lb, rd = b // common, d // common
            _width(max(_bits(a) + _bits(rd), _bits(c) + _bits(lb)) + 1,
                   _bits(lb) + _bits(d))
            numerator = a * rd + c * lb if kind == "add" else a * rd - c * lb
            result = Fraction(numerator, lb * d)
        else:
            raise GapError("INTERNAL_OPERATION")
        return _fraction(result, INTERMEDIATE_BITS)
    return work.perform(kind, stage, operation, (left, right))


def compare(work, left, right, stage):
    def operation():
        _fraction(left, INTERMEDIATE_BITS)
        _fraction(right, INTERMEDIATE_BITS)
        a, b = left.numerator, left.denominator
        c, d = right.numerator, right.denominator
        common = gcd(b, d)
        lb, rd = b // common, d // common
        _width(max(_bits(a) + _bits(rd), _bits(c) + _bits(lb)), 1)
        l, r = a * rd, c * lb
        return (l > r) - (l < r)
    return work.perform("compare", stage, operation, (left, right))
