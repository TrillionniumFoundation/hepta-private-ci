"""Budgeted exact rational primitives for the separate finite_interval_v1 profile.

No scientific work runs at import. Counts describe explicit wrapper operations,
not Python instructions, bit complexity, input authenticity, or native credit.
"""
from dataclasses import dataclass
from fractions import Fraction as F

PROFILE = "semantic-exponential-finite-interval-v1"
MAX_K = MAX_V = MAX_D = 8
MAX_N = 16
INPUT_BITS, SAVED_BITS, WORK_BITS, TEMP_BITS = 256, 4096, 65536, 131074
MAX_GRID_BITS, MAX_SERIES_TERMS = 2048, 4096
MAX_WORK, MAX_UPDATES = 2000000, 64
MAX_BYTES, MAX_TOTAL_BYTES = 1048576, 16777216
ZERO, ONE, TWO = F(0), F(1), F(2)


@dataclass(frozen=True)
class Field:
    H: tuple
    beta: tuple
    B: tuple
    T: F
    sigma: F
    nu: F
    delta: F


@dataclass(frozen=True)
class Task:
    xs: tuple
    labels: tuple
    weights: tuple
    box: tuple
    c: F
    retention: F
    epsilon: F


@dataclass(frozen=True)
class Interval:
    lo: F
    hi: F


class FiniteRefusal(ValueError):
    def __init__(self, code, budget, category="input", details=None):
        super().__init__(code)
        self.code, self.category, self.details = code, category, details
        self.receipt = budget.record()


def bits(value):
    if type(value) is F:
        return max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    if type(value) is int:
        return abs(value).bit_length()
    raise TypeError("only exact Fraction or int has a rational bit budget")


class Budget:
    def __init__(self, limit=1000000):
        if type(limit) is not int or not 1 <= limit <= MAX_WORK:
            raise ValueError("work limit must be an int in the fixed profile")
        self.limit = limit
        self.attempts = self.admitted = self.computed = self.returned = 0
        self.refusals = self.peak_bits = self.peak_predicted_bits = 0
        self.peak_requested_bits = 0
        self.last_operation, self.last_requested_bits = None, None
        self.bytes_admitted = self.bytes_completed = 0
        self.categories = {}

    def record(self):
        return {
            "limit": self.limit, "attempts": self.attempts,
            "admitted": self.admitted, "computed": self.computed,
            "returned": self.returned, "refusals": self.refusals,
            "peak_bits": self.peak_bits,
            "peak_predicted_bits": self.peak_predicted_bits,
            "peak_requested_bits": self.peak_requested_bits,
            "last_operation": self.last_operation, "last_requested_bits": self.last_requested_bits,
            "bytes_admitted": self.bytes_admitted,
            "bytes_completed": self.bytes_completed,
            "categories": {k: dict(v) for k, v in self.categories.items()},
        }

    def refuse(self, code, category="input", details=None):
        self.refusals += 1
        raise FiniteRefusal(code, self, category, details)

    def _start(self, name, predicted=0):
        self.attempts += 1
        self.last_operation, self.last_requested_bits = name, predicted
        self.peak_requested_bits = max(self.peak_requested_bits, predicted)
        entry = self.categories.setdefault(
            name, {"attempted": 0, "admitted": 0, "computed": 0, "returned": 0})
        entry["attempted"] += 1
        if self.admitted >= self.limit:
            self.refuse("work_limit", "budget")
        if predicted > TEMP_BITS:
            self.refuse("predicted_temporary_bits", "budget", {"requested": predicted, "maximum": TEMP_BITS})
        self.peak_predicted_bits = max(self.peak_predicted_bits, predicted)
        self.admitted += 1
        entry["admitted"] += 1

    def _finish(self, name, value):
        self.computed += 1
        self.categories[name]["computed"] += 1
        if type(value) in (F, int):
            size = bits(value)
            self.peak_bits = max(self.peak_bits, size)
            if size > WORK_BITS:
                self.refuse("working_result_bits", "budget")
        self.returned += 1
        self.categories[name]["returned"] += 1
        return value

    def check(self, condition, code, category="input", details=None):
        self._start("check")
        self.computed += 1
        self.categories["check"]["computed"] += 1
        if condition is not True:
            self.refuse(code, category, details)
        self.returned += 1
        self.categories["check"]["returned"] += 1

    def number(self, value, cap=WORK_BITS):
        self._start("number")
        self.computed += 1
        self.categories["number"]["computed"] += 1
        if type(value) is not F:
            self.refuse("explicit_fraction_required")
        size = bits(value)
        self.peak_bits = max(self.peak_bits, size)
        if size > cap:
            self.refuse("number_bits", "budget")
        self.returned += 1
        self.categories["number"]["returned"] += 1
        return value

    def fraction(self, numerator, denominator=1):
        self.check(type(numerator) is int and type(denominator) is int,
                   "integer_fraction_parts")
        self._start("fraction", max(bits(numerator), bits(denominator)))
        if denominator == 0:
            self.refuse("zero_denominator")
        return self._finish("fraction", F(numerator, denominator))

    def _operands(self, a, b):
        if type(a) is not F or type(b) is not F:
            self.refuse("rational_operand_type")
        self.check(max(bits(a), bits(b)) <= WORK_BITS,
                   "rational_operand_bits", "budget")
        return 2 * max(bits(a), bits(b)) + 2

    def add(self, a, b):
        self._start("add", self._operands(a, b))
        return self._finish("add", a + b)

    def sub(self, a, b):
        self._start("subtract", self._operands(a, b))
        return self._finish("subtract", a - b)

    def mul(self, a, b):
        self._start("multiply", self._operands(a, b))
        return self._finish("multiply", a * b)

    def div(self, a, b):
        self._start("divide", self._operands(a, b))
        if b == 0:
            self.refuse("zero_denominator")
        return self._finish("divide", a / b)

    def neg(self, a):
        self.number(a)
        self._start("negate", bits(a))
        return self._finish("negate", -a)

    def absolute(self, a):
        self.number(a)
        self._start("absolute", bits(a))
        return self._finish("absolute", abs(a))

    def cmp(self, a, b):
        self._start("compare", self._operands(a, b))
        return self._finish("compare", (a > b) - (a < b))

    def floor(self, a):
        self.number(a)
        self._start("floor", bits(a))
        return self._finish("floor", a.numerator // a.denominator)

    def ceil(self, a):
        self.number(a)
        self._start("ceil", bits(a) + 1)
        return self._finish("ceil", -((-a.numerator) // a.denominator))

    def power_two(self, exponent, cap=MAX_GRID_BITS):
        self.check(type(exponent) is int and 0 <= exponent <= cap,
                   "power_two_exponent", "budget")
        self._start("power_two", exponent + 1)
        return self._finish("power_two", 1 << exponent)

    def total(self, values):
        result = ZERO
        for value in values:
            result = self.add(result, value)
        return result

    def dot(self, left, right):
        self.check(len(left) == len(right), "dot_shape")
        return self.total(self.mul(a, b) for a, b in zip(left, right))

    def minimum(self, values):
        seq = tuple(values)
        self.check(bool(seq), "empty_minimum")
        result = seq[0]
        for value in seq[1:]:
            if self.cmp(value, result) < 0:
                result = value
        return result

    def maximum(self, values):
        seq = tuple(values)
        self.check(bool(seq), "empty_maximum")
        result = seq[0]
        for value in seq[1:]:
            if self.cmp(value, result) > 0:
                result = value
        return result

    def reserve_bytes(self, amount):
        self.check(type(amount) is int and 0 <= amount <= MAX_BYTES + 1,
                   "single_bytes_limit", "budget")
        self.check(self.bytes_admitted + amount <= MAX_TOTAL_BYTES,
                   "total_bytes_limit", "budget")
        self.bytes_admitted += amount

    def complete_bytes(self, amount):
        self.bytes_completed += amount


def interval(lo, hi, b):
    b.check(b.cmp(lo, hi) <= 0, "interval_order")
    return Interval(lo, hi)


def iadd(a, c, b):
    return Interval(b.add(a.lo, c.lo), b.add(a.hi, c.hi))


def isub(a, c, b):
    return Interval(b.sub(a.lo, c.hi), b.sub(a.hi, c.lo))


def iscale(a, scale, b):
    if b.cmp(scale, ZERO) >= 0:
        return Interval(b.mul(a.lo, scale), b.mul(a.hi, scale))
    return Interval(b.mul(a.hi, scale), b.mul(a.lo, scale))


def positive_ratio(numerator, denominator, b):
    b.check(b.cmp(numerator.lo, ZERO) >= 0, "negative_ratio_numerator")
    b.check(b.cmp(denominator.lo, ZERO) > 0, "nonpositive_ratio_denominator")
    return Interval(b.div(numerator.lo, denominator.hi),
                    b.div(numerator.hi, denominator.lo))


def isum(values, b):
    result = Interval(ZERO, ZERO)
    for value in values:
        result = iadd(result, value, b)
    return result


def midpoint(a, b):
    return b.div(b.add(a.lo, a.hi), TWO)


def radius(a, b):
    return b.div(b.sub(a.hi, a.lo), TWO)


def unit_clip(a, b):
    return interval(b.maximum((ZERO, a.lo)), b.minimum((ONE, a.hi)), b)


def budget_only(budget):
    if type(budget) is not Budget:
        raise TypeError("explicit finite_interval_v1 Budget required")
    return budget
