"""Conditional actual counts: two fixed tables, one initial cohort, at most two trials."""
from nci_contract import PHASE

def roles(trials):
    if type(trials) is not int or not 0 <= trials <= 2:
        raise ValueError("At most two materialized coordinate proposals")
    batches = 1 + trials
    out = {"coordinate_preflight": 1, "bank_construct": 1, "bank_observations": 1,
        "coordinate_observations_check": 1, "coordinate_selected_reference": 1,
        "bank_targets": 1, "coordinate_initial_check": 1, "bank_postcheck": 1,
        "coordinate_input_binding": 2, "coordinate_score": 2050, "coordinate_select": 2,
        "coordinate_interval_gate": batches}
    for name in ("tree_forward", "input_forward", "q_initial", "composed_forward",
                 "readout_forward", "actor", "emit_all", "score_tree", "objective_actual"):
        out[name] = batches
    for name in ("compose", "score_leaf", "conditional_actual"):
        out[name] = 8 * batches
    out["serialize"] = 32 * batches
    out["decode"] = 64 + 64 * batches
    out["memory_admit"] = 32
    if trials:
        for name in ("coordinate_bias", "coordinate_materialize", "head_owner", "core_owner",
                     "coordinate_owner_change", "coordinate_hard_check"):
            out[name] = trials
    return out

def report(meter, before, postcheck, steps, work, intervals):
    if len(steps) != 2:
        raise ValueError("Exactly two completed fixed coordinate tables")
    trials = sum(x["candidate_evaluated"] for x in steps)
    batches = 1 + trials
    wanted_roles = roles(trials)
    wanted = {name: {"requested": count, "attempted": count, "returned": count,
                    "failed": 0, "refused_before_call": 0} for name, count in wanted_roles.items()}
    actual = {key.split(":", 1)[1]: value for key, value in meter.calls.items()
              if key.startswith(PHASE + ":")}
    retained = {key.split(":", 1)[1]: value for key, value in meter.retained_by_role.items()
                if key.startswith(PHASE + ":")}
    measured = {name: value - before.get(name, 0) for name, value in meter.measured.items()}
    expected_measured = {"c0_scalar_forwards_returned": 0, "c0_scalar_reverses_returned": 0,
        "qvi_step_examples_returned": 0, "complete_head_examples_returned": 8 * batches,
        "complete_tree_examples_returned": 8 * batches,
        "conditional_exp_terms_returned": 8 * batches,
        "actual_objective_exp_terms_returned": 8 * batches}
    prefix = work.record()
    interior = sum(x["candidate_evaluated"] and x["code"] not in (0, 255) for x in steps)
    arithmetic = {"constant_exp_attempted": 16400, "constant_exp_returned": 16400,
                  "constant_fsum_attempted": 2050, "constant_fsum_returned": 2050}
    if interior:
        arithmetic.update(constant_atanh_attempted=interior, constant_atanh_returned=interior)
    integer = intervals.record()
    enclosed = [x for x in integer["callback_prefix"] if x.get("kind") == "enclosure"]
    aggregates = [x for x in integer["callback_prefix"] if x.get("kind") == "aggregate"]
    checks = {"exact_actual_role_membership": actual == wanted,
        "all_completed_calls_retained": retained == wanted_roles,
        "physical_and_original_exponential_counts": measured == expected_measured,
        "all2050_actual_scores": sum(x["score_returns"] for x in steps) == 2050,
        "actual_floating_primitive_counts": prefix["arithmetic"] == arithmetic,
        "all_floating_return_prefixes": len(prefix["exp_return_prefix"]) == 16400
            and len(prefix["fsum_return_prefix"]) == 2050
            and len(prefix["atanh_return_prefix"]) == interior
            and prefix["all_primitive_return_captures_acknowledged"],
        "complete_integer_gate_count": integer["gates_attempted"] == integer["gates_returned"] == batches,
        "all_integer_prefixes_complete": integer["complete_actual_count_known"]
            and len(enclosed) == 26 * batches and len(aggregates) == batches
            and all(x["answer_present"] and x["primary_error"] is None and x["series_stages"] == 32
                    and x["divisions_attempted"] == x["divisions_returned"]
                    and x["divisions_returned"] in (68, 70) for x in enclosed)
            and all(x["enclosures_requested"] == x["enclosures_returned"] == 26
                    and x["result_present"] and x["primary_error"] is None
                    and x["active_request"] is None for x in aggregates),
        "all_eight_train_targets_only": postcheck is not None and postcheck["target_reads"] == 32
            and postcheck["new_foundation_forwards"] == 0
            and all(row["index"] in range(8, 16) for row in postcheck["reads"]),
        "no_logging_errors": not meter.logging_errors, "no_open_calls": not meter.stack}
    return {"passed": all(checks.values()), "checks": checks,
        "actual_roles": actual, "expected_roles": wanted,
        "measured": measured, "floating_primitives": prefix["arithmetic"],
        "integer_work": integer, "fixed_rounds": 2, "score_returns": 2050,
        "materialized_trials": trials, "static_batches": batches,
        "generated_examples": 8 * batches, "payloads_generated": 32 * batches,
        "actual_static_path_units": 120 * batches,
        "integer_enclosures": len(enclosed), "integer_series_stages": sum(x["series_stages"] for x in enclosed),
        "integer_divisions": sum(x["divisions_returned"] for x in enclosed),
        "conditional_score_exp_terms": 8 * batches, "objective_additional_exp_terms": 8 * batches,
        "new_qvi_ticks": 0, "new_reverse_calls": 0, "new_c0_calls": 0,
        "new_eval_reads": 0, "old_qualification_replays": 0,
        "primitive_counters_are_not_all_flops_or_libm_calls": True}
