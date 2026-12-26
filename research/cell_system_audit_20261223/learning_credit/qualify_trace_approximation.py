#!/usr/bin/env python3
"""Exact finite qualification of a declared diagonal eligibility approximation.

No training, T/D/E, BrainTrace execution, HIA execution, or network access.
The two parameters are frozen over each sequence.  The independent oracle
uses matrix powers and symmetric differences of a quadratic terminal loss.
"""

import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import time


ZERO = F(0)
ONE = F(1)
I = ((ONE, ZERO), (ZERO, ONE))
Z = ((ZERO, ZERO), (ZERO, ZERO))


def mm(a, b):
    return tuple(tuple(sum((a[i][k] * b[k][j] for k in range(2)), ZERO)
                       for j in range(2)) for i in range(2))


def add(a, b):
    return tuple(tuple(a[i][j] + b[i][j] for j in range(2))
                 for i in range(2))


def sub(a, b):
    return tuple(tuple(a[i][j] - b[i][j] for j in range(2))
                 for i in range(2))


def inf_norm(a):
    return max(sum(map(abs, row), ZERO) for row in a)


def diag_input(u):
    return ((u[0], ZERO), (ZERO, u[1]))


def trace_recurrence(a, inputs):
    """Full RTRL and declared block-local truncation, with residual bound."""
    d = ((a[0][0], ZERO), (ZERO, a[1][1]))
    q, delta = inf_norm(a), inf_norm(sub(a, d))
    assert q < 1 and inf_norm(d) < 1
    exact = approximate = Z
    bound = ZERO
    rows = []
    for u in inputs:
        bound = q * bound + delta * inf_norm(approximate)
        exact = add(mm(a, exact), diag_input(u))
        approximate = add(mm(d, approximate), diag_input(u))
        rows.append((exact, approximate, bound))
    return rows


def impulse_oracle(a, inputs):
    """Batch expression: sum_s A**(t-1-s) diag(u_s), no trace recurrence."""
    powers = [I]
    for _ in inputs:
        powers.append(mm(powers[-1], a))
    result = []
    for t in range(1, len(inputs) + 1):
        terms = [mm(powers[t - 1 - s], diag_input(inputs[s]))
                 for s in range(t)]
        result.append(tuple(tuple(sum((term[i][j] for term in terms), ZERO)
                                  for j in range(2)) for i in range(2)))
    return result


def terminal_loss(a, theta, inputs, target):
    """State evolution only; neither eligibility implementation is called."""
    h0 = h1 = ZERO
    for u0, u1 in inputs:
        h0, h1 = (a[0][0] * h0 + a[0][1] * h1 + theta[0] * u0,
                  a[1][0] * h0 + a[1][1] * h1 + theta[1] * u1)
    return (h1 - target) ** 2 / 2, h1 - target


def quadratic_derivative(a, theta, inputs, target):
    """Symmetric difference is exact here because loss is quadratic in theta."""
    step = F(1, 256)
    out = []
    for j in range(2):
        plus, minus = list(theta), list(theta)
        plus[j] += step
        minus[j] -= step
        lp = terminal_loss(a, plus, inputs, target)[0]
        lm = terminal_loss(a, minus, inputs, target)[0]
        out.append((lp - lm) / (2 * step))
    return tuple(out)


def encoded(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {k: encoded(v) for k, v in x.items()}
    if isinstance(x, (tuple, list)):
        return [encoded(v) for v in x]
    return x


def qualify():
    start = time.monotonic_ns()
    checks = 0
    def require(condition):
        nonlocal checks
        checks += 1
        if not condition:
            raise AssertionError(f"qualification check {checks}")

    sequences = (
        tuple((ONE if t == 0 else ZERO, ZERO) for t in range(8)),
        tuple((ZERO, ONE if t == 0 else ZERO) for t in range(8)),
        tuple((ONE, ONE) for _ in range(8)),
        tuple((F((-1) ** t), F((-1) ** (t // 2))) for t in range(8)),
    )
    dynamics = objectives = descent_cases = omitted_gradient_cases = 0
    max_trace_error = max_trace_bound = max_gradient_l1_error = ZERO
    for a0, a1, cross, inputs in itertools.product(
            (F(-1, 2), ZERO, F(1, 2)),
            (F(-1, 2), ZERO, F(1, 2)),
            (F(-1, 4), ZERO, F(1, 4)), sequences):
        a = ((a0, ZERO), (cross, a1))
        rows = trace_recurrence(a, inputs)
        oracle = impulse_oracle(a, inputs)
        dynamics += 1
        for (exact, approximate, bound), reference in zip(rows, oracle, strict=True):
            err = inf_norm(sub(exact, approximate))
            require(exact == reference)
            require(err <= bound)
            require(approximate[0][1] == approximate[1][0] == 0)
            if cross == 0:
                require(exact == approximate and bound == 0)
            max_trace_error = max(max_trace_error, err)
            max_trace_bound = max(max_trace_bound, bound)
        exact, approximate, bound = rows[-1]
        for theta0, theta1, target in itertools.product(
                (F(-1, 2), ZERO, F(1, 2)),
                (F(-1, 2), ZERO, F(1, 2)),
                (F(-1), ZERO, ONE)):
            theta = (theta0, theta1)
            residual = terminal_loss(a, theta, inputs, target)[1]
            gradient = tuple(residual * v for v in exact[1])
            estimate = tuple(residual * v for v in approximate[1])
            require(gradient == quadratic_derivative(a, theta, inputs, target))
            gradient_error = sum((abs(x - y) for x, y in zip(gradient, estimate)), ZERO)
            upper = abs(residual) * bound
            require(gradient_error <= upper)
            if upper ** 2 < sum((g * g for g in estimate), ZERO):
                require(sum((g * e for g, e in zip(gradient, estimate)), ZERO) > 0)
                descent_cases += 1
            if estimate == (ZERO, ZERO) and gradient != (ZERO, ZERO):
                omitted_gradient_cases += 1
            max_gradient_l1_error = max(max_gradient_l1_error, gradient_error)
            objectives += 1

    a = ((F(1, 2), ZERO), (F(1, 4), F(1, 2)))
    inputs = ((ONE, ZERO), (ZERO, ZERO))
    exact, approximate, bound = trace_recurrence(a, inputs)[-1]
    gradient = quadratic_derivative(a, (ZERO, ZERO), inputs, ONE)
    estimate = tuple(-v for v in approximate[1])
    require(gradient == (F(-1, 4), ZERO))
    require(estimate == (ZERO, ZERO))
    require(bound == F(1, 4))
    # An explicit finite update establishes actual improvement for this example.
    require(terminal_loss(a, (F(1, 4), ZERO), inputs, ONE)[0]
            < terminal_loss(a, (ZERO, ZERO), inputs, ONE)[0])
    return encoded({
        "schema": "hepta.cell-credit.diagonal-trace-qualification.v1",
        "status": "PASS", "checks": checks, "dynamics": dynamics,
        "prefixes_per_dynamics": 8, "terminal_objectives": objectives,
        "descent_sufficient_condition_cases": descent_cases,
        "zero_estimate_with_nonzero_true_gradient_cases": omitted_gradient_cases,
        "max_trace_error_inf": max_trace_error,
        "max_trace_bound_inf": max_trace_bound,
        "max_gradient_l1_error": max_gradient_l1_error,
        "counterexample": {"full_gradient": gradient, "approximate_gradient": estimate,
                           "trace_error_bound": bound, "horizon": 2},
        "declared_logical_layout_elements": {"full": 4, "compressed_diagonal": 2},
        "python_reference_representation": {
            "approximate_positions_per_prefix": 4,
            "retains_all_prefixes": True,
            "memory_benchmark_performed": False,
        },
        "scope": {"parameters_frozen_within_sequence": True,
                  "initial_state_parameter_independent": True,
                  "terminal_squared_error_on_second_state": True,
                  "training_updates": 0, "T_D_E_reads": 0,
                  "external_library_runs": 0, "native_calls": 0},
        "wall_ns": time.monotonic_ns() - start,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    })


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = qualify()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({k: report[k] for k in ("status", "checks", "dynamics", "terminal_objectives", "wall_ns")}))


if __name__ == "__main__":
    main()
