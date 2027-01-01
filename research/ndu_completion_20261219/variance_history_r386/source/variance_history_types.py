"""Exact finite-history types and bounded arithmetic; SOURCE_ONLY."""
from dataclasses import dataclass
from fractions import Fraction
from math import isqrt

ZERO = Fraction(0)
ONE = Fraction(1)
MAX_NODES = 128
MAX_ACTIONS = 8
MAX_OUTCOMES = 8
MAX_DEPTH = 6
INPUT_BITS = 256
WORK_BITS = 8192
MAX_CHECKED_OPERATIONS = 200000


@dataclass(frozen=True)
class Band:
    lo: Fraction
    hi: Fraction


@dataclass(frozen=True)
class Profile:
    beta: Fraction
    delta: Fraction
    slope: Fraction
    payoff: Band
    sqrt_bits: int = 48


@dataclass(frozen=True)
class Outcome:
    label: str
    child: str
    probability: Band
    discount: Band
    cost: Band
    spent: int


@dataclass(frozen=True)
class Action:
    label: str
    reservation: int
    outcomes: tuple
    rate: Band
    stop: object = None


@dataclass(frozen=True)
class History:
    prefix: tuple
    budget: int
    domain: Band
    terminal: object
    actions: tuple
    baseline: object


@dataclass(frozen=True)
class Setup:
    common_cost: Band
    incremental_candidate_cost: Band
    stage: str = "BEFORE_COMMON_AFFINE_SETUP_H"


@dataclass(frozen=True)
class Problem:
    objective_id: str
    epoch_id: str
    clock_id: str
    tariff_id: str
    information: str
    horizon: int
    root: str
    histories: dict
    profile: Profile
    setup: object = None


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact(value, name, limit=INPUT_BITS):
    require(type(value) is Fraction, name + ": exact Fraction required")
    require(max(abs(value.numerator).bit_length(),
                value.denominator.bit_length()) <= limit,
            name + ": rational bit limit")
    return value


def band(value, name):
    require(type(value) is Band, name + ": Band required")
    exact(value.lo, name + ".lo")
    exact(value.hi, name + ".hi")
    require(value.lo <= value.hi, name + ": reversed band")


def ident(value, name):
    require(type(value) is str and 0 < len(value) <= 64,
            name + ": bounded nonempty identifier")
    require(all(32 <= ord(c) <= 126 for c in value),
            name + ": printable ASCII identifier")


def wire(value):
    if type(value) is Fraction:
        return [str(value.numerator), str(value.denominator)]
    if type(value) is Band:
        return {"lo": wire(value.lo), "hi": wire(value.hi)}
    if isinstance(value, (list, tuple)):
        return [wire(x) for x in value]
    if type(value) is dict:
        return {k: wire(v) for k, v in value.items()}
    if value is None or type(value) in (str, int, bool):
        return value
    raise ValueError("unsupported report value")


class Arithmetic:
    def __init__(self, journal):
        self.journal = journal
        self.operations = 0
        self.max_bits = 0
        self.sqrt_started = 0
        self.sqrt_returned = 0

    def _tick(self):
        self.operations += 1
        self.journal["checked_operations"] = self.operations
        require(self.operations <= MAX_CHECKED_OPERATIONS,
                "checked arithmetic operation limit")

    def integer(self, value):
        self.max_bits = max(self.max_bits, abs(value).bit_length())
        self.journal["maximum_integer_bits"] = self.max_bits
        require(self.max_bits <= WORK_BITS, "working integer bit limit")
        return value

    def q(self, value):
        self._tick()
        self.integer(value.numerator)
        self.integer(value.denominator)
        return value

    def add(self, a, b):
        return self.q(a + b)

    def sub(self, a, b):
        return self.q(a - b)

    def mul(self, a, b):
        return self.q(a * b)

    def div(self, a, b):
        require(b != ZERO, "zero arithmetic divisor")
        return self.q(a / b)

    def total(self, values):
        result = ZERO
        for value in values:
            result = self.add(result, value)
        return result

    def root(self, value, bits, label):
        require(value >= ZERO, "negative square-root input")
        row = {"label": label, "radicand": wire(value),
               "bits": bits, "status": "STARTED"}
        self.journal["roots"].append(row)
        self._tick()
        scaled = self.integer(value.numerator << (2 * bits))
        denominator = value.denominator
        quotient = self.integer(scaled // denominator)
        row["integer_quotient"] = str(quotient)
        self.sqrt_started += 1
        self.journal["isqrt_started"] = self.sqrt_started
        k = isqrt(quotient)
        self.sqrt_returned += 1
        self.journal["isqrt_returned"] = self.sqrt_returned
        row["integer_root"] = str(k)
        square = self.integer(k * k * denominator)
        next_square = self.integer((k + 1) * (k + 1) * denominator)
        require(square <= scaled < next_square, "integer root enclosure")
        lower = self.q(Fraction(k, 1 << bits))
        upper = lower if square == scaled else self.q(Fraction(k + 1, 1 << bits))
        result = Band(lower, upper)
        row.update({"scaled_numerator": str(scaled),
                    "scaled_lower_square": str(square),
                    "scaled_next_square": str(next_square),
                    "result": wire(result), "status": "COMPLETE"})
        return result


def product(a, b, arithmetic):
    values = [arithmetic.mul(x, y)
              for x in (a.lo, a.hi) for y in (b.lo, b.hi)]
    return Band(min(values), max(values))


def square(a, arithmetic):
    lo2 = arithmetic.mul(a.lo, a.lo)
    hi2 = arithmetic.mul(a.hi, a.hi)
    return Band(ZERO if a.lo <= ZERO <= a.hi else min(lo2, hi2),
                max(lo2, hi2))


def intersect(a, b):
    result = Band(max(a.lo, b.lo), min(a.hi, b.hi))
    require(result.lo <= result.hi, "empty interval intersection")
    return result


def extremum(probabilities, coefficients, maximize, arithmetic, rows, label):
    row = {"label": label, "maximize": maximize,
           "coefficients": wire(coefficients), "status": "STARTED"}
    rows.append(row)
    require(len(probabilities) == len(coefficients) > 0, "LP dimensions")
    point = [p.lo for p in probabilities]
    remaining = arithmetic.sub(ONE, arithmetic.total(point))
    row["initial_remaining"] = wire(remaining)
    row["allocations"] = []
    require(remaining >= ZERO, "LP lower mass")
    order = sorted(range(len(point)), key=lambda i: coefficients[i],
                   reverse=maximize)
    for index in order:
        room = arithmetic.sub(probabilities[index].hi, point[index])
        amount = min(room, remaining)
        require(amount >= ZERO, "LP negative room")
        point[index] = arithmetic.add(point[index], amount)
        remaining = arithmetic.sub(remaining, amount)
        row["allocations"].append({"index": index, "amount": wire(amount)})
    require(remaining == ZERO, "LP upper mass")
    value = arithmetic.total(arithmetic.mul(p, v)
                             for p, v in zip(point, coefficients))
    row.update({"point": wire(point), "value": wire(value),
                "status": "COMPLETE"})
    return value


def event_payoff(outcome, continuation, arithmetic):
    discounted = product(outcome.discount, continuation, arithmetic)
    return Band(arithmetic.sub(discounted.lo, outcome.cost.hi),
                arithmetic.sub(discounted.hi, outcome.cost.lo))
