"""Independent capped branches, with raw-return persistence before selection."""
import numpy as np

import continue_k20 as bcd
import diagnose_final_gradient as gradient
import gn_direction
import gn_inputs as inputs
import gn_trial
import k20_diagnostics as diagnostics
import k20_inputs as original
import step_journal as journal


def begin(path, intent, cost, state):
    step = journal.StepJournal(path, intent, cost)
    arrays = {}
    state["active"] = {"directory": str(path), "arrays": arrays, "intent": intent, "event": None}
    return step, arrays


def finish(step, event, arrays, cost, before, state):
    event["cost_delta_before_seal"] = inputs.difference(cost, before)
    state["active"]["event"] = event
    receipt = step.seal(event, arrays)
    event["checkpoint"] = receipt
    event["cost_delta_including_seal"] = inputs.difference(cost, before)
    state["active"] = None
    return receipt["manifest_sha256"]


def run_gn(path, g, baseline, cache, prior, commit, cost, state):
    path.mkdir()
    model, current, saved = baseline
    row = {"method": "single_cached_reduced_GN", "events": [], "status": "NO_ACCEPTED_GN_TRIAL"}
    before = dict(cost)
    step, arrays = begin(path / "direction", {"source_commit": commit, "previous_checkpoint_sha256": prior,
        "kind": "one_cached_direction", "predictive_fit_authorized_here": False}, cost, state)
    mapped, direction = gn_direction.propose(cache["Hh_reducedGN_unsymmetrized"], cache["horizontal_gradient"], cache["Qperp"], cost, arrays)
    prior = finish(step, direction, arrays, cost, before, state)
    row["direction"] = direction
    if mapped is None:
        row.update({"status": direction["status"], "last_checkpoint": prior})
        return model, current, saved, row, None
    last_a = None
    for index, alpha in enumerate(gn_trial.ALPHAS, 1):
        before = dict(cost)
        step, arrays = begin(path / f"trial{index:02d}", {"source_commit": commit,
            "previous_checkpoint_sha256": prior, "alpha": alpha, "same_original_K20_start": True}, cost, state)
        chosen, record, values, event, stationarity = gn_trial.one_trial(g, *baseline, mapped,
            direction["gradient_dot"], alpha, cost, arrays)
        prior = finish(step, event, arrays, cost, before, state)
        row["events"].append(event)
        if event["accepted"]:
            # No parameter state advances until its raw checkpoint is durable.
            model, current, saved = chosen, record, values
            last_a = {"tag": step.path.name, "stationarity": stationarity}
            row["status"] = "ACCEPTED_ONE_GN_TRIAL"
            break
        if event["status"] == "STOP_NUMERICAL_FAILURE":
            row["status"] = event["status"]
            break
    row["last_checkpoint"] = prior
    return model, current, saved, row, last_a


def run_bcd(path, g, baseline, prior, commit, cost, state):
    path.mkdir()
    model, current, saved = baseline
    row = {"method": "three_original_B_QR_A_cycles", "events": [], "status": "COMPLETED_THREE_FIXED_CYCLES"}
    last_a = None
    for cycle in (1, 2, 3):
        for block in ("B", "A"):
            before = dict(cost)
            step, arrays = begin(path / f"cycle{cycle:02d}_{block}", {"source_commit": commit,
                "previous_checkpoint_sha256": prior, "cycle": cycle, "block": block, "before_J": current["J"]}, cost, state)
            chosen, record, values, event, stationarity = bcd.one_step(g, model, current, saved, cycle, block, cost, arrays)
            prior = finish(step, event, arrays, cost, before, state)
            model, current, saved = chosen, record, values
            row["events"].append(event)
            if event["accepted"]:
                last_a = None if block == "B" else {"tag": step.path.name, "stationarity": stationarity}
            if event["status"] == "STOP_NUMERICAL_FAILURE":
                row.update({"status": event["status"], "last_checkpoint": prior})
                return model, current, saved, row, last_a
    row["last_checkpoint"] = prior
    return model, current, saved, row, last_a


def final_report(path, g, initial, state_tuple, point, commit, cost, gradient_cost, state):
    model, current, saved, row, last_a = state_tuple
    before = dict(cost)
    step, arrays = begin(path / "final", {"source_commit": commit, "previous_checkpoint_sha256": row["last_checkpoint"],
        "kind": "actual_selected_state_and_fixed_final_diagnostic"}, cost, state)
    old = point["original_arrays"]
    identical = True
    for name in original.MODEL_KEYS:
        left, right = model[name].tobytes(), old["final__" + name].tobytes()
        cost["parameter_identity_bytes"] += len(left) + len(right)
        identical = identical and left == right
    original.retain(arrays, "final", {**model, **saved}, cost)
    row.update({"initial": initial, "final": current, "parameter_bits_unchanged": identical})
    try:
        if identical:
            row["final_gradient"] = {"cache_reused": True, "new_gradient_computations": 0,
                "original_K20_final_manifest_sha256": point["endpoint"]["manifest_sha256"],
                "original_diagnostic": point["original_result"]["final_gradient"]}
            original.retain(arrays, "cached_gradient", {key[10:]: value for key, value in old.items() if key.startswith("gradient__")}, cost)
        else:
            diagnostic, returned = diagnostics.final_gradient(gradient, g, model, saved, last_a, gradient_cost)
            row["final_gradient"] = {"cache_reused": False, "new_gradient_computations": 1, "diagnostic": diagnostic}
            original.retain(arrays, "gradient", returned, cost)
        refs = {"final": point["original_result"]["original_K3"], "references": point["original_result"]["original_references"]}
        row["reference_comparisons"] = diagnostics.reference_comparisons(current, refs)
        row["K20_J_ratio"] = current["J"] / initial["J"]
        row["K20_risk_family_ratio"] = (np.asarray(current["risk_per_family"]) / np.asarray(initial["risk_per_family"])).tolist()
    except (ArithmeticError, ValueError, np.linalg.LinAlgError) as error:
        row["final_diagnostic_failure"] = repr(error)
        row["numerical_parameters_and_prior_steps_retained"] = True
    event = {key: value for key, value in row.items() if key != "events"}
    finish(step, event, arrays, cost, before, state)
    row["final_checkpoint"] = event["checkpoint"]
    return row
