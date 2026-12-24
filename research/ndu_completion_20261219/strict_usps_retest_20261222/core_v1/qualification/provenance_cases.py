"""Finite provenance mutations only; no NumPy, Torch, USPS decode, interval exp/log or LP."""
from copy import deepcopy

CASES = (
    ["wrong_schema","bindings",["schema"],"bad","fixed_strict_source_contract"],
    ["different_selected_k","bindings",["selected_k","7103"],3,"fixed_strict_source_contract"],
    ["mechanical_parent_repointed","bindings",["mechanical_source_publication"],"45194c4f7a1bbd1c0cecd34248171d1e1da75936","fixed_strict_source_contract"],
    ["strict_parent_repointed","bindings",["strict_source_publication"],"8b38f606ac57d838c4e7658a47cf0aa11fe87aab","fixed_strict_source_contract"],
    ["false_new_holdout","bindings",["scope","real_holdout_qualified"],True,"explicit_exposed_domain_scope"],
    ["external_reselection","bindings",["scope","external_candidate_reselection"],True,"explicit_exposed_domain_scope"],
    ["different_raw_archive","bindings",["raw","sha256"],"0000000000000000000000000000000000000000000000000000000000000000","same_original_usps_archive"],
    ["missing_model_role","delete_bindings",["models","7103","actor"],None,"all_three_weight_roles"],
    ["missing_H_evidence","delete_bindings",["retained","H_PUBLIC.json"],None,"all_fixed_input_roles"],
    ["input_path_alias","bindings",["candidates","7103","bias","path"],"/home/qian-qi/.cache/hepta-ndu-state-flag-edit-282018167c22-v1/frozen_v2/inputs/7103/actor.npz","thirty_three_distinct_fixed_input_roles"],
    ["original_H_rewritten_zero","reports",["evidence","ORIGINAL_H_PUBLIC.json","exit_code"],0,"original_failed_H_preserved"],
    ["original_H_bool_exit","reports",["evidence","ORIGINAL_H_PUBLIC.json","exit_code"],True,"original_failed_H_preserved"],
    ["original_H_no_stdout_EOF","reports",["evidence","ORIGINAL_H_PUBLIC.json","stdout","eof"],False,"original_failed_H_preserved"],
    ["original_H_false_cwd","reports",["evidence","ORIGINAL_H_PUBLIC.json","request","cwd"],"/tmp","original_H_budget_not_rewritten"],
    ["retained_H_failed","reports",["evidence","H_PUBLIC.json","exit_code"],1,"retained_actual_H_zero_complete"],
    ["retained_H_no_stderr_EOF","reports",["evidence","H_PUBLIC.json","stderr_eof"],False,"retained_actual_H_zero_complete"],
    ["retained_H_not_durable","reports",["evidence","H_PUBLIC.json","output_durable"],False,"retained_actual_H_zero_complete"],
    ["retained_H_cancelled","reports",["evidence","H_PUBLIC.json","cancelled"],True,"retained_actual_H_zero_complete"],
    ["fabricated_original_final_time","reports",["evidence","RESULT.json","original_final_return_time_proved"],True,"unexecuted_original_final_gates_not_fabricated"],
    ["fabricated_original_final_size_gate","reports",["evidence","RESULT.json","original_final_size_and_deadline_gate_executed"],True,"unexecuted_original_final_gates_not_fabricated"],
    ["retained_reexecuted_model","reports",["evidence","RESULT.json","new_model_calls"],1,"retained_byte_check_scope"],
    ["hidden_upstream_reverse_work","reports",["evidence","RESULT.json","upstream_reverse_API_calls"],0,"retained_byte_check_scope"],
    ["original_owner_not_ECHILD","reports",["evidence","OWNER_EVIDENCE.json","original_owner_cleanup","final_waitid"],"unknown","original_owner_closed"],
    ["source_after_inventory_differs","reports",["evidence","SOURCE_INPUT_RUNTIME_AFTER.json","source_files"],119,"original_source_runtime_inputs_verified_unchanged"],
    ["saved_work_count_differs","reports",["evidence","ORIGINAL_CHECKS.json","total_reward_keys"],0,"saved_checks_scope"],
    ["negative_rows_not_retained","reports",["evidence","TRIALS_RETAINED.json","all_original_negative_rows_retained"],False,"all_original_trials_retained"],
    ["different_checkpoint_pin","bindings",["models","7103","checkpoint","sha256"],"0000000000000000000000000000000000000000000000000000000000000000","strict_original_source_inputs"],
    ["different_selected_bias_pin","bindings",["candidates","7103","bias","sha256"],"0000000000000000000000000000000000000000000000000000000000000000","original_selected_member:7103/bias"],
    ["proposal_history_flipped","reports",["proposals","7103","endpoint_evaluated"],True,"frozen_strict_wrapper_history"],
    ["extra_original_manifest_member","reports",["manifest","not_original.json"],{"bytes":1,"sha256":"0000000000000000000000000000000000000000000000000000000000000000"},"original_complete_retained_output"],
    ["slot_wrong_k","slot",["k"],3,"frozen_strict_wrapper_history"],
    ["slot_wrong_scale","slot",["slot","scale","denominator_hex"],"0x20","frozen_slot_semantics"],
    ["slot_guard_false","slot",["slot","algebraic_gates","negative_MAC_half_margin"],False,"stored_four_reference_guards"],
    ["slot_nonfinite_word","slot",["slot","proposed_bias_hex",0],"nan","finite_canonical_bias_words"],
    ["slot_noncanonical_word","slot",["slot","original_bias_hex",0],"0x1p+0","finite_canonical_bias_words"],
    ["slot_word_digest_mismatch","slot",["slot","candidate_bias_sha256"],"0000000000000000000000000000000000000000000000000000000000000000","stored_candidate_word_digest"],
    ["selected_gate_false","search",["seeds","7103","slots",4,"decision","checks","root_net_CE_strict_increase"],False,"all_original_five_gates"],
    ["later_slot_was_run","search",["seeds","7103","slots",5,"physical_attempted"],True,"unrun_later_slots_preserved"],
    ["gate_integer_not_bool","search",["seeds","7103","slots",4,"decision","checks","mean_quality_nondecrease"],1,"all_original_five_gates"],
)
EXPECTED_NAMES = ("retained_source_positive", "slot_7103_positive", "slot_8207_positive",
                  "slot_9301_positive") + tuple(row[0] for row in CASES)


def change(obj, path, value, delete=False):
    for key in path[:-1]:
        obj = obj[key]
    if delete:
        del obj[path[-1]]
    else:
        obj[path[-1]] = value


def run(api, bindings, reports, checkpoint):
    if not __debug__:
        raise ValueError("qualification_requires_debug_mode")
    results = []

    def observe(name, action, expected=None):
        checkpoint()
        error = None
        try:
            action()
        except Exception as exc:
            error = dict(type=type(exc).__name__, message=str(exc))
        passed = (error is None) if expected is None else (
            error is not None and error["type"] == "ValueError" and error["message"] == expected)
        results.append(dict(name=name, passed=passed, expected_error=expected, actual_error=error))
        checkpoint()

    observe(EXPECTED_NAMES[0], lambda: api.validate_reports(bindings, reports))
    for seed in (7103, 8207, 9301):
        observe("slot_" + str(seed) + "_positive", lambda seed=seed: api.strict_slot(reports["proposals"][str(seed)]))
    for name, kind, path, value, expected in CASES:
        b, r = deepcopy(bindings), deepcopy(reports)
        if kind == "slot":
            proposal = r["proposals"]["7103"]
            change(proposal, path, value)
            action = lambda proposal=proposal: api.strict_slot(proposal)
        else:
            target = b if kind.endswith("bindings") else (r["search"] if kind == "search" else r)
            change(target, path, value, kind.startswith("delete_"))
            if kind == "search":
                r["evidence"]["TRIALS_RETAINED.json"]["all_slots"] = deepcopy(r["search"])
            action = lambda b=b, r=r: api.validate_reports(b, r)
        observe(name, action, expected)
    if tuple(row["name"] for row in results) != EXPECTED_NAMES or len(set(EXPECTED_NAMES)) != len(EXPECTED_NAMES):
        raise ValueError("exact_qualification_case_inventory")
    return dict(schema="hepta.usps.strict-provenance.qualification.v1",
                passed=all(row["passed"] for row in results), cases=results,
                expected_case_count=len(EXPECTED_NAMES), actual_case_count=len(results),
                source_only_boundary_scope=True, raw_USPS_bytes_read=0, NPZ_decodes=0,
                model_calls=0, gradient_calls=0, LP_solves=0, exp_log_calls=0,
                candidate_selection_on_USPS=False)
