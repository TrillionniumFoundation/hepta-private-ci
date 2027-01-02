"""Bounded raw-unit acceptance bounds for a fixed Gaussian-gate bridge.

No source is loaded and no numerical function is called at import.
The caller must establish fresh reference interval provenance before these bounds.
"""
from dataclasses import dataclass
from fractions import Fraction as F

from dyadic_simplex_common import Budget


MAX_BASIS = 64
MAX_CLASSES = 32
MAX_COEFFICIENTS = 256
WATERFILL_INPUT_BITS = 256


def require(ok, work, code, detail, category="input_invalid"):
    if not ok:
        work.fail(code, detail, category)


def input_number(value, work, name, bits=WATERFILL_INPUT_BITS):
    value = work.check(value, "input")
    require(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= bits,
            work, name + "_bits", "external input exceeds its pinned bit domain", "budget")
    return value


def matrix(value, work, name, shape=None):
    require(type(value) is tuple and 1 <= len(value) <= MAX_BASIS,
            work, name + "_rows", "bounded nonempty tuple matrix required")
    require(type(value[0]) is tuple and 1 <= len(value[0]) <= MAX_CLASSES,
            work, name + "_columns", "bounded tuple rows required")
    k, v = len(value), len(value[0])
    require(k * v <= MAX_COEFFICIENTS, work, name + "_elements",
            "waterfill common domain is at most 256 coefficients", "budget")
    if shape is not None:
        require((k, v) == shape, work, name + "_shape", "matrix shape differs")
    for row in value:
        require(type(row) is tuple and len(row) == v, work,
                name + "_rectangular", "matrix must have tuple rows of equal length")
        for item in row:
            work.check(item, "input")
    return value


def validate_parent(value, delta, p, work):
    b = matrix(value, work, "parent")
    floor = input_number(delta, work, "delta")
    require(type(p) is int and 1 <= p <= 53, work, "dyadic_precision",
            "fixed storage precision must be an exact integer in 1..53")
    require(work.compare(floor, F(0)) > 0
            and work.compare(floor, F(1, len(b[0]))) < 0,
            work, "delta_domain", "requires 0 < delta < 1/classes")
    scale = 1 << p
    for row in b:
        require(work.total(row) == F(1), work, "parent_simplex",
                "parent must have exact unit row sums")
        for item in row:
            input_number(item, work, "parent_coefficient")
            require(work.compare(item, floor) >= 0, work, "parent_floor",
                    "parent coefficient is below delta")
            require(scale % item.denominator == 0, work, "parent_grid",
                    "parent must already lie on the requested dyadic grid")
    return b


def absolute(value, work):
    return work.fraction(abs(value.numerator), value.denominator)


def maximum(values, work):
    answer = values[0]
    for value in values[1:]:
        if work.compare(value, answer) > 0:
            answer = value
    return answer


def minimum(values, work):
    answer = values[0]
    for value in values[1:]:
        if work.compare(value, answer) < 0:
            answer = value
    return answer


@dataclass(frozen=True)
class Statistics:
    midpoint_raw: tuple
    total_weight: F
    l1_error_raw: F
    row_mass_error_raw: F
    approximate_mass_raw: F
    approximate_gradient_raw: tuple
    approximate_gap_raw: F
    error_coefficient: F
    gap_error_raw: F
    gap_upper_raw: F


def current_statistics(parent, delta, boxes, total_weight, work):
    """Use raw interval pairs from one verified current-candidate reference call."""
    b = validate_parent(parent, delta, 53, work)
    weight = work.check(total_weight, "input")
    require(work.compare(weight, F(0)) > 0, work, "positive_weight_required",
            "zero-weight no-op is handled before constructing mean bounds")
    k, v = len(b), len(b[0])
    require(type(boxes) is tuple and len(boxes) == k, work,
            "reference_rows", "reference interval matrix differs")
    midpoints, widths = [], []
    for row in boxes:
        require(type(row) is tuple and len(row) == v, work,
                "reference_columns", "reference interval row differs")
        new_row = []
        for pair in row:
            require(type(pair) is tuple and len(pair) == 2, work,
                    "reference_pair", "explicit lower/upper Fraction pair required")
            lo, hi = (work.check(x, "input") for x in pair)
            require(work.compare(lo, F(0)) >= 0 and work.compare(lo, hi) <= 0,
                    work, "reference_interval", "nonnegative ordered interval required")
            new_row.append(work.div(work.add(lo, hi), F(2)))
            widths.append(work.div(work.sub(hi, lo), F(2)))
        midpoints.append(tuple(new_row))
    m = tuple(midpoints)
    error = work.total(widths)
    mass = work.total(tuple(x for row in m for x in row))
    require(work.compare(absolute(work.sub(mass, weight), work), error) <= 0,
            work, "reference_mass", "intervals inconsistent with the bound raw weight")
    upper_coordinate = work.sub(F(1), work.mul(F(v - 1), delta))
    gradients, gap_terms, coefficients = [], [], []
    for row_b, row_m in zip(b, m):
        gradient = tuple(work.div(work.sub(F(0), count), value)
                         for count, value in zip(row_m, row_b))
        least = minimum(gradient, work)
        for value, grad in zip(row_b, gradient):
            gap_terms.append(work.mul(work.sub(value, delta), work.sub(grad, least)))
            distance = maximum((work.sub(value, delta),
                                work.sub(upper_coordinate, value)), work)
            coefficients.append(work.div(distance, value))
        gradients.append(gradient)
    gap = work.total(gap_terms)
    coefficient = maximum(tuple(coefficients), work)
    charge = work.mul(error, coefficient)
    require(work.compare(gap, F(0)) >= 0 and work.compare(charge, F(0)) >= 0,
            work, "negative_gap_bound", "invalid exact gap/error bound", "arithmetic_invalid")
    return Statistics(m, weight, error, error, mass, tuple(gradients), gap,
                      coefficient, charge, work.add(gap, charge))


@dataclass(frozen=True)
class ProgressPolicy:
    epsilon: F
    retention: F
    delta: F
    alpha: F
    curvature: F
    threshold_descent: F
    uniform_update_bound: int


def progress_policy(classes, delta, retention, epsilon, work):
    require(type(classes) is int and 1 <= classes <= MAX_CLASSES,
            work, "class_domain", "bounded positive exact integer classes required")
    floor = input_number(delta, work, "delta")
    c = input_number(retention, work, "retention")
    eps = input_number(epsilon, work, "epsilon")
    require(F(0) < floor < F(1, classes) and F(0) < c < F(1) and eps > 0,
            work, "progress_domain", "requires positive epsilon, 0<c<1, 0<delta<1/V")
    alpha = work.sub(F(1), work.mul(F(classes), floor))
    one_minus_c = work.sub(F(1), c)
    curvature = work.div(work.mul(F(2), work.mul(alpha, alpha)),
                         work.mul(one_minus_c, work.mul(floor, floor)))
    quadratic = work.div(work.mul(eps, eps), work.mul(F(8), curvature))
    linear = work.div(work.mul(one_minus_c, eps), F(4))
    descent = minimum((quadratic, linear), work)
    bound = work.div(work.mul(F(2), alpha), work.mul(floor, descent))
    return ProgressPolicy(eps, c, floor, alpha, curvature, descent,
                          bound.numerator // bound.denominator)


def current_decision(stats, policy, work):
    target = work.mul(stats.total_weight, policy.epsilon)
    if work.compare(stats.gap_upper_raw, target) <= 0:
        return "gap_passed"
    if work.compare(stats.gap_error_raw, work.div(target, F(4))) > 0:
        return "inconclusive_count_precision"
    return "update_required"


def raw_update_coefficients(parent, midpoint_raw, retention, delta, work):
    b = validate_parent(parent, delta, 53, work)
    retention = input_number(retention, work, "retention")
    require(F(0) < retention < F(1), work, "retention_domain", "requires 0<c<1")
    m = matrix(midpoint_raw, work, "midpoint", (len(b), len(b[0])))
    factor = work.div(retention, work.sub(F(1), retention))
    coefficients, lower, row_masses = [], [], []
    for row_b, row_m in zip(b, m):
        require(all(work.compare(x, F(0)) >= 0 for x in row_m), work,
                "negative_midpoint", "nonnegative raw counts required")
        for x in row_m:
            input_number(x, work, "waterfill_count")
        mass = work.total(row_m)
        kappa = work.mul(factor, mass)
        coefficients.append(tuple(work.add(count, work.mul(kappa, value))
                                  for count, value in zip(row_m, row_b)))
        lower.append(tuple(maximum((delta, work.mul(retention, value)), work)
                           for value in row_b))
        row_masses.append(mass)
    return tuple(coefficients), tuple(lower), tuple(row_masses)


def saved_progress(stats, policy, verified_row_gaps, work):
    require(type(verified_row_gaps) is tuple and len(verified_row_gaps) ==
            len(stats.midpoint_raw), work, "inner_gap_rows", "one verified gap per row required")
    for value in verified_row_gaps:
        work.check(value, "input")
        require(work.compare(value, F(0)) >= 0, work,
                "negative_inner_gap", "verified inner gap must be nonnegative")
    eta = work.total(verified_row_gaps)
    factor = work.div(policy.retention, work.sub(F(1), policy.retention))
    perturbation = work.add(stats.l1_error_raw,
                            work.mul(factor, stats.row_mass_error_raw))
    tau_upper = work.mul(work.div(policy.alpha, policy.delta), perturbation)
    allowance = work.div(work.mul(stats.total_weight, policy.threshold_descent), F(2))
    total_charge = work.add(eta, tau_upper)
    accepted = work.compare(total_charge, allowance) <= 0
    return {"accepted": accepted,
            "inner_gap_raw": eta, "surrogate_error_raw_upper": tau_upper,
            "combined_raw_error": total_charge, "raw_error_allowance": allowance,
            "mean_descent_lower_if_both_gates_pass":
            work.div(policy.threshold_descent, F(2)) if accepted else None,
            "requires_current_decision_update_required": True}

