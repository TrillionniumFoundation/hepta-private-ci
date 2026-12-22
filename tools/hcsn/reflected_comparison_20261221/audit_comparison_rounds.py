"""Saved batch directions, candidate choices and checkpoint reconstruction."""
import math

import numpy as np

from audit_comparison_values import (GAIN_MIN, INDICES, TAUS, bits, check_metric,
                                     effective, frozen, installation, predictions,
                                     requested, shaped)


def counter_template(retained=0, omitted=0, vjp=0):
    return {"retained_forward_attempts": retained, "retained_forward_successes": retained,
            "retained_forward_steps": 80*retained, "omitted_forward_attempts": omitted,
            "omitted_forward_successes": omitted, "omitted_forward_steps": 80*omitted,
            "vjp_attempts": vjp, "vjp_successes": vjp, "reverse_steps": 80*vjp,
            "candidate_attempts": 0, "candidate_evaluated": 0, "candidate_rejected": 0,
            "direct_attempts": 0, "direct_returns": 0, "direct_unusable": 0,
            "plain_update_attempts": 0, "plain_update_applied": 0,
            "completed_rounds": 0, "selected_updates": 0}


def direction(audit, directory, arm, current):
    name = str(directory.relative_to(audit.execution))
    record = audit.json(directory / "DIRECTION.json")
    base = shaped(record["current_effective"], (4, 8))
    audit.close(name+":current_effective", base, effective(current), atol=2e-14, rtol=2e-14)
    if arm == "direct_search":
        audit.check(name+":no_saved_BP_gradient", not (directory / "GRADIENT.json").exists())
        direct = audit.json(directory / "direct" / "DIRECT_SUMMARY.json")
        work = audit.json(directory / "DIRECT_WORK.json")
        audit.check(name+":direct_usable", record["usable"] == direct["usable"])
        audit.check(name+":direct_returned_without_invariant_failure", direct["fatal_invariant_failure"] is False)
        audit.check(name+":direct_counters_copy", work["operations"] == direct["counters"])
        expected = shaped(direct["uncapped_effective_direction"], (4, 8))
    else:
        gradient = audit.json(directory / "GRADIENT.json")
        raw = shaped(gradient["raw_mean_all166"], (166,))
        stored = shaped(gradient["effective_mean32"], (4, 8))
        transformed = raw[INDICES].copy()
        for u in range(4):
            for j in (6, 7):
                value = float(current[INDICES[u, j]])
                exponential = math.exp(-abs(value))
                slope = 1/(1+exponential) if value >= 0 else exponential/(1+exponential)
                transformed[u, j] /= slope
        audit.close(name+":raw_to_effective_gradient", stored, transformed, atol=2e-13, rtol=2e-13)
        expected = -.01*stored
        audit.check(name+":BP_direction_usable", record["usable"] is True)
    if not record["usable"]:
        audit.check(name+":unusable_only_direct", arm == "direct_search")
        audit.check(name+":unusable_null_directions", record["uncapped"] is None and record["capped"] is None)
        return record, base, None
    uncapped = shaped(record["uncapped"], (4, 8))
    capped = shaped(record["capped"], (4, 8))
    audit.close(name+":uncapped_direction", uncapped, expected, atol=2e-14, rtol=2e-14)
    audit.check(name+":uncapped_direction_bits", np.array_equal(bits(uncapped), bits(expected)))
    maximum = float(np.max(np.abs(uncapped)))
    factor = .01/maximum if maximum > .01 else 1.0
    audit.close(name+":cap_factor", record["cap_factor"], factor, atol=1e-16, rtol=2e-14)
    audit.close(name+":uniform_capped_direction", capped, factor*uncapped, atol=1e-16, rtol=2e-14)
    audit.check(name+":cap_bits", bits(record["cap_factor"]) == bits(factor)
                and np.array_equal(bits(capped), bits(factor*uncapped)))
    audit.check(name+":direction_cap", float(np.max(np.abs(capped))) <= .01+4e-18)
    return record, base, capped


def illegal_reason(audit, name, target, record):
    gains = target[:, 6:]
    domain_failure = np.any(gains < GAIN_MIN)
    near_roundtrip_floor = np.any(np.abs(gains-GAIN_MIN) <= 32*math.ulp(GAIN_MIN))
    audit.check(name+":illegal_domain_or_roundtrip_floor", domain_failure or near_roundtrip_floor)
    audit.check(name+":explicit_rejection_reason", isinstance(record.get("reason"), str) and bool(record["reason"]))
    audit.check(name+":no_installed_claim", record["installed_effective"] is None)


def search(audit, directory, current, anchor, base, capped, baseline, indices, labels, counts):
    name = str(directory.relative_to(audit.execution))
    selection = audit.json(directory / "SELECTION.json")
    selected = current.copy()
    best = None
    candidates, encoding = [], []
    audit.check(name+":eight_selection_records", len(selection["candidates"]) == 8)
    for index, tau in enumerate(TAUS):
        child = directory / f"candidate_{index}"
        record = audit.json(child / "CANDIDATE.json")
        prefix = name+f":candidate_{index}"
        audit.check(prefix+":selection_record_copy", record == selection["candidates"][index])
        audit.check(prefix+":index_and_tau", record["index"] == index and record["tau"] == tau)
        if capped is None:
            audit.check(prefix+":unusable_not_attempted", record["status"] == "not_attempted_unusable_direction")
            audit.check(prefix+":unusable_no_values", record["requested_effective"] is None and record["installed_effective"] is None)
            audit.check(prefix+":unusable_not_evaluated", record["evaluated"] is False and record["acceptable"] is False)
            audit.check(prefix+":unusable_no_predictions", not (child / "PREDICTIONS.csv").exists())
            candidates.append({"tau": tau, "status": record["status"]})
            continue
        counts["candidate_attempts"] += 1
        target = shaped(record["requested_effective"], (4, 8))
        audit.close(prefix+":requested_coordinates", target, requested(base, capped, tau), atol=2e-14, rtol=2e-14)
        audit.check(prefix+":requested_coordinate_bits", np.array_equal(bits(target), bits(requested(base, capped, tau))))
        check_metric(audit, prefix+":baseline", record["baseline"], baseline)
        if record["status"] == "illegal_installation":
            illegal_reason(audit, prefix, target, record)
            audit.check(prefix+":illegal_not_evaluated", record["evaluated"] is False and record["acceptable"] is False)
            audit.check(prefix+":illegal_no_predictions", not (child / "PREDICTIONS.csv").exists())
            counts["candidate_rejected"] += 1
            candidates.append({"tau": tau, "status": record["status"]})
            continue
        audit.check(prefix+":evaluated_status", record["status"] == "evaluated" and record["evaluated"] is True)
        parameters = audit.parameters(child / "PARAMETERS.f64le")
        frozen(audit, prefix+":initializer", anchor, parameters)
        encoding.append(installation(audit, prefix, current, target, parameters, base))
        realized = shaped(record["installed_effective"], (4, 8))
        audit.close(prefix+":recorded_realized", realized, effective(parameters), atol=2e-14, rtol=2e-14)
        values = predictions(audit, child / "PREDICTIONS.csv", parameters, indices, labels)
        metric = values["metric"]
        check_metric(audit, prefix+":fit_batch", record["fit_batch"], metric)
        acceptable = metric["mean_ce"] < baseline["mean_ce"]-1e-10 and metric["correct"] >= baseline["correct"]
        audit.check(prefix+":acceptance_gate", record["acceptable"] == acceptable)
        counts["candidate_evaluated"] += 1
        counts["candidate_rejected"] += int(not acceptable)
        counts["omitted_forward_attempts"] += metric["examples"]
        if acceptable and (best is None or metric["mean_ce"] < best[1]):
            best = (index, metric["mean_ce"])
            selected = parameters.copy()
        candidates.append({"tau": tau, "status": record["status"], "acceptable": acceptable,
                           "mean_ce": metric["mean_ce"], "correct": metric["correct"]})
    selected_index = best[0] if best is not None else None
    selected_tau = TAUS[selected_index] if selected_index is not None else None
    audit.check(name+":minimum_CE_tie_order", selection["selected_index"] == selected_index and selection["selected_tau"] == selected_tau)
    return selected, {"selected_index": selected_index, "selected_tau": selected_tau,
                      "candidates": candidates, "installation_checks": encoding}


def plain(audit, directory, current, anchor, base, capped, checkpoint, counts):
    name = str(directory.relative_to(audit.execution))
    record = audit.json(directory / "PLAIN_UPDATE.json")
    audit.check(name+":plain_selection_copy", record == audit.json(directory / "SELECTION.json"))
    audit.check(name+":plain_no_search", record["candidate_forward_evaluations"] == 0 and record["batch_improvement_gate"] is False)
    audit.check(name+":plain_tau", record["tau"] == 1.0)
    audit.check(name+":plain_no_candidate_directories", not list(directory.glob("candidate_*")))
    target = shaped(record["requested_effective"], (4, 8))
    audit.close(name+":plain_requested", target, requested(base, capped, 1.0), atol=2e-14, rtol=2e-14)
    audit.check(name+":plain_requested_bits", np.array_equal(bits(target), bits(requested(base, capped, 1.0))))
    counts["plain_update_attempts"] += 1
    if record["status"] == "illegal_installation":
        illegal_reason(audit, name, target, record)
        return current.copy(), {"status": record["status"], "installation_checks": []}
    audit.check(name+":plain_applied", record["status"] == "applied_legal_update")
    frozen(audit, name+":initializer", anchor, checkpoint)
    checked = installation(audit, name, current, target, checkpoint, base)
    audit.close(name+":plain_realized_record", record["installed_effective"], effective(checkpoint), atol=2e-14, rtol=2e-14)
    counts["plain_update_applied"] += 1
    return checkpoint.copy(), {"status": record["status"], "installation_checks": [checked],
        "checkpoint_scope": "Plain has no separate candidate array; linear/unchanged/frozen bits and nonlinear inverse encoding are independently checked"}


def arm_rounds(audit, directory, arm, anchor, fit_labels):
    current = audit.parameters(directory / "INITIAL.f64le")
    audit.check(arm+":independent_initializer_bits", np.array_equal(bits(current), bits(anchor)))
    audit.close(arm+":initial_effective", audit.json(directory / "INITIAL_EFFECTIVE.json"), effective(current), atol=2e-14, rtol=2e-14)
    audit.check(arm+":24_round_directories", sorted(x.name for x in directory.glob("round_*")) == [f"round_{i:02}" for i in range(24)])
    counts = counter_template(retained=768, vjp=0 if arm == "direct_search" else 768)
    rounds = []
    for index in range(24):
        child = directory / f"round_{index:02}"
        prefix = arm+f":round_{index:02}"
        indices = [(37*(32*index+j)+17) % 1000 for j in range(32)]
        expected_samples = [{"sample": sample, "label": int(fit_labels[sample])} for sample in indices]
        audit.check(prefix+":batch_schedule", audit.json(child / "SAMPLES.json") == expected_samples)
        baseline = predictions(audit, child / "BASELINE.csv", current, indices, fit_labels)["metric"]
        record = audit.json(child / "ROUND.json")
        audit.check(prefix+":round_index", record["round"] == index)
        check_metric(audit, prefix+":baseline_metric", record["baseline"], baseline)
        audit.close(prefix+":before_effective", record["before_effective"], effective(current), atol=2e-14, rtol=2e-14)
        proposal, base, capped = direction(audit, child, arm, current)
        checkpoint = audit.parameters(directory / f"UPDATE_{index:02}.f64le")
        if arm == "plain_bp":
            selected, details = plain(audit, child, current, anchor, base, capped, checkpoint, counts)
        else:
            selected, details = search(audit, child, current, anchor, base, capped, baseline, indices, fit_labels, counts)
        if arm != "plain_bp" or details["status"] == "illegal_installation":
            audit.check(prefix+":selected_checkpoint_full166_bits", np.array_equal(bits(selected), bits(checkpoint)))
        frozen(audit, prefix, anchor, checkpoint)
        audit.close(prefix+":after_effective", record["after_effective"], effective(checkpoint), atol=2e-14, rtol=2e-14)
        changed = not np.array_equal(bits(current), bits(checkpoint))
        audit.check(prefix+":changed_record", record["raw_parameters_changed"] == changed and record["frozen134"] is True)
        counts["selected_updates"] += int(changed)
        counts["completed_rounds"] += 1
        if arm == "direct_search":
            counts["direct_attempts"] += 1
            counts["direct_returns"] += 1
            counts["direct_unusable"] += int(not proposal["usable"])
        clocks = {key: float(record[key]) for key in ("baseline_with_optional_vjp_seconds",
            "proposal_excluding_base_primals_seconds", "selection_and_direction_record_seconds", "round_seconds_before_record_write")}
        audit.check(prefix+":finite_nonnegative_clocks", all(math.isfinite(x) and x >= 0 for x in clocks.values()))
        audit.check(prefix+":nested_round_clocks", sum(list(clocks.values())[:3]) <= clocks["round_seconds_before_record_write"]+1e-8)
        rounds.append({"round": index, "baseline": baseline, "changed": changed, "selection": details, "timing": clocks})
        current = checkpoint
    final = audit.parameters(directory / "FINAL.f64le")
    audit.check(arm+":final_equals_last_checkpoint_bits", np.array_equal(bits(final), bits(current)))
    audit.close(arm+":final_effective", audit.json(directory / "FINAL_EFFECTIVE.json"), effective(final), atol=2e-14, rtol=2e-14)
    counts["omitted_forward_attempts"] += 1751
    counts["omitted_forward_successes"] = counts["omitted_forward_attempts"]
    counts["omitted_forward_steps"] = 80*counts["omitted_forward_attempts"]
    return final, counts, rounds
