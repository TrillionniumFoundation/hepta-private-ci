"""Bounded, libm-free outward Gaussian probability reference (candidate v1).

All public numeric inputs are exact Fraction values. Field inputs are dyadic;
normalized counts may be general rational numbers. No model or file is loaded.
The budget counts declared work units, not every Python or CPU instruction.
"""
from dataclasses import dataclass, field as dc_field
from fractions import Fraction as F

PRECISION = 192
SCALE = 1 << PRECISION
TAYLOR_DEGREE = 48
MAX_ARGUMENT = F(1 << 16)
MAX_SQUARINGS = 17
MAX_INPUT_BITS = 256
MAX_RATIONAL_BITS = 8192
MAX_WORK = 2_000_000
MAX_BASIS, MAX_DIM, MAX_CLASSES, MAX_ROWS = 64, 32, 32, 256


class ReferenceRefusal(ValueError):
    """A declared input, arithmetic, or resource condition was not met."""


@dataclass
class Budget:
    limit: int = MAX_WORK
    used: int = 0
    categories: dict = dc_field(default_factory=dict)

    def __post_init__(self):
        if type(self.limit) is not int or not 1 <= self.limit <= MAX_WORK:
            raise ReferenceRefusal("invalid work limit")

    def charge(self, name, units=1):
        if self.used + units > self.limit:
            raise ReferenceRefusal("work limit exceeded")
        self.used += units
        self.categories[name] = self.categories.get(name, 0) + units

    def record(self):
        return {"used": self.used, "limit": self.limit,
                "categories": dict(sorted(self.categories.items())),
                "primitive_instruction_count": False}


@dataclass(frozen=True)
class Bounds:
    lo: F
    hi: F

    def __post_init__(self):
        if type(self.lo) is not F or type(self.hi) is not F or self.lo > self.hi:
            raise ReferenceRefusal("invalid exact bounds")


@dataclass(frozen=True)
class GaussianField:
    centers: tuple
    masses: tuple
    coefficients: tuple
    width: F


def _checked(q, budget):
    budget.charge("rational_operation")
    if type(q) is not F:
        raise ReferenceRefusal("expected exact Fraction")
    if max(abs(q.numerator).bit_length(), q.denominator.bit_length()) > MAX_RATIONAL_BITS:
        raise ReferenceRefusal("rational bit limit exceeded")
    return q


def _add(a, b, budget):
    return _checked(a + b, budget)


def _mul(a, b, budget):
    return _checked(a * b, budget)


def _div(a, b, budget):
    if b == 0:
        raise ReferenceRefusal("zero divisor")
    return _checked(a / b, budget)


def _dyadic(q, name, budget, positive=False, nonnegative=False):
    budget.charge("input_value")
    if type(q) is not F:
        raise ReferenceRefusal(name + ": expected Fraction")
    if max(abs(q.numerator).bit_length(), q.denominator.bit_length()) > MAX_INPUT_BITS:
        raise ReferenceRefusal(name + ": input bit limit")
    if q.denominator & (q.denominator - 1):
        raise ReferenceRefusal(name + ": expected dyadic input")
    if positive and q <= 0 or nonnegative and q < 0:
        raise ReferenceRefusal(name + ": sign condition")
    return q


def _validate_field(spec, budget):
    if type(spec) is not GaussianField:
        raise ReferenceRefusal("expected GaussianField")
    if any(type(x) is not tuple for x in (spec.centers, spec.masses, spec.coefficients)):
        raise ReferenceRefusal("field arrays must be tuples")
    k = len(spec.centers)
    if not 1 <= k <= MAX_BASIS or len(spec.masses) != k or len(spec.coefficients) != k:
        raise ReferenceRefusal("basis shape")
    if any(type(x) is not tuple for x in spec.centers + spec.coefficients):
        raise ReferenceRefusal("field rows must be tuples")
    d, v = len(spec.centers[0]), len(spec.coefficients[0])
    if not 1 <= d <= MAX_DIM or not 1 <= v <= MAX_CLASSES:
        raise ReferenceRefusal("dimension or class shape")
    for row in spec.centers:
        if len(row) != d:
            raise ReferenceRefusal("center shape")
        for x in row:
            _dyadic(x, "center", budget)
    for a in spec.masses:
        _dyadic(a, "mass", budget, positive=True)
    for row in spec.coefficients:
        if len(row) != v:
            raise ReferenceRefusal("coefficient shape")
        for x in row:
            _dyadic(x, "coefficient", budget, positive=True)
    _dyadic(spec.width, "width", budget, positive=True)
    return k, d, v


def _validate_x(x, d, budget):
    if type(x) is not tuple or len(x) != d:
        raise ReferenceRefusal("query shape")
    for item in x:
        _dyadic(item, "query", budget)


def _ceil_div(a, b):
    return (a + b - 1) // b


def _floor_grid(q, budget):
    if q < 0:
        raise ReferenceRefusal("negative grid quantity")
    budget.charge("grid_round")
    return (q.numerator * SCALE) // q.denominator


def _ceil_grid(q, budget):
    if q < 0:
        raise ReferenceRefusal("negative grid quantity")
    budget.charge("grid_round")
    return _ceil_div(q.numerator * SCALE, q.denominator)


def exp_negative_bounds(argument, budget=None):
    """Return outward bounds for exp(-argument), for 0 <= argument <= 2**16."""
    budget = Budget() if budget is None else budget
    r = _checked(argument, budget)
    if not 0 <= r <= MAX_ARGUMENT:
        raise ReferenceRefusal("exponential argument domain")
    if r == 0:
        return Bounds(F(1), F(1))
    reduced, squarings = r, 0
    while reduced > F(1, 2):
        budget.charge("argument_halving")
        reduced = _div(reduced, F(2), budget)
        squarings += 1
        if squarings > MAX_SQUARINGS:
            raise ReferenceRefusal("squaring count")
    ul, uh = _floor_grid(reduced, budget), _ceil_grid(reduced, budget)
    if not 0 <= ul <= uh <= SCALE // 2:
        raise ReferenceRefusal("reduced argument enclosure")
    term_lo = term_hi = sum_lo = sum_hi = SCALE
    for n in range(1, TAYLOR_DEGREE + 1):
        budget.charge("positive_taylor_term")
        term_lo = (term_lo * ul) // (SCALE * n)
        term_hi = _ceil_div(term_hi * uh, SCALE * n)
        sum_lo += term_lo
        sum_hi += term_hi
    budget.charge("positive_taylor_tail")
    next_hi = _ceil_div(term_hi * uh, SCALE * (TAYLOR_DEGREE + 1))
    # Subsequent term ratios are <= 1/2, so the remaining positive tail
    # is at most twice its first term. This bound also covers u=0.
    upper_sum = sum_hi + 2 * next_hi
    budget.charge("reciprocal_grid", 2)
    lo = (SCALE * SCALE) // upper_sum
    hi = min(SCALE, _ceil_div(SCALE * SCALE, sum_lo))
    for _ in range(squarings):
        budget.charge("outward_square")
        lo = (lo * lo) // SCALE
        hi = min(SCALE, _ceil_div(hi * hi, SCALE))
    return Bounds(F(lo, SCALE), F(hi, SCALE))


def _basis_terms(spec, x, budget):
    distances = []
    twice_width = _mul(F(2), spec.width, budget)
    for center in spec.centers:
        squared = F(0)
        for value, coordinate in zip(x, center):
            diff = _add(value, -coordinate, budget)
            squared = _add(squared, _mul(diff, diff, budget), budget)
        distances.append(_div(squared, twice_width, budget))
    minimum = min(distances)
    out = []
    for a, distance in zip(spec.masses, distances):
        delta = _add(distance, -minimum, budget)
        bound = exp_negative_bounds(delta, budget)
        out.append(Bounds(_mul(a, bound.lo, budget), _mul(a, bound.hi, budget)))
    return tuple(out)


def _sum_bounds(bounds, budget):
    lo = hi = F(0)
    for item in bounds:
        lo = _add(lo, item.lo, budget)
        hi = _add(hi, item.hi, budget)
    return Bounds(lo, hi)


def _normalize_nonnegative(bounds, budget):
    total = _sum_bounds(bounds, budget)
    if total.lo <= 0:
        raise ReferenceRefusal("positive denominator lower bound unavailable")
    answer = []
    for item in bounds:
        if item.lo < 0:
            raise ReferenceRefusal("negative probability numerator")
        lo = _floor_grid(_div(item.lo, total.hi, budget), budget)
        hi = min(SCALE, _ceil_grid(_div(item.hi, total.lo, budget), budget))
        answer.append(Bounds(F(lo, SCALE), F(hi, SCALE)))
    return tuple(answer)


def _weighted_components(terms, column, budget):
    return tuple(Bounds(_mul(t.lo, b, budget), _mul(t.hi, b, budget))
                 for t, b in zip(terms, column))


def reference_row(spec, x, label=None, budget=None):
    """Enclose ideal Gaussian gates and the normalized conditional decoder.

    For nonunit coefficient rows the decoder is normalized over all classes.
    That decoder is not silently identified with the original raw FBSDE field.
    """
    budget = Budget() if budget is None else budget
    k, d, v = _validate_field(spec, budget)
    _validate_x(x, d, budget)
    if label is not None and (type(label) is not int or not 0 <= label < v):
        raise ReferenceRefusal("label")
    terms = _basis_terms(spec, x, budget)
    gates = _normalize_nonnegative(terms, budget)
    class_terms = tuple(_sum_bounds(
        _weighted_components(terms, tuple(row[c] for row in spec.coefficients), budget),
        budget) for c in range(v))
    probabilities = _normalize_nonnegative(class_terms, budget)
    responsibilities = None
    if label is not None:
        column = tuple(row[label] for row in spec.coefficients)
        responsibilities = _normalize_nonnegative(
            _weighted_components(terms, column, budget), budget)
    row_masses = tuple(sum(row, F(0)) for row in spec.coefficients)
    return {"gates": gates, "probabilities": probabilities,
            "responsibilities": responsibilities, "coefficient_row_masses": row_masses,
            "exact_simplex_rows": all(s == 1 for s in row_masses),
            "budget": budget.record()}


def reference_counts(spec, xs, labels, weights, budget=None):
    """Enclose raw counts first, then divide once by the exact total weight.

    Zero-weight rows are shape-validated but do not evaluate Gaussian terms.
    With total weight zero the mean is undefined and no training gain is claimed.
    """
    budget = Budget() if budget is None else budget
    k, d, v = _validate_field(spec, budget)
    if any(type(x) is not tuple for x in (xs, labels, weights)):
        raise ReferenceRefusal("sample arrays must be tuples")
    n = len(xs)
    if not 1 <= n <= MAX_ROWS or len(labels) != n or len(weights) != n:
        raise ReferenceRefusal("sample shape")
    total_weight = F(0)
    for x, label, weight in zip(xs, labels, weights):
        _validate_x(x, d, budget)
        if type(label) is not int or not 0 <= label < v:
            raise ReferenceRefusal("label")
        _dyadic(weight, "weight", budget, nonnegative=True)
        total_weight = _add(total_weight, weight, budget)
    lo = [[F(0) for _ in range(v)] for _ in range(k)]
    hi = [[F(0) for _ in range(v)] for _ in range(k)]
    for x, label, weight in zip(xs, labels, weights):
        if weight == 0:
            continue
        terms = _basis_terms(spec, x, budget)
        column = tuple(row[label] for row in spec.coefficients)
        responsibilities = _normalize_nonnegative(
            _weighted_components(terms, column, budget), budget)
        for j, r in enumerate(responsibilities):
            lo[j][label] = _add(lo[j][label], _mul(weight, r.lo, budget), budget)
            hi[j][label] = _add(hi[j][label], _mul(weight, r.hi, budget), budget)
    raw = tuple(tuple(Bounds(lo[j][c], hi[j][c]) for c in range(v))
                for j in range(k))
    mean = None if total_weight == 0 else tuple(tuple(Bounds(
        _div(q.lo, total_weight, budget), _div(q.hi, total_weight, budget))
        for q in row) for row in raw)
    return {"raw": raw, "mean": mean, "total_weight": total_weight,
            "status": "zero_weight" if total_weight == 0 else "enclosed",
            "budget": budget.record()}


def to_record(value):
    """Lossless JSON-compatible presentation; no numeric reevaluation."""
    if type(value) is F:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if type(value) is Bounds:
        return {"lo": to_record(value.lo), "hi": to_record(value.hi)}
    if isinstance(value, (tuple, list)):
        return [to_record(x) for x in value]
    if isinstance(value, dict):
        return {key: to_record(item) for key, item in value.items()}
    if value is None or type(value) in (str, int, bool):
        return value
    raise ReferenceRefusal("unsupported record value")

