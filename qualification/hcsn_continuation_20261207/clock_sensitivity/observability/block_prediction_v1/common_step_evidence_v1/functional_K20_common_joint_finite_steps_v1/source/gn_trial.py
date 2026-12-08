"""One independent frozen Armijo trial; caller journals before state adoption."""
import time

import numpy as np

import block_math as math
import k20_inputs as original

ALPHAS = (1.0, 0.5, 0.25, 0.125, 0.0625, 0.03125)
ARMIJO = 1e-4
TRIAL_COST_KEYS = ("gn_trial_attempts", "gn_trial_accepted", "gn_trial_armijo_rejections",
    "gn_trial_numeric_stops", "gn_trial_elementwise_positions", "gn_trial_seconds", "gn_trial_process_seconds")


def one_trial(g, baseline_model, baseline_record, baseline_saved, mapped, gradient_dot, alpha, cost, arrays):
    """Return a finite candidate only if both actual original-J gates pass."""
    began, cpu = time.perf_counter(), time.process_time()
    cost["gn_trial_attempts"] += 1
    event = {"alpha": alpha, "armijo_c": ARMIJO, "gradient_dot": gradient_dot,
        "before_J": baseline_record["J"], "accepted": False, "status": "STOP_NUMERICAL_FAILURE",
        "cached_gradient_is_exact": False, "objective_is_exact_reduced_f": False}
    captures = {name: {} for name in ("qr", "warm_objective", "solver", "proposed_objective")}
    selected_model, selected_record, selected_saved = baseline_model, baseline_record, baseline_saved
    stationarity = None
    try:
        if alpha not in ALPHAS or not np.isfinite(gradient_dot) or gradient_dot >= 0 or mapped.shape != (28, 3):
            raise ArithmeticError("fixed_alpha_and_cached_model_descent")
        cost["gn_trial_elementwise_positions"] += 2 * mapped.size
        raw = {"basis": baseline_model["basis"] + alpha * mapped,
            "heads": baseline_model["heads"].copy(), "slow": baseline_model["slow"].copy()}
        original.retain(arrays, "independent_trial_start", raw, cost)
        transported, qr, qr_arrays = math.qr_transport(raw, cost, captures["qr"])
        event["qr"] = qr
        original.retain(arrays, "qr_transport", qr_arrays, cost)
        if transported is None:
            raise ArithmeticError(qr["status"])
        warm, warm_saved = math.evaluate(g, math.products(transported, cost), transported["slow"], cost, captures["warm_objective"])
        event["warm_objective"] = warm
        original.retain(arrays, "warm_state", {**transported, **warm_saved}, cost)
        proposal, solver, solver_arrays = math.solve(g, transported, "A", warm["J"], cost, captures["solver"])
        event["solver"] = solver
        original.retain(arrays, "solver", solver_arrays, cost)
        original.retain(arrays, "proposal_parameters", proposal, cost)
        if not solver["numerically_full_rank"]:
            raise ArithmeticError("STOP_NUMERICAL_BLOCK_RANK")
        proposed, saved = math.evaluate(g, math.products(proposal, cost), proposal["slow"], cost, captures["proposed_objective"])
        event["proposal"] = proposed
        original.retain(arrays, "proposal", {**proposal, **saved}, cost)
        event["proposal_identity_linf"] = original.compare(proposed["J"], solver["after_augmented_J"], "GN_same_actual_objective")
        armijo_rhs = baseline_record["J"] + ARMIJO * alpha * gradient_dot
        if not np.isfinite(armijo_rhs):
            raise ArithmeticError("finite_frozen_Armijo_bound")
        event.update({"armijo_rhs": armijo_rhs, "observed_J_strictly_decreased": proposed["J"] < baseline_record["J"],
            "observed_armijo_satisfied": proposed["J"] <= armijo_rhs})
        if event["observed_J_strictly_decreased"] and event["observed_armijo_satisfied"]:
            selected_model, selected_record, selected_saved = proposal, proposed, saved
            stationarity = solver_arrays["stationarity"].copy()
            event.update({"accepted": True, "status": "ACCEPTED_BY_BOTH_ACTUAL_J_GATES"})
            cost["gn_trial_accepted"] += 1
        else:
            event["status"] = "REJECTED_FINITE_ARMIJO_TRIAL"
            cost["gn_trial_armijo_rejections"] += 1
    except (ArithmeticError, ValueError, np.linalg.LinAlgError) as error:
        event["numeric_failure"] = repr(error)
        cost["gn_trial_numeric_stops"] += 1
    finally:
        for name, values in captures.items():
            original.retain(arrays, "raw_return_" + name, values, cost)
    original.retain(arrays, "selected_state", {**selected_model, **selected_saved}, cost)
    event["selected_objective"] = selected_record
    elapsed, process = time.perf_counter() - began, time.process_time() - cpu
    cost["gn_trial_seconds"] += elapsed
    cost["gn_trial_process_seconds"] += process
    event.update({"seconds_including_capture": elapsed, "process_seconds": process})
    return selected_model, selected_record, selected_saved, event, stationarity
