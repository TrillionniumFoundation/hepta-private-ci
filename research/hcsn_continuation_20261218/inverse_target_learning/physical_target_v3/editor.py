"""Label-only physical targets, analytic margin directions and exact A solves."""

import numpy as np

from .. import population
from . import direction
from .operators import physical_features


def measured_forward(kind, encoder, inputs, readout, bias, protocol, ledger):
    with ledger.measure(kind + "_forward"):
        ledger.count(kind + "_forward_attempts")
        result = population.forward(encoder, inputs, readout, bias, protocol)
        ledger.count(kind + "_forward_completed")
        ledger.count(kind + "_forward_examples", inputs.shape[1])
        ledger.count(kind + "_population_vectors", inputs.shape[1] * protocol["dimensions"]["populations"])
        return result


def fit(initial, inputs, labels, protected, readout, bias, protocol, ledger, store):
    encoder = initial.copy()
    settings = protocol["algorithm"]
    geometry, geometry_info = direction.prepare(inputs, protected, protocol, ledger)
    current = measured_forward("initial_train", encoder, inputs, readout, bias, protocol, ledger)
    score, losses, _ = population.metrics(current["logits"], labels)
    record = {"initial_train": score, "input_geometry": geometry_info,
              "steps": [], "updates_completed": 0, "status": "running"}
    initial_arrays = {**geometry, **{"initial_" + k: v for k, v in current.items()}, "initial_losses": losses}
    if protected.shape[1]:
        old_protected = measured_forward("protected_initial", initial, protected, readout, bias, protocol, ledger)
        initial_arrays["initial_protected_logits"] = old_protected["logits"]
    store.write("initial_state", {"metrics": score, "input_geometry": geometry_info}, initial_arrays)
    inverse = geometry["projected_input_pseudoinverse"]
    row_projection = geometry["input_row_projection"]
    low = np.asarray(protocol["physical_box"]["lower"])[None, :, None]
    high = np.asarray(protocol["physical_box"]["upper"])[None, :, None]
    width = high - low
    initial_slack = np.minimum((current["physical"] - low) / width, (high - current["physical"]) / width)
    for step in range(settings["maximum_updates"]):
        validation = direction.solve(current["physical"], current["logits"], labels, readout, protocol, ledger)
        direction_info = {key: value for key, value in validation.items() if key != "arrays"}
        step_record = {"step": step, "mean_ce_before": score["mean_ce"],
                       "direction": direction_info, "candidates": []}
        record["steps"].append(step_record)
        store.write(f"step_{step:02d}_direction", direction_info,
                    {"A_before": encoder, **{"current_" + k: v for k, v in current.items()},
                     **validation["arrays"]})
        if not validation["complete"]:
            record["status"] = "direction_rejected"
            break
        accepted = False
        old_margins = direction.margin_values(current["logits"], labels)
        for exponent in range(settings["candidate_exponents"]):
            alpha = 2.0 ** (-exponent)
            candidate = {"step": step, "exponent": exponent, "alpha": alpha, "status": "running"}
            arrays = {}
            ledger.count("candidate_attempts")
            reason = "candidate_exception"
            try:
                with ledger.measure("physical_target_arithmetic"):
                    physical = current["physical"] + alpha * validation["arrays"]["physical_direction"]
                    arrays["physical_target"] = physical
                    target = physical_features(physical, protocol)
                    ledger.count("target_physical_forward_calls")
                    ledger.count("target_population_vectors", physical.shape[0] * physical.shape[2])
                    latent = (np.log(physical - low) - np.log(high - physical)).reshape(current["latent"].shape)
                    if not np.isfinite(latent).all():
                        raise ValueError("nonfinite target latent")
                    target_logits = readout @ target + bias[:, None]
                    target_score, target_losses, _ = population.metrics(target_logits, labels)
                    target_margins = direction.margin_values(target_logits, labels)
                    target_increment = target_margins - old_margins
                    left_ratio = (physical - low) / (current["physical"] - low)
                    right_ratio = (high - physical) / (high - current["physical"])
                    minimum_slack_ratio = float(min(left_ratio.min(), right_ratio.min()))
                    margin_guard = settings["margin_roundoff_factor"] * float(np.finfo(float).eps) * max(
                        1.0, float(np.max(np.abs(current["logits"]))), float(np.max(np.abs(target_logits))))
                    candidate.update({"target_train": target_score,
                        "target_minimum_margin_increment": float(target_increment.min()),
                        "minimum_slack_ratio": minimum_slack_ratio, "margin_roundoff_guard": margin_guard})
                    arrays.update({"latent_target": latent, "raw_target": target,
                                   "target_logits": target_logits, "target_losses": target_losses,
                                   "target_margin_increment": target_increment})
                    target_ok = bool(minimum_slack_ratio >= 1 - settings["slack_fraction"] - settings["slack_roundoff_tolerance"]
                                     and np.all(target_increment > margin_guard))
                reason = "physical_target_margin_rejected"
                if target_ok:
                    with ledger.measure("rowspace_feasibility"):
                        ledger.count("rowspace_checks")
                        change = latent - current["latent"]
                        magnitude = float(np.linalg.norm(change))
                        residual = change @ row_projection - change
                        relative = float(np.linalg.norm(residual) / magnitude) if magnitude > 0 else None
                        candidate.update({"latent_target_increment_norm": magnitude,
                                          "relative_rowspace_residual": relative})
                        arrays.update({"latent_increment": change, "rowspace_residual": residual})
                    reason = "rowspace_incompatible" if magnitude > 0 else "unresolved_zero_target"
                    if relative is not None and relative <= settings["relative_rowspace_residual_tolerance"]:
                        with ledger.measure("weight_solve"):
                            ledger.count("weight_solves")
                            delta = change @ inverse
                            proposed = encoder + delta
                            delta_norm = float(np.linalg.norm(delta))
                            latent_error = float(np.linalg.norm(delta @ inputs - change) / magnitude)
                            protection_error = float(np.linalg.norm(delta @ protected) / delta_norm) if delta_norm > 0 else None
                            arrays.update({"delta_A": delta, "proposed_A": proposed})
                            candidate.update({"delta_A_norm": delta_norm,
                                "relative_latent_target_residual": latent_error,
                                "relative_protection_residual": protection_error})
                        result = measured_forward("acceptance", proposed, inputs, readout, bias, protocol, ledger)
                        with ledger.measure("acceptance_arithmetic"):
                            next_score, next_losses, _ = population.metrics(result["logits"], labels)
                            raw_norm = float(np.linalg.norm(target - current["raw"]))
                            logit_norm = float(np.linalg.norm(target_logits - current["logits"]))
                            raw_error = float(np.linalg.norm(result["raw"] - target) / raw_norm) if raw_norm > 0 else None
                            logit_error = float(np.linalg.norm(result["logits"] - target_logits) / logit_norm) if logit_norm > 0 else None
                            actual_margin = direction.margin_values(result["logits"], labels) - old_margins
                            actual_slack_ratio = float(min(
                                ((result["physical"] - low) / (current["physical"] - low)).min(),
                                ((high - result["physical"]) / (high - current["physical"])).min()))
                            guard = settings["ce_decrease_roundoff_factor"] * float(np.finfo(float).eps) * max(1.0, score["mean_ce"])
                            decrease = score["mean_ce"] - next_score["mean_ce"]
                            armijo = settings["armijo_fraction"] * alpha * validation["mean_ce_descent_lower_bound"]
                            gates = {
                                "latent": bool(latent_error <= settings["relative_latent_target_residual_tolerance"]),
                                "protection": bool(protection_error is not None and protection_error <= settings["relative_protection_residual_tolerance"]),
                                "raw": bool(raw_error is not None and raw_error <= settings["relative_raw_target_residual_tolerance"]),
                                "logits": bool(logit_error is not None and logit_error <= settings["relative_logit_target_residual_tolerance"]),
                                "all_actual_margins": bool(np.all(actual_margin > margin_guard)),
                                "actual_slack": bool(actual_slack_ratio >= 1 - settings["slack_fraction"] - settings["slack_roundoff_tolerance"]),
                                "all_actual_example_ce": bool(np.all(losses > next_losses)),
                                "mean_ce_decrease": bool(decrease > guard),
                                "armijo_decrease": bool(decrease >= armijo)}
                            candidate.update({"actual_train": next_score, "mean_ce_decrease": decrease,
                                "minimum_example_ce_decrease": float(np.min(losses - next_losses)),
                                "minimum_actual_margin_increment": float(actual_margin.min()),
                                "minimum_actual_slack_ratio": actual_slack_ratio,
                                "ce_roundoff_guard": guard, "armijo_required_mean_decrease": armijo,
                                "relative_raw_target_residual": raw_error,
                                "relative_logit_target_residual": logit_error, "gates": gates})
                            arrays.update({"actual_" + k: v for k, v in result.items()})
                            arrays.update({"actual_losses": next_losses, "actual_margin_increment": actual_margin})
                            accepted = all(gates.values())
                            reason = "accepted" if accepted else "acceptance_gate_rejected"
                        if accepted:
                            encoder, current, score, losses = proposed, result, next_score, next_losses
                            record["updates_completed"] += 1
            except Exception as error:
                candidate["error"] = {"type": type(error).__name__, "message": str(error)}
                reason = "candidate_exception"
            candidate["status"] = reason
            ledger.count("candidate_accepted" if accepted else "candidate_rejected")
            candidate["ledger_before_persist"] = ledger.snapshot()
            step_record["candidates"].append(candidate)
            store.write(f"step_{step:02d}_candidate_{exponent:02d}", candidate, arrays)
            if accepted:
                step_record.update({"accepted_exponent": exponent, "accepted_alpha": alpha,
                                    "mean_ce_after": score["mean_ce"]})
                break
        if not accepted:
            record["status"] = "stalled"
            break
    else:
        record["status"] = "completed_updates"
    final_slack = np.minimum((current["physical"] - low) / width, (high - current["physical"]) / width)
    record.update({"final_train": score, "encoder_change_norm": float(np.linalg.norm(encoder - initial)),
        "total_protected_latent_residual": float(np.linalg.norm((encoder - initial) @ protected)),
        "minimum_initial_normalized_slack": float(initial_slack.min()),
        "minimum_final_normalized_slack": float(final_slack.min()),
        "minimum_final_to_initial_slack_ratio": float((final_slack / initial_slack).min()),
        "exact_arithmetic_slack_ratio_lower_bound": float((1 - settings["slack_fraction"]) ** record["updates_completed"]),
        "floating_gate_slack_ratio_lower_bound": float((1 - settings["slack_fraction"] - settings["slack_roundoff_tolerance"]) ** record["updates_completed"])})
    final_arrays = {"A_final": encoder, **{"final_" + k: v for k, v in current.items()}, "final_losses": losses}
    if protected.shape[1]:
        new_protected = measured_forward("protected_final", encoder, protected, readout, bias, protocol, ledger)
        final_arrays["final_protected_logits"] = new_protected["logits"]
        record["protected_logit_maximum_absolute_error"] = float(np.max(np.abs(
            new_protected["logits"] - old_protected["logits"])))
    store.write("final_state", {key: value for key, value in record.items() if key != "steps"}, final_arrays)
    return encoder, record
