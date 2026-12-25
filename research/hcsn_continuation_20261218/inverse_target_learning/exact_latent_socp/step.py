"""One constrained edit, with every attempted finite candidate retained."""

import numpy as np

from ..physical_target_v3.persistence import CaseStore
from ..support import Ledger
from .chart import outputs
from .cone import InputRejected, assemble, maximum_abs, prepare, problem_arrays
from .solver import solve, validate_solution


def input_arrays(case):
    result = {name: np.asarray(case[name], dtype=np.float64)
              for name in ("A", "reference", "X", "Q", "L", "B", "bias")}
    result["labels"] = np.asarray(case["labels"])
    return result


def state_arrays(state, output, prefix):
    result = {prefix + ("normalized_physical_probability" if key == "probability" else key): value
              for key, value in state.items()}
    result.update({prefix + ("class_probability" if key == "probability" else key): value
                   for key, value in output.items()})
    return result


def complete(store, ledger, result):
    value = store.finish(result)
    value["ledger_after_manifest"] = ledger.snapshot()
    return value


def scaled_limit(protocol, *arrays):
    return protocol["checks"]["absolute_tolerance"] + protocol["checks"]["relative_tolerance"] * max(
        [1.0] + [maximum_abs(array) for array in arrays])


def run_case(case, chart, protocol, directory):
    ledger = Ledger()
    store = CaseStore(directory, ledger)
    common = {"case_id": case["id"], "kind": case["chart"],
              "rho": float(case["rho"]), "gamma_floor": float(case.get("gamma_floor", 0.0))}
    store.write("input", {**common, "status": "input"}, input_arrays(case))
    try:
        data = prepare(case, chart, protocol, ledger)
        with ledger.measure("initial_outputs"):
            initial = outputs(data["state"]["raw"], data["B"], data["bias"], data["labels"])
            ledger.count("readout_evaluations")
    except (InputRejected, ValueError) as error:
        code = error.code if isinstance(error, InputRejected) else str(error)
        return complete(store, ledger, {**common, "status": "input_rejected", "reason": code,
                                       "accepted": False, "solver_executed": False})
    geometry_arrays = {key: data[key] for key in
                       ("S", "K", "null", "singular", "lower", "upper", "jacobians")}
    geometry_arrays.update(state_arrays(data["state"], initial, "initial_"))
    store.write("geometry", {**common, "status": "prepared", "rank": data["rank"],
                              "rank_cutoff": data["rank_cutoff"],
                              "current_budget_norm": data["current_norm"]}, geometry_arrays)
    with ledger.measure("socp_assembly"):
        problem = assemble(data, ledger)
    store.write("problem", {**common, "status": "assembled", "cones": problem["cones"],
                             "quadratic_objective": "identically_zero",
                             "column_order": "vec_F(R),gamma"}, problem_arrays(problem))
    try:
        solver_record, solver_arrays = solve(problem, protocol["solver"]["settings"], ledger)
    except Exception as error:
        return complete(store, ledger, {**common, "status": "solver_error",
                                       "exception_type": type(error).__name__, "reason": str(error),
                                       "accepted": False, "solver_executed": True})
    with ledger.measure("solver_validation"):
        validation, extra_arrays = validate_solution(problem, solver_record, solver_arrays, protocol)
    store.write("solver", {**common, **solver_record, "validation": validation},
                {**solver_arrays, **extra_arrays})
    if not validation["validated"]:
        return complete(store, ledger, {**common, "status": "solver_validation_failed",
                                       "solver_status": solver_record["status"],
                                       "accepted": False, "validation": validation,
                                       "solver_executed": True})
    if solver_record["status"] == "PrimalInfeasible":
        return complete(store, ledger, {**common, "status": "primal_infeasible",
                                       "accepted": False, "validation": validation,
                                       "solver_executed": True})
    with ledger.measure("direction_validation"):
        m, n = data["A"].shape[0], data["X"].shape[1]
        R = solver_arrays["solver_x"][:-1].reshape(m, n, order="F")
        gamma = float(solver_arrays["solver_x"][-1])
        delta_A = R @ data["K"]
        actual_delta_z = delta_A @ data["X"]
        requested_gain = np.asarray([row @ R[:, pair[0]] for row, pair in
                                     zip(problem["directional_rows"], problem["pairs"])])
        actual_gain = np.asarray([row @ actual_delta_z[:, pair[0]] for row, pair in
                                  zip(problem["directional_rows"], problem["pairs"])])
        endpoint_norm = float(np.linalg.norm((data["A"] - data["reference"] + delta_A) @ data["L"]))
        metrics = {
            "rowspace_residual": maximum_abs(R - R @ data["K"] @ data["S"]),
            "nullspace_residual": maximum_abs(R @ data["null"]),
            "realization_residual": maximum_abs(actual_delta_z - R),
            "protected_residual": maximum_abs(delta_A @ data["Q"]),
            "lower_box_violation": max(0.0, float(np.max(data["lower"] - R))),
            "upper_box_violation": max(0.0, float(np.max(R - data["upper"]))),
            "budget_excess": max(0.0, endpoint_norm - data["rho"]),
            "requested_margin_violation": max(0.0, gamma - float(np.min(requested_gain))),
            "actual_margin_violation": max(0.0, gamma - float(np.min(actual_gain))),
            "gamma_floor_violation": max(0.0, data["gamma_floor"] - gamma)}
        # The actual A-path derivative is used in Armijo, not merely the requested R.
        min_per_sample = np.full(n, np.inf)
        for gain, (sample, _) in zip(actual_gain, problem["pairs"]):
            min_per_sample[sample] = min(min_per_sample[sample], gain)
        probability_y = initial["probability"][data["labels"], np.arange(n)]
        descent_bound = float(np.mean((1 - probability_y) * min_per_sample))
        direction_limit = scaled_limit(protocol, R, actual_delta_z, gamma, data["rho"])
        direction_validated = all(value <= direction_limit for value in metrics.values())
        positive = bool(np.min(actual_gain) > protocol["checks"]["positive_direction_floor"]
                        and descent_bound > 0)
    store.write("direction", {**common, "status": "validated" if direction_validated and positive else "rejected",
                               "gamma": gamma, "endpoint_budget_norm": endpoint_norm,
                               "metrics": metrics, "limit": direction_limit,
                               "positive_direction": positive, "descent_bound": descent_bound},
                {"requested_latent_increment": R, "delta_A": delta_A,
                 "actual_latent_increment": actual_delta_z,
                 "requested_linear_margin_gain": requested_gain,
                 "actual_linear_margin_gain": actual_gain,
                 "minimum_linear_margin_gain_per_sample": min_per_sample,
                 "full_step_A": data["A"] + delta_A,
                 "full_step_target_latent": data["state"]["latent"] + R})
    if not direction_validated or not positive:
        return complete(store, ledger, {**common, "status": "no_validated_positive_direction",
                                       "accepted": False, "solver_executed": True, "gamma": gamma,
                                       "direction_metrics": metrics, "positive_direction": positive})
    old_p = data["state"]["probability"]
    old_ce = initial["ce"]
    attempts = []
    for exponent in range(protocol["backtracking"]["maximum_exponent"] + 1):
        alpha = 2.0 ** (-exponent)
        candidate_A = data["A"] + alpha * delta_A
        target_latent = data["state"]["latent"] + alpha * R
        actual_latent = candidate_A @ data["X"]
        arrays = {"candidate_A": candidate_A, "target_latent": target_latent,
                  "actual_latent": actual_latent}
        ledger.count("finite_candidates_attempted")
        try:
            with ledger.measure("candidate_evaluation"):
                target_state = chart.state(target_latent)
                candidate_state = chart.state(actual_latent)
                candidate_output = outputs(candidate_state["raw"], data["B"], data["bias"], data["labels"])
                ledger.count("chart_forward_evaluations", 2)
                ledger.count("readout_evaluations")
                arrays.update({"target_" + ("normalized_physical_probability" if key == "probability" else key): value
                               for key, value in target_state.items()})
                arrays.update(state_arrays(candidate_state, candidate_output, "candidate_"))
                p = candidate_state["probability"]
                slack_ratio = float(np.min(np.minimum(p / old_p, (1 - p) / (1 - old_p))))
                budget_norm = float(np.linalg.norm((candidate_A - data["reference"]) @ data["L"]))
                margin_gain = candidate_output["margin"] - initial["margin"]
                ce_gain = old_ce - candidate_output["ce"]
                armijo_gain = protocol["backtracking"]["armijo_fraction"] * alpha * descent_bound
                ce_roundoff = protocol["checks"]["ce_roundoff_multiplier"] * np.finfo(np.float64).eps * max(
                    1.0, float(np.max(np.abs(old_ce))))
                finite_metrics = {
                    "half_slack_ratio": slack_ratio,
                    "cumulative_budget_norm": budget_norm,
                    "realization_residual": maximum_abs(actual_latent - target_latent),
                    "protected_residual": maximum_abs((candidate_A - data["A"]) @ data["Q"]),
                    "raw_replay_residual": maximum_abs(candidate_state["raw"] - target_state["raw"]),
                    "minimum_actual_margin_gain": float(np.min(margin_gain)),
                    "minimum_actual_ce_gain": float(np.min(ce_gain)),
                    "mean_actual_ce_gain": float(np.mean(ce_gain)),
                    "required_armijo_gain": armijo_gain,
                    "ce_roundoff_allowance": ce_roundoff}
                gates = {
                    "strict_half_slack": slack_ratio >= 0.5 - protocol["checks"]["half_slack_tolerance"],
                    "cumulative_budget": budget_norm <= data["rho"] + scaled_limit(protocol, data["rho"]),
                    "latent_realization": finite_metrics["realization_residual"] <= scaled_limit(
                        protocol, actual_latent, target_latent),
                    "protected_inputs": finite_metrics["protected_residual"] <= scaled_limit(
                        protocol, candidate_A, data["A"]),
                    "raw_replay": finite_metrics["raw_replay_residual"] <= scaled_limit(
                        protocol, candidate_state["raw"], target_state["raw"]),
                    "every_actual_margin_increases": bool(np.all(margin_gain > 0)),
                    "every_actual_ce_decreases": bool(np.all(ce_gain > 0)),
                    "mean_ce_armijo": float(np.mean(ce_gain)) + ce_roundoff >= armijo_gain}
                accepted = all(gates.values())
                arrays.update({"actual_margin_gain": margin_gain, "actual_ce_gain": ce_gain})
            record = {**common, "status": "accepted" if accepted else "rejected", "exponent": exponent,
                      "alpha": alpha, "gates": {key: bool(value) for key, value in gates.items()},
                      "metrics": finite_metrics}
        except (ValueError, FloatingPointError) as error:
            accepted = False
            record = {**common, "status": "candidate_domain_rejected", "exponent": exponent,
                      "alpha": alpha, "exception_type": type(error).__name__, "reason": str(error)}
        store.write("candidate_" + str(exponent).zfill(3), record, arrays)
        attempts.append({"exponent": exponent, "status": record["status"]})
        ledger.count("finite_candidates_accepted" if accepted else "finite_candidates_rejected")
        if accepted:
            return complete(store, ledger, {**common, "status": "accepted", "accepted": True,
                                           "solver_executed": True, "gamma": gamma, "alpha": alpha,
                                           "exponent": exponent, "metrics": finite_metrics,
                                           "attempts": attempts})
    return complete(store, ledger, {**common, "status": "line_search_exhausted", "accepted": False,
                                   "solver_executed": True, "gamma": gamma, "attempts": attempts})
