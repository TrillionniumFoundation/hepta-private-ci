"""Bounded exact-rational gaps for a fixed-gate categorical readout."""
from fractions import Fraction
import hashlib
import json

SCHEMA = "hepta.probability-exact-gap.v1"
MAX_AXIS = 64
MAX_ELEMENTS = 8192
MAX_INPUT_BITS = 128
MAX_INTERMEDIATE_BITS = 2048
MAX_OPERATIONS = 250000
ZERO, ONE = Fraction(0), Fraction(1)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


class _Budget:
    def __init__(self):
        self.elements = self.operations = 0
        self.input_bits = self.result_bits = self.temporary_bits = 0

    def reserve(self):
        self.elements += 1
        _require(self.elements <= MAX_ELEMENTS, "input element budget")

    def number(self, value):
        self.reserve()
        _require(type(value) in (int, Fraction), "int or Fraction required; bool/float rejected")
        result = Fraction(value) if type(value) is int else value
        bits = max(abs(result.numerator).bit_length(), result.denominator.bit_length())
        _require(bits <= MAX_INPUT_BITS, "input rational bit budget")
        self.input_bits = max(self.input_bits, bits)
        return result

    def _pre(self, *bounds):
        self.operations += 1
        _require(self.operations <= MAX_OPERATIONS, "rational operation budget")
        bound = max(1, *bounds)
        _require(bound <= MAX_INTERMEDIATE_BITS, "intermediate rational bit budget")
        self.temporary_bits = max(self.temporary_bits, bound)

    def _out(self, value):
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        _require(bits <= MAX_INTERMEDIATE_BITS, "result rational bit budget")
        self.result_bits = max(self.result_bits, bits)
        return value

    def add(self, a, b):
        self._pre(max(abs(a.numerator).bit_length() + b.denominator.bit_length(),
                      abs(b.numerator).bit_length() + a.denominator.bit_length()) + 1,
                  a.denominator.bit_length() + b.denominator.bit_length())
        return self._out(a + b)

    def sub(self, a, b):
        self._pre(max(abs(a.numerator).bit_length() + b.denominator.bit_length(),
                      abs(b.numerator).bit_length() + a.denominator.bit_length()) + 1,
                  a.denominator.bit_length() + b.denominator.bit_length())
        return self._out(a - b)

    def mul(self, a, b):
        self._pre(abs(a.numerator).bit_length() + abs(b.numerator).bit_length(),
                  a.denominator.bit_length() + b.denominator.bit_length())
        return self._out(a * b)

    def div(self, a, b):
        _require(b != ZERO, "division by zero")
        self._pre(abs(a.numerator).bit_length() + b.denominator.bit_length(),
                  a.denominator.bit_length() + abs(b.numerator).bit_length())
        return self._out(a / b)

    def neg(self, a):
        self._pre(abs(a.numerator).bit_length(), a.denominator.bit_length())
        return self._out(-a)

    def cmp(self, a, b):
        self._pre(abs(a.numerator).bit_length() + b.denominator.bit_length(),
                  abs(b.numerator).bit_length() + a.denominator.bit_length())
        return 0 if a == b else (1 if a > b else -1)

    def absolute(self, a):
        return self.neg(a) if self.cmp(a, ZERO) < 0 else a

    def total(self, values):
        result = ZERO
        for value in values:
            result = self.add(result, value)
        return result

    def report(self):
        return {"input_elements": self.elements, "rational_operations": self.operations,
                "max_input_bits": self.input_bits, "max_result_bits": self.result_bits,
                "max_temporary_bits_bound": self.temporary_bits,
                "limits": {"axis": MAX_AXIS, "elements": MAX_ELEMENTS,
                           "input_bits": MAX_INPUT_BITS, "intermediate_bits": MAX_INTERMEDIATE_BITS,
                           "rational_operations": MAX_OPERATIONS}}


def _sequence(value, name):
    _require(type(value) in (list, tuple) and 1 <= len(value) <= MAX_AXIS,
             name + ": bounded nonempty list/tuple required")
    return value


def _matrix(value, budget, name):
    rows = _sequence(value, name)
    width = len(_sequence(rows[0], name + " row"))
    result = []
    for row in rows:
        _require(len(_sequence(row, name + " row")) == width, name + ": rectangular shape required")
        result.append(tuple(budget.number(x) for x in row))
    return tuple(result)


def _candidate(value, delta, budget):
    b = _matrix(value, budget, "candidate")
    floor = budget.number(delta)
    product = budget.mul(Fraction(len(b[0])), floor)
    _require(budget.cmp(floor, ZERO) > 0 and budget.cmp(product, ONE) < 0, "delta domain")
    for row in b:
        _require(all(budget.cmp(x, floor) >= 0 for x in row), "candidate below delta")
        _require(budget.total(row) == ONE, "candidate must have exact simplex rows")
    return b, floor, budget.sub(ONE, product)


def _qstr(value):
    return str(value.numerator) + "/" + str(value.denominator)


def _matrix_strings(value):
    return [[_qstr(x) for x in row] for row in value]


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _base_report(operation, b, delta, alpha):
    return {"schema": SCHEMA, "operation": operation, "candidate_sha256": _digest(_matrix_strings(b)),
            "delta": _qstr(delta), "simplex_free_mass": _qstr(alpha),
            "basis_rows": len(b), "classes": len(b[0]), "candidate_exactly_feasible": True,
            "original_source_authenticated": False, "encoder_or_gaussian_evaluation_performed": False,
            "ideal_gaussian_or_deployed_libm_claim": False, "native_implementation_claim": False}


def _gradient_gap(b, delta, counts, budget):
    gradient, gap = [], ZERO
    for row_b, row_c in zip(b, counts):
        row_g = tuple(budget.neg(budget.div(c, x)) for c, x in zip(row_c, row_b))
        minimum = row_g[0]
        for value in row_g[1:]:
            if budget.cmp(value, minimum) < 0:
                minimum = value
        for x, value in zip(row_b, row_g):
            term = budget.mul(budget.sub(x, delta), budget.sub(value, minimum))
            gap = budget.add(gap, term)
        gradient.append(row_g)
    return tuple(gradient), gap


def recompute_candidate_gap(candidate, gates, labels, raw_weights, delta):
    """Recompute current-candidate counts and gap from the supplied rational rows."""
    budget = _Budget()
    b, floor, alpha = _candidate(candidate, delta, budget)
    p = _matrix(gates, budget, "gates")
    _require(len(p[0]) == len(b), "gate/basis shape mismatch")
    for row in p:
        _require(all(budget.cmp(x, ZERO) >= 0 for x in row), "negative gate")
        _require(budget.cmp(budget.total(row), ZERO) > 0, "gate row must have positive sum")
    y_values = _sequence(labels, "labels")
    w_values = _sequence(raw_weights, "raw weights")
    _require(len(y_values) == len(p) == len(w_values), "sample shape mismatch")
    y = []
    for value in y_values:
        _require(type(value) is int and 0 <= value < len(b[0]), "zero-based integer label required")
        budget.number(value)
        y.append(value)
    weights = tuple(budget.number(x) for x in w_values)
    _require(all(budget.cmp(x, ZERO) >= 0 for x in weights), "negative sample weight")
    total = budget.total(weights)
    counts = [[ZERO for _ in b[0]] for _ in b]
    positive_rows = 0
    for row_p, label, weight in zip(p, y, weights):
        if weight == ZERO:
            continue
        positive_rows += 1
        joint = tuple(budget.mul(x, row_b[label]) for x, row_b in zip(row_p, b))
        likelihood = budget.total(joint)
        _require(budget.cmp(likelihood, ZERO) > 0, "positive observed likelihood required")
        for j, value in enumerate(joint):
            contribution = budget.mul(weight, budget.div(value, likelihood))
            counts[j][label] = budget.add(counts[j][label], contribution)
    _require(budget.total(x for row in counts for x in row) == total, "exact count mass invariant")
    gradient, gap = _gradient_gap(b, floor, counts, budget)
    mean_gap = budget.div(gap, total) if total != ZERO else None
    report = _base_report("recompute-current-candidate-gap", b, floor, alpha)
    report.update({
        "input_binding_sha256": _digest({"candidate": _matrix_strings(b), "delta": _qstr(floor),
            "gates": _matrix_strings(p), "labels": y, "raw_weights": [_qstr(x) for x in weights]}),
        "counts_role": "raw responsibilities recomputed at the supplied current candidate",
        "current_candidate_statistics_recomputed": True, "conditional_on_unverified_count_error": False,
        "sample_rows": len(p), "positive_weight_rows": positive_rows,
        "raw_weight_total": _qstr(total), "zero_weight_noop": total == ZERO,
        "raw_candidate_counts": _matrix_strings(counts), "raw_gradient": _matrix_strings(gradient),
        "raw_gap": _qstr(gap), "mean_gap": _qstr(mean_gap) if mean_gap is not None else None,
        "gap_bounds_fixed_delta_simplex_nll_suboptimality": True,
        "original_dataset_and_gate_source_verified": False, "training_execution_claim": False,
        "budget": budget.report()})
    return report


def conditional_candidate_count_gap(candidate, approximate_counts, raw_total_weight,
                                    raw_count_l1_error, delta):
    """Conditional bound only: count provenance, freshness and error are not verified."""
    budget = _Budget()
    b, floor, alpha = _candidate(candidate, delta, budget)
    counts = _matrix(approximate_counts, budget, "approximate candidate counts")
    _require(len(counts) == len(b) and len(counts[0]) == len(b[0]), "count/candidate shape mismatch")
    _require(all(budget.cmp(x, ZERO) >= 0 for row in counts for x in row), "negative count")
    total, error = budget.number(raw_total_weight), budget.number(raw_count_l1_error)
    _require(budget.cmp(total, ZERO) >= 0 and budget.cmp(error, ZERO) >= 0, "negative total/error")
    count_mass = budget.total(x for row in counts for x in row)
    mass_residual = budget.absolute(budget.sub(count_mass, total))
    _require(budget.cmp(mass_residual, error) <= 0, "count mass inconsistent with declared L1 bound")
    if total == ZERO:
        _require(count_mass == ZERO and error == ZERO, "zero-weight conditional profile requires zero counts/error")
    gradient, approximate_gap = _gradient_gap(b, floor, counts, budget)
    upper_coordinate = budget.add(floor, alpha)
    max_coefficient = ZERO
    for row in b:
        for x in row:
            left, right = budget.sub(x, floor), budget.sub(upper_coordinate, x)
            distance = left if budget.cmp(left, right) >= 0 else right
            coefficient = budget.div(distance, x)
            if budget.cmp(coefficient, max_coefficient) > 0:
                max_coefficient = coefficient
    charge = budget.mul(error, max_coefficient)
    raw_upper = budget.add(approximate_gap, charge)
    mean_upper = budget.div(raw_upper, total) if total != ZERO else None
    report = _base_report("conditional-current-candidate-count-gap", b, floor, alpha)
    report.update({
        "input_binding_sha256": _digest({"candidate": _matrix_strings(b), "delta": _qstr(floor),
            "approximate_counts": _matrix_strings(counts), "raw_weight_total": _qstr(total),
            "raw_count_l1_error": _qstr(error)}),
        "assumed_counts_role": "approximate raw responsibilities of this current candidate and fixed objective",
        "current_candidate_statistics_recomputed": False, "conditional_on_unverified_count_error": True,
        "counts_source_verified": False, "counts_candidate_freshness_verified": False,
        "count_l1_error_bound_verified": False, "declared_raw_weight_total_verified": False,
        "raw_weight_total": _qstr(total), "zero_weight_noop": total == ZERO,
        "declared_raw_count_l1_error": _qstr(error), "count_mass_residual": _qstr(mass_residual),
        "approximate_raw_gradient": _matrix_strings(gradient), "approximate_raw_gap": _qstr(approximate_gap),
        "max_count_error_coefficient": _qstr(max_coefficient), "raw_l1_error_charge": _qstr(charge),
        "conditional_raw_gap_upper": _qstr(raw_upper),
        "conditional_mean_gap_upper": _qstr(mean_upper) if mean_upper is not None else None,
        "training_execution_claim": False, "budget": budget.report()})
    return report
