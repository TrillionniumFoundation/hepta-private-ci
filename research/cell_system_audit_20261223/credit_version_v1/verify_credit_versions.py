#!/usr/bin/env python3
"""Exact rational checks of version-indexed credit; no training data or native calls."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import hashlib
import json
import resource
import time
import traceback

D = 4
ZERO = (0,) * D
ROOT = Path(__file__).resolve().parent

def constant(value):
    return {ZERO: F(value)} if value else {}

def add(a, b):
    out = dict(a)
    for exponent, coefficient in b.items():
        out[exponent] = out.get(exponent, F(0)) + coefficient
        if not out[exponent]:
            del out[exponent]
    return out

def variable_times(a, index):
    out = {}
    for exponent, coefficient in a.items():
        key = list(exponent)
        key[index] += 1
        out[tuple(key)] = coefficient
    return out

def multiply(a, b):
    out = {}
    for ka, ca in a.items():
        for kb, cb in b.items():
            key = tuple(x + y for x, y in zip(ka, kb))
            out[key] = out.get(key, F(0)) + ca * cb
    return {k: v for k, v in out.items() if v}

def evaluate(a, theta, derivative=None):
    total = F(0)
    for exponent, coefficient in a.items():
        if derivative is not None:
            if not exponent[derivative]:
                continue
            coefficient *= exponent[derivative]
        term = coefficient
        for k in range(D):
            power = exponent[k] - int(derivative == k)
            term *= theta[k] ** power
        total += term
    return total

def rational(value):
    value = F(value)
    return [value.numerator, value.denominator]

def version_polynomial_checks():
    schedules = (
        (0, 0, 0, 1, 1, 1, 2, 2),
        (0, 1, 0, 2, 1, 3, 2, 3),
        (3, 2, 1, 0, 3, 2, 1, 0),
        (0, 0, 0, 0, 0, 0, 0, 0),
    )
    counts = {"trajectories": 0, "transitions": 0, "state_checks": 0,
              "state_gradient_checks": 0, "loss_gradient_checks": 0}
    for schedule, signs, initial_sign, variant in product(
            schedules, product((-1, 1), repeat=D), (-1, 1), (0, 1)):
        theta = [F(3*s, 4) for s in signs]
        state = F(2*initial_sign, 3)
        eligibility = [F(0)] * D
        polynomial = constant(state)
        counts["trajectories"] += 1
        for t, version in enumerate(schedule):
            x = F(((3*t + 2*variant) % 7) - 3, 5)
            old = state
            state = theta[version] * old + x
            eligibility = [theta[version]*e + (old if k == version else 0)
                           for k, e in enumerate(eligibility)]
            polynomial = add(variable_times(polynomial, version), constant(x))
            assert evaluate(polynomial, theta) == state
            counts["state_checks"] += 1
            target = F((t % 3) - 1, 2)
            residual_poly = add(polynomial, constant(-target))
            loss_poly = {k: c/2 for k, c in multiply(residual_poly, residual_poly).items()}
            for k in range(D):
                assert evaluate(polynomial, theta, k) == eligibility[k]
                assert evaluate(loss_poly, theta, k) == (state-target)*eligibility[k]
                counts["state_gradient_checks"] += 1
                counts["loss_gradient_checks"] += 1
            counts["transitions"] += 1
    return counts

def retirement_bound_checks():
    count = 0
    equalities = 0
    for q, length, age, pattern in product(
            (F(0), F(1, 4), F(1, 2), F(3, 4)),
            (1, 2, 4, 8), (0, 1, 3, 6), range(16)):
        trace = F(0)
        for t in range(length + age):
            j = q * (-1 if (pattern >> (t % 4)) & 1 else 1)
            b = (-1 if (pattern >> ((t+1) % 4)) & 1 else 1) if t < length else 0
            trace = j*trace + b
        bound = q**age * sum((q**j for j in range(length)), F(0))
        assert abs(trace) <= bound
        assert F(3, 2)*abs(trace) <= F(3, 2)*bound
        if abs(trace) == bound:
            equalities += 1
        count += 1
    assert count == 1024
    # With q=1, an old trace need not decay after its version retires.
    trace = F(0)
    for _ in range(4):
        trace += 1
    at_retirement = trace
    for _ in range(100):
        trace = F(1)*trace
    assert trace == at_retirement == 4
    return {"bounded_cases": count, "tight_bound_cases": equalities,
            "q_equal_one_no_decay_steps": 100, "q_equal_one_retained_trace": rational(trace)}

def adoption_coordinates():
    old_parameter, new_parameter, state0 = F(2), F(3), F(1)
    state1 = old_parameter * state0
    state2 = new_parameter * state1
    old_trace = state0
    conditional_new_gradient = state1
    retired_version_gradient = new_parameter * old_trace
    merged_trace = new_parameter * old_trace + state1
    assert (state1, state2, conditional_new_gradient,
            retired_version_gradient, merged_trace) == (2, 6, 2, 3, 5)
    # If theta_new = theta_old + 1, the ancestral derivative really is 5.
    ancestral_gradient = 2*old_parameter + 1
    assert ancestral_gradient == merged_trace
    return {k: rational(v) for k, v in {
        "state_before_adoption": state1, "state_after_adoption": state2,
        "gradient_new_parameter_with_retained_state_fixed": conditional_new_gradient,
        "gradient_retired_parameter_with_new_parameter_independent": retired_version_gradient,
        "merged_trace": merged_trace,
        "ancestral_gradient_if_new_equals_old_plus_one": ancestral_gradient,
    }.items()}

def main():
    start_wall, start_cpu = time.monotonic_ns(), time.process_time_ns()
    result = {"schema": "hepta.research.version-indexed-credit-checks.v1",
              "status": "RUNNING", "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "official_data_reads": 0, "training_runs": 0, "Reader_calls": 0,
              "native_calls": 0, "automatic_retry": False}
    error = None
    try:
        result["adoption_coordinates"] = adoption_coordinates()
        result["polynomial_checks"] = version_polynomial_checks()
        result["retirement_checks"] = retirement_bound_checks()
        result["status"] = "PASS_EXACT_FINITE_CHECKS"
    except BaseException:
        error = traceback.format_exc()
        result["status"] = "FAILED"
        result["error"] = error
    result["measured_math_work_wall_ns"] = time.monotonic_ns()-start_wall
    result["measured_math_work_cpu_ns"] = time.process_time_ns()-start_cpu
    result["self_peak_rss_kib_not_cgroup_peak"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["timing_scope"] = "mathematical checks; subsequent result serialization excluded, not a scientific-unit budget"
    with (ROOT/"RESULT.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(result, sort_keys=True))
    if error is not None:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
