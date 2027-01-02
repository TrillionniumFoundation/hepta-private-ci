"""Exact, budgeted rational row updates; no numerical work runs at import."""
from fractions import Fraction
from functools import cmp_to_key
import json
import re

MAX_ELEMENTS = 256
MAX_INPUT_BITS = 256
MAX_VALUE_BITS = 4096
MAX_TEMP_BITS = 8192
MAX_ARITHMETIC_OPERATIONS = 100000
MAX_RECORD_BYTES = 4194304
MAX_RECORD_NODES = 32768
MAX_RECORD_DEPTH = 16
PROFILE = "python-fraction-bounded-active-set-v1"
ROW_SCHEMA = "hepta.waterfill-row-exact.v1"
STEP_SCHEMA = "hepta.probability-waterfill-step-exact.v1"
_LIMIT_ITEMS = (
    ("max_elements", MAX_ELEMENTS), ("max_input_bits", MAX_INPUT_BITS),
    ("max_value_bits", MAX_VALUE_BITS), ("max_temporary_bits", MAX_TEMP_BITS),
    ("max_arithmetic_operations", MAX_ARITHMETIC_OPERATIONS),
    ("max_record_bytes", MAX_RECORD_BYTES), ("max_record_nodes", MAX_RECORD_NODES),
    ("max_record_depth", MAX_RECORD_DEPTH),
)
_SIGNED = re.compile(r"(?:0|-[1-9][0-9]*|[1-9][0-9]*)\Z")
_POSITIVE = re.compile(r"[1-9][0-9]*\Z")
ZERO, ONE = Fraction(0), Fraction(1)


class WaterfillError(ValueError):
    def __init__(self, code, *, category="invalid_input", **details):
        super().__init__(code)
        self.category, self.code, self.details = category, code, details

    def to_record(self):
        return dict(schema="hepta.waterfill-refusal.v1", status="refused",
                    category=self.category, code=self.code, details=dict(self.details),
                    approximate_fallback=False)


class BudgetError(WaterfillError):
    def __init__(self, code, **details):
        super().__init__(code, category="budget", **details)


def _require(condition, code, **details):
    if not condition:
        category = "internal" if code.startswith("WF_INTERNAL_") else "invalid_input"
        raise WaterfillError(code, category=category, **details)


def _bits(value):
    return max(abs(value.numerator).bit_length(), value.denominator.bit_length())


def _input(value):
    if type(value) is Fraction:
        result = value
    elif type(value) is int:
        if abs(value).bit_length() > MAX_INPUT_BITS:
            raise BudgetError("WF_BUDGET_INPUT_BITS", limit=MAX_INPUT_BITS)
        result = Fraction(value)
    elif type(value) is dict:
        _require(len(value) == 2 and set(value) == {"numerator", "denominator"},
                 "WF_RATIONAL_RECORD_FIELDS")
        n, d = value["numerator"], value["denominator"]
        _require(type(n) is str and type(d) is str, "WF_RATIONAL_RECORD_STRINGS")
        if len(n) > 79 or len(d) > 78:
            raise BudgetError("WF_BUDGET_INPUT_BITS", limit=MAX_INPUT_BITS)
        _require(_SIGNED.fullmatch(n) is not None and _POSITIVE.fullmatch(d) is not None,
                 "WF_RATIONAL_DECIMAL")
        numerator, denominator = int(n), int(d)
        if max(abs(numerator).bit_length(), denominator.bit_length()) > MAX_INPUT_BITS:
            raise BudgetError("WF_BUDGET_INPUT_BITS", limit=MAX_INPUT_BITS)
        result = Fraction(numerator, denominator)
    else:
        raise WaterfillError("WF_EXACT_RATIONAL_REQUIRED")
    if _bits(result) > MAX_INPUT_BITS:
        raise BudgetError("WF_BUDGET_INPUT_BITS", limit=MAX_INPUT_BITS)
    return result


def _sequence(value, code):
    _require(type(value) in (list, tuple) and len(value) > 0, code)
    if len(value) > MAX_ELEMENTS:
        raise BudgetError("WF_BUDGET_ELEMENTS", limit=MAX_ELEMENTS, observed=len(value))
    return value


def _vector(value):
    return tuple(_input(x) for x in _sequence(value, "WF_VECTOR_SHAPE"))


def _matrix(value):
    rows = _sequence(value, "WF_MATRIX_SHAPE")
    first = _sequence(rows[0], "WF_MATRIX_SHAPE")
    width = len(first)
    if len(rows) * width > MAX_ELEMENTS:
        raise BudgetError("WF_BUDGET_ELEMENTS", limit=MAX_ELEMENTS, observed=len(rows)*width)
    for row in rows:
        _require(type(row) in (list, tuple) and len(row) == width, "WF_MATRIX_SHAPE")
    return tuple(tuple(_input(x) for x in row) for row in rows)


class _Arithmetic:
    def __init__(self):
        self.operations = 0
        self.peak = 1

    def check(self, value):
        size = _bits(value)
        if size > MAX_VALUE_BITS:
            raise BudgetError("WF_BUDGET_VALUE_BITS", limit=MAX_VALUE_BITS,
                              observed=size, arithmetic_operations=self.operations)
        self.peak = max(self.peak, size)
        return value

    def prepare(self, x, y, operation):
        self.check(x)
        self.check(y)
        self.operations += 1
        if self.operations > MAX_ARITHMETIC_OPERATIONS:
            raise BudgetError("WF_BUDGET_OPERATIONS", limit=MAX_ARITHMETIC_OPERATIONS,
                              observed=self.operations)
        nx, dx = abs(x.numerator).bit_length(), x.denominator.bit_length()
        ny, dy = abs(y.numerator).bit_length(), y.denominator.bit_length()
        if operation in ("add", "sub"):
            bound = max(max(nx+dy, ny+dx)+1, dx+dy)
        elif operation == "mul":
            bound = max(nx+ny, dx+dy)
        elif operation == "div":
            _require(y.numerator != 0, "WF_INTERNAL_ZERO_DIVISOR")
            bound = max(nx+dy, dx+ny)
        else:
            bound = max(nx+dy, ny+dx)
        if bound > MAX_TEMP_BITS:
            raise BudgetError("WF_BUDGET_TEMP_BITS", limit=MAX_TEMP_BITS, observed=bound,
                              arithmetic_operations=self.operations)

    def add(self, x, y):
        self.prepare(x, y, "add")
        return self.check(x+y)

    def sub(self, x, y):
        self.prepare(x, y, "sub")
        return self.check(x-y)

    def mul(self, x, y):
        self.prepare(x, y, "mul")
        return self.check(x*y)

    def div(self, x, y):
        self.prepare(x, y, "div")
        return self.check(x/y)

    def compare(self, x, y):
        self.prepare(x, y, "compare")
        left, right = x.numerator*y.denominator, y.numerator*x.denominator
        return (left > right) - (left < right)

    def total(self, values):
        result = ZERO
        for value in values:
            result = self.add(result, value)
        return result

    def receipt(self):
        return dict(scope="current-public-call", arithmetic_operations=self.operations,
                    value_bits_peak=self.peak, limits=dict(_LIMIT_ITEMS))


def _solve(a, ell, arithmetic):
    _require(len(a) == len(ell) and len(a) > 0, "WF_ROW_SHAPE")
    _require(all(x.numerator > 0 for x in a), "WF_A_POSITIVE")
    _require(all(x.numerator >= 0 for x in ell), "WF_LOWER_NONNEGATIVE")
    _require(arithmetic.compare(arithmetic.total(ell), ONE) < 0, "WF_LOWER_SUM")
    for value in a + ell:
        arithmetic.check(value)
    thresholds = [None if lower == ZERO else arithmetic.div(weight, lower)
                  for weight, lower in zip(a, ell)]

    def compare_indices(i, j):
        left, right = thresholds[i], thresholds[j]
        if left is None or right is None:
            order = 0 if left is None and right is None else (1 if left is None else -1)
        else:
            order = arithmetic.compare(left, right)
        return order if order else (i > j) - (i < j)

    order = sorted(range(len(a)), key=cmp_to_key(compare_indices))
    remaining_weight, floor_mass = arithmetic.total(a), ZERO
    for index in order:
        if thresholds[index] is None:
            break
        lagrange = arithmetic.div(remaining_weight, arithmetic.sub(ONE, floor_mass))
        if arithmetic.compare(lagrange, thresholds[index]) < 0:
            break
        floor_mass = arithmetic.add(floor_mass, ell[index])
        remaining_weight = arithmetic.sub(remaining_weight, a[index])
    _require(remaining_weight.numerator > 0 and arithmetic.compare(floor_mass, ONE) < 0,
             "WF_INTERNAL_ACTIVE_SET")
    lagrange = arithmetic.div(remaining_weight, arithmetic.sub(ONE, floor_mass))
    probabilities = []
    for weight, lower in zip(a, ell):
        free_value = arithmetic.div(weight, lagrange)
        probabilities.append(lower if arithmetic.compare(lower, free_value) >= 0 else free_value)
    b = tuple(probabilities)
    ratios = tuple(arithmetic.div(weight, value) for weight, value in zip(a, b))
    dual = tuple(arithmetic.sub(lagrange, ratio) for ratio in ratios)
    slack = tuple(arithmetic.sub(value, lower) for value, lower in zip(b, ell))
    stationarity = tuple(arithmetic.sub(arithmetic.sub(lagrange, ratio), multiplier)
                         for ratio, multiplier in zip(ratios, dual))
    complementarity = tuple(arithmetic.mul(multiplier, gap) for multiplier, gap in zip(dual, slack))
    simplex = arithmetic.sub(arithmetic.total(b), ONE)
    _require(lagrange.numerator > 0 and all(value.numerator > 0 for value in b)
             and all(value.numerator >= 0 for value in dual + slack)
             and simplex == ZERO and all(value == ZERO for value in stationarity + complementarity),
             "WF_INTERNAL_KKT")
    return dict(schema=ROW_SCHEMA, profile=PROFILE, probabilities=b,
                lagrange_multiplier=lagrange, dual_multipliers=dual,
                floor_indices=tuple(i for i, value in enumerate(b) if value == ell[i]),
                residuals=dict(simplex=simplex, lower_slacks=slack,
                               stationarity=stationarity, complementarity=complementarity),
                budget=arithmetic.receipt())


def solve_row(a, ell):
    """Return exact optimum and exact KKT certificate, or a structured refusal."""
    arithmetic = _Arithmetic()
    return _solve(_vector(a), _vector(ell), arithmetic)


def probability_step(B, C, c, delta):
    """One fixed-count update; zero-count rows are preserved, with no solver call."""
    old, counts = _matrix(B), _matrix(C)
    _require(len(old) == len(counts) and len(old[0]) == len(counts[0]), "WF_STEP_SHAPE")
    retention, floor = _input(c), _input(delta)
    arithmetic = _Arithmetic()
    _require(retention.numerator > 0 and arithmetic.compare(retention, ONE) < 0,
             "WF_RETENTION_RANGE")
    _require(floor.numerator > 0 and
             arithmetic.compare(arithmetic.mul(floor, Fraction(len(old[0]))), ONE) < 0,
             "WF_DELTA_RANGE")
    for row in old:
        _require(arithmetic.total(row) == ONE, "WF_PARENT_SIMPLEX")
        _require(all(arithmetic.compare(x, floor) >= 0 for x in row), "WF_PARENT_FLOOR")
    _require(all(x.numerator >= 0 for row in counts for x in row), "WF_COUNT_NONNEGATIVE")
    denominator = arithmetic.sub(ONE, retention)
    new, receipts = [], []
    for parent, row_counts in zip(old, counts):
        mass = arithmetic.total(row_counts)
        if mass == ZERO:
            new.append(parent)
            receipts.append(dict(status="zero-count-preserved", count_mass=ZERO, certificate=None))
            continue
        factor = arithmetic.div(arithmetic.mul(retention, mass), denominator)
        a = tuple(arithmetic.add(count, arithmetic.mul(factor, value))
                  for count, value in zip(row_counts, parent))
        retained = tuple(arithmetic.mul(retention, value) for value in parent)
        ell = tuple(floor if arithmetic.compare(floor, value) >= 0 else value for value in retained)
        certificate = _solve(a, ell, arithmetic)
        new.append(certificate["probabilities"])
        receipts.append(dict(status="updated", count_mass=mass, certificate=certificate))
    return dict(schema=STEP_SCHEMA, profile=PROFILE, c=retention, delta=floor,
                probabilities=tuple(new), rows=tuple(receipts), budget=arithmetic.receipt())


def to_record(result):
    """Serialize exact results with reduced rational records and bounded growth."""
    _require(type(result) is dict and result.get("schema") in (ROW_SCHEMA, STEP_SCHEMA),
             "WF_RESULT_SCHEMA")
    state = dict(nodes=0, bytes_bound=0)

    def charge(nodes=0, size=0):
        state["nodes"] += nodes
        state["bytes_bound"] += size
        if state["nodes"] > MAX_RECORD_NODES:
            raise BudgetError("WF_BUDGET_RECORD_NODES", limit=MAX_RECORD_NODES,
                              observed=state["nodes"])
        if state["bytes_bound"] > MAX_RECORD_BYTES:
            raise BudgetError("WF_BUDGET_RECORD_BYTES", limit=MAX_RECORD_BYTES,
                              observed=state["bytes_bound"])

    def convert(value, depth):
        if depth > MAX_RECORD_DEPTH:
            raise BudgetError("WF_BUDGET_RECORD_DEPTH", limit=MAX_RECORD_DEPTH, observed=depth)
        charge(nodes=1)
        if type(value) is Fraction:
            if _bits(value) > MAX_VALUE_BITS:
                raise BudgetError("WF_BUDGET_VALUE_BITS", limit=MAX_VALUE_BITS)
            n, d = str(value.numerator), str(value.denominator)
            charge(nodes=2, size=len(n)+len(d)+40)
            return dict(numerator=n, denominator=d)
        if value is None or type(value) is bool:
            charge(size=5)
            return value
        if type(value) is int:
            if abs(value).bit_length() > MAX_INPUT_BITS:
                raise BudgetError("WF_BUDGET_INPUT_BITS", limit=MAX_INPUT_BITS)
            charge(size=len(str(value))+1)
            return value
        if type(value) is str:
            if len(value) > 512:
                raise BudgetError("WF_BUDGET_RECORD_BYTES", limit=MAX_RECORD_BYTES)
            charge(size=6*len(value)+3)
            return value
        if type(value) in (tuple, list):
            if len(value) > MAX_RECORD_NODES:
                raise BudgetError("WF_BUDGET_RECORD_NODES", limit=MAX_RECORD_NODES)
            charge(size=len(value)+2)
            return [convert(item, depth+1) for item in value]
        if type(value) is dict:
            if len(value) > MAX_RECORD_NODES:
                raise BudgetError("WF_BUDGET_RECORD_NODES", limit=MAX_RECORD_NODES)
            charge(size=len(value)+2)
            converted = {}
            for key, item in value.items():
                _require(type(key) is str and len(key) <= 128, "WF_RESULT_KEY")
                charge(size=6*len(key)+3)
                converted[key] = convert(item, depth+1)
            return converted
        raise WaterfillError("WF_RESULT_VALUE_TYPE")

    record = convert(result, 0)
    size = len(json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())
    if size > MAX_RECORD_BYTES:
        raise BudgetError("WF_BUDGET_RECORD_BYTES", limit=MAX_RECORD_BYTES, observed=size)
    return record

