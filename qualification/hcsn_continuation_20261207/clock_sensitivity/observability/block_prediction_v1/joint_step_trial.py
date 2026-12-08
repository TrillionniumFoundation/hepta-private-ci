"""Conservative finite gates on actual fixed-TRAIN returns, without new directions."""
import math
import time

import gn_trial
import k20_inputs as original

ALPHAS = (0.5, 0.25, 0.125, 0.0625, 0.03125)
COST_KEYS = ("joint_trial_attempts", "joint_trial_accepted", "joint_trial_rejected",
    "joint_numeric_stops", "joint_gate_scalar_values", "joint_trial_wall_seconds", "joint_trial_CPU_seconds")


def protected(record):
    risk = record["risk_per_view_family"]
    if len(risk) != 2 or any(len(row) != 2 for row in risk):
        raise ValueError("four original view-family risks required")
    return {"view0_L": float(risk[0][0]), "view0_N": float(risk[0][1]),
        "view1_L": float(risk[1][0]), "view1_N": float(risk[1][1]), "weighted_mesh": float(record["mesh"])}


def run(g, baseline, historical, mapped, gradient_dot, alpha, cost, arrays):
    began, cpu = time.perf_counter(), time.process_time()
    cost["joint_trial_attempts"] += 1
    event = {"alpha": alpha, "joint_accepted": False, "status": "STOP_NUMERICAL_FAILURE",
        "original_alpha_one_is_historical_only": True, "positive_gate_tolerance": 0,
        "raw_slopes_used_for_gate": False, "numerical_interval_certificate": False}
    model, current, saved = baseline
    chosen = baseline
    try:
        if alpha not in ALPHAS:
            raise ValueError("fixed previously unexecuted five-alpha roster")
        proposal = gn_trial.one_trial(g, model, current, saved, mapped, gradient_dot, alpha, cost, arrays)
        event["original_J_trial"] = proposal[3]
        if proposal[3]["status"] == "STOP_NUMERICAL_FAILURE":
            cost["joint_numeric_stops"] += 1
            return chosen, event
        actual = proposal[3]["proposal"]
        old_h, new_h, candidate = protected(historical), protected(current), protected(actual)
        values = [historical["J"], current["J"], actual["J"], gradient_dot,
            *old_h.values(), *new_h.values(), *candidate.values()]
        cost["joint_gate_scalar_values"] += len(values)
        if not all(math.isfinite(v) for v in values) or gradient_dot >= 0 or \
                any(v < 0 for v in [historical["J"], current["J"], actual["J"],
                    *old_h.values(), *new_h.values(), *candidate.values()]):
            raise ArithmeticError("finite nonnegative actual risks and original descent model required")
        upper = {key: min(old_h[key], new_h[key]) for key in old_h}
        bound = min(historical["J"], current["J"]) + gn_trial.ARMIJO * alpha * gradient_dot
        checks = {"original_J_gate": proposal[3]["accepted"],
            "J_strictly_below_historical": actual["J"] < historical["J"],
            "J_strictly_below_reconstructed": actual["J"] < current["J"],
            "conservative_Armijo": math.isfinite(bound) and actual["J"] <= bound,
            **{key: candidate[key] <= upper[key] for key in upper}}
        event.update({"conservative_J_upper": min(historical["J"], current["J"]),
            "conservative_Armijo_rhs": bound, "conservative_protected_upper": upper,
            "candidate_protected": candidate, "checks": checks,
            "delta_from_historical": {key: candidate[key] - old_h[key] for key in upper},
            "delta_from_reconstructed": {key: candidate[key] - new_h[key] for key in upper},
            "J_delta_from_historical": actual["J"] - historical["J"],
            "J_delta_from_reconstructed": actual["J"] - current["J"]})
        if all(checks.values()):
            chosen = proposal[:3]
            event.update({"joint_accepted": True, "status": "PASS_FINITE_J_AND_ALL_PROTECTIONS"})
            cost["joint_trial_accepted"] += 1
        else:
            event["status"] = "REJECTED_FINITE_JOINT_GATE"
            cost["joint_trial_rejected"] += 1
    except (ArithmeticError, ValueError) as error:
        event["numeric_failure"] = repr(error)
        cost["joint_numeric_stops"] += 1
    finally:
        # The old selected_state keys describe the old J-only gate, not this joint gate.
        original.retain(arrays, "joint_selected_state", {**chosen[0], **chosen[2]}, cost)
        event["joint_selected_objective"] = chosen[1]
        wall, process = time.perf_counter() - began, time.process_time() - cpu
        event.update({"wall_seconds_including_capture": wall, "CPU_seconds": process})
        cost["joint_trial_wall_seconds"] += wall
        cost["joint_trial_CPU_seconds"] += process
    return chosen, event
