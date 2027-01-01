"""Fixed rational identities for shared-parameter dynamic NDU counterexamples.

SOURCE_ONLY until an independent owner explicitly runs this file.
No candidate/reference import, sqrt, isqrt, H solver, model, or checkpoint.
"""
from fractions import Fraction
import json
import sys

MAX_ARITHMETIC_RESULTS = 20000
MAX_PREDICATES = 192
MAX_FRACTION_BITS = 256
MAX_POLYNOMIAL_LENGTH = 9
MAX_STDOUT_BYTES = 262144
WORK = {"bounded_fraction_results": 0, "maximum_fraction_bits": 0}
REPORT = {
    "schema": "shared-parameter-gap-identities-v1",
    "status": "NOT_STARTED",
    "families_started": 0,
    "families_completed": 0,
    "predicates": 0,
    "current_family": None,
    "families": [],
    "error": None,
    "scientific_calls": {
        "model": 0, "candidate": 0, "reference": 0,
        "risk_solver": 0, "H_solver": 0, "sqrt": 0, "isqrt": 0,
    },
}


def bounded(value):
    if type(value) is not Fraction:
        raise TypeError("internal arithmetic requires Fraction")
    WORK["bounded_fraction_results"] += 1
    bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    WORK["maximum_fraction_bits"] = max(WORK["maximum_fraction_bits"], bits)
    if WORK["bounded_fraction_results"] > MAX_ARITHMETIC_RESULTS:
        raise ValueError("fixed arithmetic result budget exceeded")
    if bits > MAX_FRACTION_BITS:
        raise ValueError("stored Fraction bit budget exceeded")
    return value


def q(n, d=1):
    if type(n) is not int or type(d) is not int or d <= 0:
        raise TypeError("literal rational requires int and positive denominator")
    return bounded(Fraction(n, d))


def add(a, b):
    return bounded(a + b)


def sub(a, b):
    return bounded(a - b)


def mul(a, b):
    return bounded(a * b)


def div(a, b):
    if b == 0:
        raise ValueError("division by zero")
    return bounded(a / b)


def poly(items):
    out = list(items)
    if not 1 <= len(out) <= MAX_POLYNOMIAL_LENGTH:
        raise ValueError("polynomial size budget")
    for value in out:
        bounded(value)
    while len(out) > 1 and out[-1] == 0:
        out.pop()
    return tuple(out)


def padd(a, b):
    zero = q(0)
    return poly(add(a[i] if i < len(a) else zero,
                    b[i] if i < len(b) else zero)
                for i in range(max(len(a), len(b))))


def scale(a, c):
    return poly(mul(x, c) for x in a)


def pmul(a, b):
    if len(a) + len(b) - 1 > MAX_POLYNOMIAL_LENGTH:
        raise ValueError("polynomial multiplication size budget")
    out = [q(0) for _ in range(len(a) + len(b) - 1)]
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] = add(out[i + j], mul(x, y))
    return poly(out)


def peval(a, x):
    value = q(0)
    for coefficient in reversed(a):
        value = add(mul(value, x), coefficient)
    return value


def wire(value):
    if type(value) is Fraction:
        return [str(value.numerator), str(value.denominator)]
    if type(value) in (str, int, bool) or value is None:
        return value
    if type(value) in (list, tuple):
        return [wire(x) for x in value]
    if type(value) is dict:
        return {k: wire(v) for k, v in value.items()}
    raise TypeError("unsupported report value")


def begin(name):
    row = {"name": name, "status": "STARTED", "checks": [], "evidence": {}}
    REPORT["families"].append(row)
    REPORT["families_started"] += 1
    REPORT["current_family"] = name
    return row


def check(row, name, actual, expected):
    if REPORT["predicates"] >= MAX_PREDICATES:
        raise ValueError("predicate budget exceeded")
    REPORT["predicates"] += 1
    result = actual == expected
    row["checks"].append({
        "name": name, "actual": actual, "expected": expected, "passed": result,
    })
    if not result:
        raise AssertionError(name)


def finish(row):
    row["status"] = "COMPLETE"
    REPORT["families_completed"] += 1


def moments(row, events):
    if not 1 <= len(events) <= 2:
        raise ValueError("fixed event count budget")
    mass, mean, second = q(0), (q(0),), (q(0),)
    for probability, payoff in events:
        check(row, "event_probability_nonnegative", probability >= 0, True)
        mass = add(mass, probability)
        mean = padd(mean, scale(payoff, probability))
        second = padd(second, scale(pmul(payoff, payoff), probability))
    check(row, "event_mass", mass, q(1))
    variance = padd(second, scale(pmul(mean, mean), q(-1)))
    return mean, second, variance


def shared_checkpoint_family():
    row = begin("P2_shared_checkpoint")
    half = q(1, 2)
    theta = (q(0), q(1))
    one_minus = (q(1), q(-1))
    centered = (q(-1, 2), q(1))
    left = scale(pmul(theta, theta), q(-1, 2))
    right = scale(pmul(one_minus, one_minus), q(-1, 2))
    mean, second, variance = moments(row, [(half, left), (half, right)])
    check(row, "mean_polynomial", mean, (q(-1, 4), q(1, 2), q(-1, 2)))
    check(row, "variance_polynomial", variance, (q(1, 16), q(-1, 4), q(1, 4)))
    check(row, "variance_centered_square", variance,
          scale(pmul(centered, centered), q(1, 4)))
    root_mean = scale(mean, half)
    check(row, "root_mean_completed_square", root_mean,
          padd((q(-1, 16),), scale(pmul(centered, centered), q(-1, 4))))
    center_value = peval(root_mean, half)
    check(row, "center_variance_zero", peval(variance, half), q(0))
    check(row, "center_exact_value", center_value, q(-1, 16))
    check(row, "root_risk_coefficient", mul(q(1, 4), half), q(1, 8))
    check(row, "common_monotone_box", mul(q(1, 4), q(1)) <= 1, True)
    check(row, "root_continue_box_above_stop", q(-1, 4) > q(-1), True)
    check(row, "nodewise_relaxation_gap", sub(q(0), center_value), q(1, 16))
    row["evidence"].update({
        "child_polynomials": [left, right], "mean": mean,
        "second_moment": second, "variance": variance,
        "root_mean_polynomial": root_mean,
        "risk_penalty_nonnegative_is_a_proof_premise": True,
        "radius_rows": [],
    })
    cases = [
        (q(0), q(-1, 16), q(0), q(0)),
        (q(1, 8), q(-9, 256), q(7, 256), q(9, 256)),
        (q(1, 4), q(-1, 64), q(3, 64), q(5, 64)),
        (q(1, 2), q(0), q(1, 16), q(3, 16)),
    ]
    for radius, expected_upper, expected_gap, expected_error in cases:
        edge = sub(half, radius)
        relaxed_upper = div(mul(q(-1), mul(edge, edge)), q(4))
        gap = sub(relaxed_upper, center_value)
        terminal_error = add(radius, mul(radius, radius))
        error = mul(mul(half, half), terminal_error)
        radius_row = {
            "radius": radius, "relaxed_upper": relaxed_upper, "true_gap": gap,
            "terminal_uniform_error": terminal_error, "two_tick_error": error,
        }
        row["evidence"]["radius_rows"].append(radius_row)
        check(row, "radius_upper", relaxed_upper, expected_upper)
        check(row, "radius_exact_gap", gap, expected_gap)
        check(row, "radius_gap_formula", gap,
              div(sub(radius, mul(radius, radius)), q(4)))
        check(row, "radius_error_recursion", error, expected_error)
        check(row, "radius_error_dominates_gap", q(0) <= gap <= error, True)
    finish(row)


def stale_continuation_family():
    row = begin("P3_stale_continuation")
    theta = (q(0), q(1))
    one_minus = (q(1), q(-1))
    child = scale(pmul(theta, theta), q(-1, 2))
    root_cost = scale(pmul(one_minus, one_minus), q(1, 4))
    objective = scale(padd(child, scale(root_cost, q(-1))), q(1, 2))
    check(row, "objective_polynomial", objective,
          (q(-1, 8), q(1, 4), q(-3, 8)))
    center = (q(-1, 3), q(1))
    check(row, "objective_completed_square", objective,
          padd((q(-1, 12),), scale(pmul(center, center), q(-3, 8))))
    old_child, new_child = peval(child, q(0)), peval(child, q(1))
    old_value, new_value = peval(objective, q(0)), peval(objective, q(1))
    predicted = div(sub(old_child, peval(root_cost, q(1))), q(2))
    child_error = sub(old_child, new_child)
    propagated_error = mul(q(1, 2), child_error)
    check(row, "old_child", old_child, q(0))
    check(row, "new_child", new_child, q(-1, 2))
    check(row, "old_value", old_value, q(-1, 8))
    check(row, "new_value", new_value, q(-1, 4))
    check(row, "stale_prediction", predicted, q(0))
    check(row, "predicted_gain", sub(predicted, old_value), q(1, 8))
    check(row, "true_gain", sub(new_value, old_value), q(-1, 8))
    check(row, "propagated_error", propagated_error, q(1, 4))
    check(row, "error_bound_is_attained", sub(predicted, new_value), propagated_error)
    check(row, "strict_safe_adoption_rejects",
          sub(predicted, propagated_error) > old_value, False)
    check(row, "true_optimum_value", peval(objective, q(1, 3)), q(-1, 12))
    row["evidence"].update({
        "child": child, "declared_root_fee": root_cost,
        "complete_objective": objective,
        "old_value": old_value, "new_value": new_value, "stale_value": predicted,
        "same_parameterized_fee_function": True,
        "deterministic_law_variance": q(0),
    })
    finish(row)


def coordinate_trap_family():
    row = begin("P6_exact_coordinate_trap")
    theta = (q(0), q(1))
    displaced = (q(-1), q(1))
    payoff_a = padd((q(-1, 2),), scale(pmul(theta, theta), q(-1, 2)))
    payoff_b = padd((q(-1, 4),), scale(pmul(displaced, displaced), q(-1, 2)))
    qa, qb = scale(payoff_a, q(1, 2)), scale(payoff_b, q(1, 2))
    check(row, "action_a_polynomial", qa, (q(-1, 4), q(0), q(-1, 4)))
    check(row, "action_b_polynomial", qb, (q(-3, 8), q(1, 2), q(-1, 4)))
    check(row, "a_completed_square", qa,
          padd((q(-1, 4),), scale(pmul(theta, theta), q(-1, 4))))
    check(row, "b_completed_square", qb,
          padd((q(-1, 8),), scale(pmul(displaced, displaced), q(-1, 4))))
    a0, b0 = peval(qa, q(0)), peval(qb, q(0))
    a1, b1 = peval(qa, q(1)), peval(qb, q(1))
    check(row, "initial_action_a", a0, q(-1, 4))
    check(row, "initial_action_b", b0, q(-3, 8))
    check(row, "initial_policy_strictly_a", a0 > b0, True)
    check(row, "global_action_b_peak", b1, q(-1, 8))
    check(row, "global_gap", sub(b1, a0), q(1, 8))
    check(row, "endpoint_zero_envelope", max(a0, b0), q(-1, 4))
    check(row, "endpoint_one_envelope", max(a1, b1), q(-1, 8))
    quarter = q(1, 4)
    interior_a, interior_b = peval(qa, quarter), peval(qb, quarter)
    envelope = max(interior_a, interior_b)
    chord = add(mul(q(3, 4), max(a0, b0)), mul(quarter, max(a1, b1)))
    check(row, "interior_action_tie", interior_a, interior_b)
    check(row, "interior_envelope", envelope, q(-17, 64))
    check(row, "endpoint_chord", chord, q(-7, 32))
    check(row, "strict_nonconcavity", envelope < chord, True)
    row["evidence"].update({
        "payoffs": [payoff_a, payoff_b], "values": [qa, qb],
        "coordinate_fixed_point": {"parameter": q(0), "action": "A", "value": a0},
        "joint_optimum": {"parameter": q(1), "action": "B", "value": b1},
        "continuum_peak_proof": "negative square with strictly negative coefficient",
    })
    finish(row)


def main():
    code = 0
    primary = None
    try:
        REPORT["status"] = "RUNNING"
        if len(sys.argv) != 1:
            raise ValueError("this fixed source accepts no arguments")
        shared_checkpoint_family()
        stale_continuation_family()
        coordinate_trap_family()
        if REPORT["families_completed"] != 3:
            raise AssertionError("fixed family completion count")
        REPORT["status"] = "PASS_FIXED_RATIONAL_IDENTITIES"
        REPORT["current_family"] = None
    except BaseException as exc:
        primary = exc
        code = 1
        REPORT["status"] = "FAILED"
        REPORT["error"] = {"type": type(exc).__name__, "message": str(exc)[:512]}
    REPORT["work"] = dict(WORK)
    REPORT["scope"] = {
        "continuum_claims_rely_on_proof": True,
        "actual_training_coefficients_used": False,
        "real_model_error_bounds_established": False,
        "no_new_reference_risk_values": True,
    }
    try:
        payload = (json.dumps(wire(REPORT), sort_keys=True, ensure_ascii=True,
                              separators=(",", ":")) + "\n").encode("ascii")
        if len(payload) > MAX_STDOUT_BYTES:
            raise RuntimeError("report bound exceeded; do not claim retained journal")
        written = sys.stdout.buffer.write(payload)
        if written != len(payload):
            raise OSError("short stdout write; complete journal not observed")
        sys.stdout.buffer.flush()
    except BaseException as retention_error:
        if primary is not None:
            primary.add_note("stdout retention failed: " + type(retention_error).__name__)
            raise primary from retention_error
        raise
    return code


if __name__ == "__main__":
    raise SystemExit(main())
