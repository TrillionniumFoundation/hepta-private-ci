"""Label-only encoder edits; this API receives no heldout data or teacher."""

import numpy as np

from . import geometry, population


def measured_forward(kind, encoder, inputs, readout, bias, protocol, ledger):
    with ledger.measure(kind + "_forward"):
        ledger.count(kind + "_forward_attempts")
        result = population.forward(encoder, inputs, readout, bias, protocol)
        ledger.count(kind + "_forward_completed")
        ledger.count(kind + "_forward_examples", inputs.shape[1])
        ledger.count(kind + "_population_vectors", inputs.shape[1] * protocol["dimensions"]["populations"])
        return result


def fit(encoder, inputs, labels, protected, readout, bias, mode, protocol,
        ledger, record, arrays, persist):
    initial = encoder.copy()
    encoder = encoder.copy()
    prepared, geometry_record = geometry.prepare(inputs, labels, protected, readout,
                                                   mode, protocol, ledger)
    arrays.update(prepared)
    record["geometry"] = geometry_record
    current = measured_forward("initial_train", encoder, inputs, readout, bias, protocol, ledger)
    current_metrics, current_losses, _ = population.metrics(current["logits"], labels)
    record.update({"initial_train": current_metrics, "steps": [], "updates_completed": 0})
    arrays.update({"initial_train_logits": current["logits"], "initial_train_losses": current_losses,
                   "initial_train_raw": current["raw"], "initial_train_latent": current["latent"]})
    if protected.shape[1]:
        old_protected = measured_forward("protected", encoder, protected, readout, bias, protocol, ledger)
        arrays["initial_protected_logits"] = old_protected["logits"]
    persist()
    settings = protocol["algorithm"]
    inverse = prepared["projected_input_pseudoinverse"]
    row_projection = prepared["input_row_projection"]
    for step in range(settings["maximum_updates"]):
        step_record = {"step": step, "mean_ce_before": current_metrics["mean_ce"], "candidates": []}
        record["steps"].append(step_record)
        arrays[f"step_{step:02d}_A_before"] = encoder.copy()
        accepted = False
        for exponent in range(31):
            eta = 2.0 ** (-exponent)
            prefix = f"step_{step:02d}_candidate_{exponent:02d}_"
            ledger.count("candidate_attempts")
            candidate = {"exponent": exponent, "eta": eta, "status": "running"}
            step_record["candidates"].append(candidate)
            with ledger.measure("candidate_target_arithmetic"):
                target = current["raw"] + eta * prepared["raw_direction"]
                ideal_logits = current["logits"] + eta * prepared["logit_direction"]
                ideal_metrics, ideal_losses, _ = population.metrics(ideal_logits, labels)
                arrays[prefix + "raw_target"] = target
                arrays[prefix + "ideal_logits"] = ideal_logits
                arrays[prefix + "ideal_losses"] = ideal_losses
                candidate["ideal_mean_ce"] = ideal_metrics["mean_ce"]
            recovered = population.inverse_target(target, protocol, ledger)
            arrays[prefix + "inverse_parameters"] = recovered["parameters"]
            arrays[prefix + "inverse_available"] = recovered["available"]
            candidate["inverse_records"] = recovered["records"]
            reason = "inverse_rejected"
            if recovered["complete"]:
                with ledger.measure("rowspace_feasibility"):
                    ledger.count("rowspace_checks")
                    target_latent = recovered["latent"]
                    change = target_latent - current["latent"]
                    magnitude = float(np.linalg.norm(change))
                    residual = change @ row_projection - change
                    relative = float(np.linalg.norm(residual) / magnitude) if magnitude > 0 else None
                    candidate.update({"latent_target_increment_norm": magnitude,
                                      "relative_rowspace_residual": relative})
                    arrays[prefix + "latent_target"] = target_latent
                    arrays[prefix + "latent_increment"] = change
                    arrays[prefix + "rowspace_residual"] = residual
                reason = "rowspace_incompatible" if magnitude > 0 else "unresolved_zero_target"
                if relative is not None and relative <= settings["relative_rowspace_residual_tolerance"]:
                    with ledger.measure("weight_solve"):
                        ledger.count("weight_solves")
                        delta = change @ inverse
                        proposed = encoder + delta
                        delta_norm = float(np.linalg.norm(delta))
                        latent_error = float(np.linalg.norm(delta @ inputs - change) / magnitude)
                        protection_error = float(np.linalg.norm(delta @ protected) / delta_norm) if delta_norm > 0 else None
                        arrays[prefix + "delta_A"] = delta
                        arrays[prefix + "proposed_A"] = proposed
                        candidate.update({"delta_A_norm": delta_norm,
                                          "relative_latent_target_residual": latent_error,
                                          "relative_protection_residual": protection_error})
                    reason = "forward_rejected"
                    try:
                        result = measured_forward("acceptance", proposed, inputs, readout, bias, protocol, ledger)
                        with ledger.measure("acceptance_arithmetic"):
                            next_metrics, next_losses, _ = population.metrics(result["logits"], labels)
                            raw_norm = float(np.linalg.norm(target - current["raw"]))
                            logit_norm = float(np.linalg.norm(eta * prepared["logit_direction"]))
                            raw_error = float(np.linalg.norm(result["raw"] - target) / raw_norm) if raw_norm > 0 else None
                            logit_error = float(np.linalg.norm(result["logits"] - ideal_logits) / logit_norm) if logit_norm > 0 else None
                            guard = settings["ce_decrease_roundoff_factor"] * np.finfo(float).eps * max(1.0, current_metrics["mean_ce"])
                            decrease = current_metrics["mean_ce"] - next_metrics["mean_ce"]
                            gates = {"latent": latent_error <= settings["relative_latent_target_residual_tolerance"],
                                     "protection": protection_error is not None and protection_error <= settings["relative_protection_residual_tolerance"],
                                     "raw": raw_error is not None and raw_error <= settings["relative_raw_target_residual_tolerance"],
                                     "logits": logit_error is not None and logit_error <= settings["relative_logit_target_residual_tolerance"],
                                     "mean_ce_decrease": bool(decrease > guard)}
                            candidate.update({"actual_train": next_metrics, "mean_ce_decrease": decrease,
                                              "minimum_example_ce_decrease": float(np.min(current_losses - next_losses)),
                                              "ce_roundoff_guard": guard, "relative_raw_target_residual": raw_error,
                                              "relative_logit_target_residual": logit_error, "gates": gates})
                            arrays[prefix + "actual_raw"] = result["raw"]
                            arrays[prefix + "actual_logits"] = result["logits"]
                            arrays[prefix + "actual_losses"] = next_losses
                            accepted = all(gates.values())
                            reason = "accepted" if accepted else "acceptance_gate_rejected"
                        if accepted:
                            encoder, current = proposed, result
                            current_metrics, current_losses = next_metrics, next_losses
                            record["updates_completed"] += 1
                    except ValueError as error:
                        candidate["forward_rejection"] = str(error)
            candidate["status"] = reason
            ledger.count("candidate_accepted" if accepted else "candidate_rejected")
            candidate["ledger_before_persist"] = ledger.snapshot()
            persist()
            if accepted:
                step_record.update({"accepted_exponent": exponent, "accepted_eta": eta,
                                    "mean_ce_after": current_metrics["mean_ce"]})
                break
        arrays[f"step_{step:02d}_A_after"] = encoder.copy()
        if not accepted:
            record["status"] = "stalled"
            break
    else:
        record["status"] = "completed_updates"
    record["final_train"] = current_metrics
    record["encoder_change_norm"] = float(np.linalg.norm(encoder - initial))
    record["total_protected_latent_residual"] = float(np.linalg.norm((encoder - initial) @ protected))
    arrays.update({"A_final": encoder, "final_train_logits": current["logits"],
                   "final_train_losses": current_losses, "final_train_raw": current["raw"],
                   "final_train_latent": current["latent"]})
    if protected.shape[1]:
        new_protected = measured_forward("protected", encoder, protected, readout, bias, protocol, ledger)
        arrays["final_protected_logits"] = new_protected["logits"]
        record["protected_logit_maximum_absolute_error"] = float(np.max(np.abs(
            new_protected["logits"] - arrays["initial_protected_logits"])))
    persist()
    return encoder
