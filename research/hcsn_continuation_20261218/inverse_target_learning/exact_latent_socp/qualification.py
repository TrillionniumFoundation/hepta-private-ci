"""Frozen mathematical fixtures and checks, with no empirical data loader."""

import numpy as np

from .chart import Chart
from .cone import maximum_abs


def build_case(specification, protocol, ledger):
    case = dict(specification)
    if case.get("fixture") == "basis_4_in_5":
        A = np.zeros((4, 5))
        X = np.eye(5)[:, :4]
        Q = np.eye(5)[:, 4:]
        B = case["readout_scale"] * np.eye(4)
        chart = Chart(case["chart"], 4, protocol)
        with ledger.measure("fixture_preparation"):
            center_raw = chart.state(np.zeros((4, 1)))["raw"][:, 0]
            ledger.count("fixture_chart_evaluations")
            case.update({"A": A, "reference": A.copy(), "X": X, "Q": Q, "L": np.eye(5),
                         "B": B, "bias": -B @ center_raw, "labels": np.arange(4)})
    else:
        chart = Chart(case["chart"], np.asarray(case["A"]).shape[0], protocol)
    return case, chart


def check_case(case, chart, protocol, result, directory, ledger):
    expected = case["expected"]
    checks = {"expected_status": result["status"] == expected["status"]}
    details = {"expected": expected, "observed_status": result["status"]}
    arrays = {}
    if "reason" in expected:
        checks["expected_rejection_reason"] = result.get("reason") == expected["reason"]
    if expected["status"] == "input_rejected":
        checks["no_solver_call"] = not result.get("solver_executed", True)
    if expected["status"] == "primal_infeasible":
        checks["dual_separation_validated"] = bool(result.get("validation", {}).get("validated", False))
        checks["no_finite_candidate"] = not any(item["name"].startswith("candidate_") for item in result["shards"])
    if "solver_R" in expected and (directory / "solver.npz").exists():
        with ledger.measure("qualification_artifact_replay"):
            with np.load(directory / "solver.npz", allow_pickle=False) as saved:
                vector = saved["solver_x"]
        wanted = np.asarray(expected["solver_R"])
        observed = vector[:-1].reshape(wanted.shape, order="F")
        r_error = maximum_abs(observed - wanted)
        gamma_error = abs(float(vector[-1]) - expected["solver_gamma"])
        tolerance = protocol["checks"]["analytical_solution_tolerance"]
        checks["analytic_primal_optimum"] = r_error <= tolerance
        checks["analytic_common_margin_optimum"] = gamma_error <= tolerance
        details.update({"analytic_R_error": r_error, "analytic_gamma_error": gamma_error})
        arrays.update({"analytical_R": wanted, "observed_R": observed})
        if "minimum_endpoint_slack_ratio" in expected:
            original = chart.state(np.asarray(case["A"]) @ np.asarray(case["X"]))
            endpoint = chart.state(original["latent"] + observed)
            p, q = original["probability"], endpoint["probability"]
            ratio = float(np.min(np.minimum(q / p, (1 - q) / (1 - p))))
            checks["analytic_half_slack_endpoint"] = abs(ratio - expected["minimum_endpoint_slack_ratio"]) <= tolerance
            details["analytic_endpoint_slack_ratio"] = ratio
    elif "solver_R" in expected:
        checks["analytic_primal_optimum"] = False
        checks["analytic_common_margin_optimum"] = False
    if expected.get("jacobian_check"):
        with ledger.measure("finite_difference_validation"):
            z = np.asarray(case["A"]) @ np.asarray(case["X"])[:, :1]
            state = chart.state(z)
            analytic = chart.jacobians(state)[0]
            numeric = np.empty_like(analytic)
            step = protocol["checks"]["jacobian_step"]
            for column in range(z.shape[0]):
                delta = np.zeros_like(z)
                delta[column, 0] = step
                numeric[:, column] = (chart.state(z + delta)["raw"][:, 0]
                                      - chart.state(z - delta)["raw"][:, 0]) / (2 * step)
            ledger.count("qualification_only_chart_evaluations", 1 + 2 * z.shape[0])
            ledger.count("qualification_only_jacobian_evaluations")
            error = maximum_abs(analytic - numeric)
            checks["analytic_chart_jacobian"] = error <= protocol["checks"]["jacobian_absolute_tolerance"]
            details["jacobian_maximum_absolute_error"] = error
            arrays.update({"jacobian_analytic": analytic, "jacobian_central_difference": numeric,
                           "jacobian_latent": z})
    return {"case_id": case["id"], "status": "passed" if all(checks.values()) else "failed",
            "passed": bool(all(checks.values())), "checks": {key: bool(value) for key, value in checks.items()},
            **details}, arrays
