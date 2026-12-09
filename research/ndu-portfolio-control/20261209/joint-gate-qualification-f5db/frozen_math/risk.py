"""Actual complete-output proper risk, including the full target-target term.

The native registered kernel is symmetric PSD with values in [0,1] and unit
diagonal. Interval arithmetic alone does not certify those global properties;
the frozen kernel source and target-law contract supply them.
"""

from fractions import Fraction as F

from proper_kernel import Interval, rational, proper_student_term


def require(condition, message):
    if not condition:
        raise ValueError(message)


def masses(values, weights):
    weights = tuple(rational(w) for w in weights)
    require(values and len(values) == len(weights) and min(weights) > 0
            and sum(weights) == 1, "Complete exact finite probability law required")
    return weights


def checked_kernel(kernel, left, right):
    interval = kernel(left, right)
    require(isinstance(interval, Interval) and 0 <= interval.lower <= interval.upper <= 1,
            "Registered native kernel envelope violated")
    return interval


def law_inner(left, left_weights, right, right_weights, kernel):
    """Exact finite-law kernel integral, never an empirical-law substitution."""
    a, b = masses(left, left_weights), masses(right, right_weights)
    total = Interval.point(0)
    calls = 0
    for x, px in zip(left, a, strict=True):
        for y, py in zip(right, b, strict=True):
            total = total + checked_kernel(kernel, x, y).scale(px * py)
            calls += 1
    return total.intersect(0, 1), calls


def target_norm(targets, weights, kernel):
    """Keep QQ; it only cancels in a difference, not in an absolute risk cap."""
    return law_inner(targets, weights, targets, weights, kernel)


def four_particle_risk(students, targets, weights, kernel):
    """Unbiased conditional risk from four independent complete paths.

The first term is the off-diagonal PP U-statistic with coefficient 1/6 per
unordered pair. PQ has coefficient -q_j/2 per student/target. QQ is full.
The universal sample range is [-1/4,2] under the registered PSD/nonnegative
kernel contract; the true population MMD squared lies in [0,2].
"""
    student, student_calls = proper_student_term(students, targets, weights, kernel)
    qq, qq_calls = target_norm(targets, weights, kernel)
    value = student + qq
    # The elementary QQ-dependent lower bound needs only 0<=k<=1. The -1/4
    # improvement uses PSD, nonnegative off-diagonal entries and diag<=1.
    lower, upper = max(F(-1, 4), qq.lower - 2), qq.upper + 1
    value = value.intersect(lower, upper)
    return value, {"proper_student_term": student.json(), "target_target": qq.json(),
                   "proper_risk": value.json(), "deterministic_sample_bounds": [str(lower), str(upper)],
                   "universal_sample_bounds": ["-1/4", "2"], "population_risk_bounds": ["0", "2"],
                   "kernel_interval_calls": student_calls + qq_calls, "complete_student_paths": 4,
                   "QQ_was_retained": True}


def known_finite_law_risk(outputs, probabilities, targets, weights, kernel):
    """Population risk enclosure only when the entire output law is KNOWN.

Supplying a finite observed sample as if its frequencies were the true model
law violates this API. A deterministic complete output is the special case
outputs=(Y0,), probabilities=(1,).
"""
    pp, pp_calls = law_inner(outputs, probabilities, outputs, probabilities, kernel)
    pq, pq_calls = law_inner(outputs, probabilities, targets, weights, kernel)
    qq, qq_calls = target_norm(targets, weights, kernel)
    value = (pp - pq.scale(2) + qq).intersect(0, 2)
    return value, {"PP": pp.json(), "PQ": pq.json(), "QQ": qq.json(),
                   "population_risk": value.json(), "kernel_interval_calls": pp_calls + pq_calls + qq_calls,
                   "requires_registered_complete_known_output_law": True}


def deterministic_baseline_risk(output, targets, weights, kernel):
    return known_finite_law_risk((output,), (F(1),), targets, weights, kernel)
