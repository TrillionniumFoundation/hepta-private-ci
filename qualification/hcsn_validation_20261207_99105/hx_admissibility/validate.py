"""Reproduce the inadmissible root and qualify the versioned HX gate/projection."""
from dataclasses import asdict, replace
from pathlib import Path
import hashlib
import json
import math
import platform

import numpy as np
import scipy
from scipy.integrate import quad
from scipy.optimize import minimize

from gate import (
    AdmissibilityError, AdmissibleRolloverCell, Parameters, REFERENCE_PATH,
    assess, boundary_coefficients, project_debt_parameters, reference,
)


def independent_equity(cell, x):
    """Independent Green integration, with the unbounded exponential integrated exactly."""
    p = cell.params
    variance = p.volatility**2
    drift = p.rate - p.dividend - variance / 2
    z = math.sqrt(drift**2 + 2 * variance * p.rate) / variance
    a = drift / variance
    gamma = z + a

    def integrand(y):
        green = math.exp(a * (y - x) - z * abs(x - y))
        green *= -math.expm1(-2 * z * min(x, y)) / (z * variance)
        return green * (cell.bond(y) - cell.overhead)

    below = quad(integrand, 0, x, epsabs=2e-10, epsrel=2e-11)[0]
    above = quad(integrand, x, np.inf, epsabs=2e-10, epsrel=2e-11)[0]
    return cell.boundary * (math.exp(x) - math.exp(-gamma * x)) + below + above


def main():
    rng = np.random.default_rng(2026120799105)
    baseline = AdmissibleRolloverCell()
    baseline_rows = []
    for x in [1e-4, 1e-3, .01, .1, .5, 1., 2.]:
        h = min(x / 4, 1e-5)
        finite = (baseline.equity(x + h) - baseline.equity(x - h)) / (2 * h)
        exact = baseline.equity_gradient(x)
        quad_value = independent_equity(baseline, x)
        baseline_rows.append({
            "log_margin": x, "equity": baseline.equity(x), "green_quadrature": quad_value,
            "equity_absolute_discrepancy": abs(baseline.equity(x) - quad_value),
            "analytic_margin_derivative": exact, "finite_difference_derivative": finite,
            "derivative_scaled_discrepancy": abs(exact - finite) / (1 + abs(exact)),
        })
    witness_params = Parameters(rate=.05, dividend=.05, volatility=.1, premium=.2,
        maturity=.1, tax=.25, recovery=.4, annual_coupon=1., aggregate_face=40.)
    witness = reference.RolloverCell(witness_params)
    witness_report = assess(witness)
    witness_rows = [{"log_margin": x, "legacy_equity": witness.equity(x),
        "green_quadrature": independent_equity(witness, x)} for x in [.0001, .001, .01, .1]]
    try:
        AdmissibleRolloverCell(witness_params)
        wrapper_rejected = False
    except AdmissibilityError as exc:
        wrapper_rejected = exc.report["status"] == "rejected_local_qvi"

    statuses = {}
    admitted_min_equity = math.inf
    admitted_min_bond_difference = math.inf
    minimum_legacy_equity = math.inf
    stationary_root_failures = 0
    admitted_parameter_count = 0
    sampled = []
    grid = np.array([.001, .01, .05, .1, .3, .8, 1.5, 3.])
    for _ in range(1000):
        p = Parameters(rate=10**rng.uniform(-2, -.4), dividend=10**rng.uniform(-2, -.3),
            volatility=10**rng.uniform(-1, -.1), premium=10**rng.uniform(-4, -.1),
            maturity=10**rng.uniform(-1, 1), tax=rng.uniform(0, .6), recovery=rng.uniform(0, 1),
            annual_coupon=10**rng.uniform(-1, 2), aggregate_face=10**rng.uniform(0, 2))
        try:
            cell = reference.RolloverCell(p)
        except (ValueError, OverflowError, ZeroDivisionError):
            stationary_root_failures += 1
            continue
        report = assess(cell)
        statuses[report["status"]] = statuses.get(report["status"], 0) + 1
        minimum_legacy_equity = min(minimum_legacy_equity, cell.equity(.001))
        if report["status"] == "admitted_monotone_payoff":
            admitted_parameter_count += 1
            eq = [cell.equity(float(x)) for x in grid]
            debt = [cell.bond(float(x)) for x in grid]
            admitted_min_equity = min(admitted_min_equity, min(eq))
            admitted_min_bond_difference = min(admitted_min_bond_difference, min(np.diff(debt)))
        if len(sampled) < 8 and report["status"] != "admitted_monotone_payoff":
            sampled.append(report)

    projections = []
    _, guard_regression = project_debt_parameters(
        baseline.params, [.00010240420916150671, .0017])
    max_opt_difference = 0.0
    max_jacobian_difference = 0.0
    for case in range(50):
        p = baseline.params if case % 2 else witness_params
        target = rng.normal([4., 45.], [25., 50.])
        metric = (1., .02)
        updated, result = project_debt_parameters(p, target, metric=metric)
        coefficients = boundary_coefficients(p)
        guard, floor = result["guard"], result["floor"]
        q, alpha = p.rate + p.premium, p.recovery

        def constraints(x):
            B = float(coefficients @ x)
            return np.array([x[0] - floor, x[1] - floor, B - floor,
                (1 - guard) * x[1] - alpha * B,
                (1 - guard) * x[0] - q * alpha * B])

        sol = minimize(lambda x: .5 * np.sum(np.asarray(metric) * (x - target)**2),
            np.asarray(result["projected"]), method="SLSQP",
            jac=lambda x: np.asarray(metric) * (x - target),
            constraints={"type": "ineq", "fun": constraints},
            options={"ftol": 1e-11, "maxiter": 300})
        delta = abs(float(sol.fun) - result["objective"]) / (1 + result["objective"])
        max_opt_difference = max(max_opt_difference, delta)
        jacobian = np.zeros((2, 2))
        stable_active = True
        for j in range(2):
            direction = np.eye(2)[j] * 1e-4
            _, plus = project_debt_parameters(p, target + direction, metric=metric)
            _, minus = project_debt_parameters(p, target - direction, metric=metric)
            stable_active &= plus["active_constraints"] == minus["active_constraints"] == result["active_constraints"]
            jacobian[:, j] = (np.asarray(plus["projected"]) - np.asarray(minus["projected"])) / 2e-4
        if stable_active:
            error = float(np.max(np.abs(jacobian - result["target_jacobian"])))
            max_jacobian_difference = max(max_jacobian_difference, error)
        else:
            error = None
        result.update(slsqp_success=bool(sol.success), slsqp_scaled_objective_discrepancy=delta,
            jacobian_active_set_stable=bool(stable_active), jacobian_max_abs_discrepancy=error)
        projections.append(result)

    outcome = {
        "source_sha256": hashlib.sha256(REFERENCE_PATH.read_bytes()).hexdigest(),
        "runtime": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
        "seed": 2026120799105, "baseline": baseline.admissibility,
        "baseline_regression": baseline_rows,
        "counterexample": {"assessment": witness_report, "observations": witness_rows,
            "versioned_wrapper_rejected": wrapper_rejected},
        "random_domain_scan": {"attempted": 1000, "legacy_constructor_failures": stationary_root_failures,
            "statuses": statuses, "admitted_parameter_count": admitted_parameter_count,
            "admitted_minimum_grid_equity": admitted_min_equity,
            "admitted_minimum_grid_bond_increment": admitted_min_bond_difference,
            "minimum_legacy_equity_at_margin_001": minimum_legacy_equity, "examples": sampled},
        "projection": {"cases": len(projections), "maximum_scaled_slsqp_objective_discrepancy": max_opt_difference,
            "maximum_target_jacobian_discrepancy": max_jacobian_difference, "rows": projections},
        "cross_review_guard_regression": guard_regression,
    }
    checks = {
        "baseline_admitted": baseline.admissibility["status"] == "admitted_monotone_payoff",
        "baseline_green_agreement": max(row["equity_absolute_discrepancy"] for row in baseline_rows) < 1e-8,
        "baseline_gradient_regression": max(row["derivative_scaled_discrepancy"] for row in baseline_rows) < 2e-6,
        "counterexample_rejected": wrapper_rejected,
        "counterexample_independently_negative": all(row["green_quadrature"] < 0 for row in witness_rows),
        "admitted_scan_nonnegative": admitted_min_equity >= -1e-7,
        "admitted_scan_monotone_debt": admitted_min_bond_difference >= -1e-8,
        "convex_projection_regression": max_opt_difference < 1e-7,
        "projection_gradient_regression": max_jacobian_difference < 2e-7,
        "relative_guard_regression": bool(guard_regression["active_constraints"]) and
            min(guard_regression["actual_coupon_guard"], guard_regression["actual_principal_guard"]) >=
            guard_regression["guard"] - guard_regression["relative_guard_roundoff_allowance"],
        "all_returned_projection_guards": all(min(row["actual_coupon_guard"], row["actual_principal_guard"]) >=
            row["guard"] - row["relative_guard_roundoff_allowance"] for row in projections),
    }
    checks = {name: bool(value) for name, value in checks.items()}
    outcome["checks"] = checks
    outcome["passed"] = all(checks.values())
    output = Path(__file__).with_name("RESULTS.json")
    output.write_text(json.dumps(outcome, indent=2) + "\n")
    print(json.dumps({"passed": outcome["passed"], "checks": checks,
        "scan": outcome["random_domain_scan"] | {"examples": "see RESULTS.json"},
        "baseline_max_equity_discrepancy": max(row["equity_absolute_discrepancy"] for row in baseline_rows),
        "projection_objective_discrepancy": max_opt_difference,
        "projection_jacobian_discrepancy": max_jacobian_difference}, indent=2))
    if not outcome["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
