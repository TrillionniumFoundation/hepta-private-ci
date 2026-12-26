"""Fixed actual-call accounting for two static8 cohorts and all257 scores."""
PHASE = "natural_constant_code_pilot"

def expected_arithmetic(code):
    result = {"constant_exp_attempted": 2056, "constant_exp_returned": 2056,
              "constant_fsum_attempted": 257, "constant_fsum_returned": 257}
    if code not in (0, 255):
        result.update(constant_atanh_attempted=1, constant_atanh_returned=1)
    return result

def expected_roles():
    return {"direct_preflight": 1, "bank_construct": 1, "bank_observations": 1,
        "direct_observations_check": 1, "tree_forward": 2, "input_forward": 2,
        "q_initial": 2, "composed_forward": 2, "readout_forward": 2, "actor": 2,
        "emit_all": 2, "compose": 16, "serialize": 64, "decode": 192,
        "memory_admit": 32, "bank_targets": 1, "score_tree": 2, "score_leaf": 16,
        "conditional_actual": 16, "objective_actual": 2, "direct_baseline_check": 1,
        "constant_input_binding": 1, "constant_enumeration_score": 257,
        "constant_enumeration_select": 1, "constant_bias": 1,
        "constant_materialize": 1, "head_owner": 1, "core_owner": 1,
        "constant_owner_change": 1, "constant_candidate_checks": 1, "bank_postcheck": 1}

def report(meter, before_measured, bank_postcheck, proposal, work):
    roles = expected_roles()
    actual = {key.split(":", 1)[1]: value for key, value in meter.calls.items()
              if key.startswith(PHASE + ":")}
    wanted = {role: {"requested": count, "attempted": count, "returned": count,
                    "failed": 0, "refused_before_call": 0} for role, count in roles.items()}
    after = meter.measured
    measured = {name: after[name] - before_measured.get(name, 0) for name in after}
    expected_measured = {"c0_scalar_forwards_returned": 0, "c0_scalar_reverses_returned": 0,
        "qvi_step_examples_returned": 0, "complete_head_examples_returned": 16,
        "complete_tree_examples_returned": 16, "conditional_exp_terms_returned": 16,
        "actual_objective_exp_terms_returned": 16}
    retained = {key.split(":", 1)[1]: value for key, value in meter.retained_by_role.items()
                if key.startswith(PHASE + ":")}
    code = proposal["selected_code"]
    prefix = work.record()
    exp_rows, sums, inverse = (prefix["exp_return_prefix"], prefix["fsum_return_prefix"],
                              prefix["atanh_return_prefix"])
    checks = {"exact_role_membership_and_calls": actual == wanted,
        "every_completed_return_retained": retained == roles,
        "measured_physical_and_original_exp_counts": measured == expected_measured,
        "enumeration_arithmetic_attempted_and_returned": prefix["arithmetic"] == expected_arithmetic(code),
        "actual_exp_prefix_2056": len(exp_rows) == 2056,
        "actual_fsum_prefix_257": len(sums) == 257,
        "actual_atanh_prefix": len(inverse) == (0 if code in (0, 255) else 1),
        "all257_scoring_returns": len(proposal["enumeration_scores"]) == 257,
        "complete_train_only_bank": bank_postcheck is not None
            and bank_postcheck["target_reads"] == 32
            and bank_postcheck["new_foundation_forwards"] == 0
            and all(row["index"] in range(8, 16) for row in bank_postcheck["reads"]),
        "no_logging_errors": not meter.logging_errors, "no_open_calls": not meter.stack}
    return {"passed": all(checks.values()), "checks": checks,
        "phase": PHASE, "actual_calls": actual, "expected_calls": wanted,
        "measured_delta": measured, "enumeration_primitive_counts": prefix["arithmetic"],
        "static_batches": 2, "generated_examples": 16, "modality_head_examples": 64,
        "generated_payloads": 64, "actual_complete_static_path_work": 240,
        "constant_codes_scored": 256, "incumbent_scores": 1,
        "selector_calls": 1, "new_QP_solves": 0,
        "new_qvi_ticks": 0, "new_C0_calls": 0, "new_reverse_calls": 0,
        "new_foundation_forwards": 0, "new_eval_semantic_reads": 0,
        "conditional_target_exp_terms": 16, "actual_objective_additional_exp_terms": 16,
        "proposal_exp_terms": len(exp_rows), "proposal_fsum_returns": len(sums),
        "proposal_atanh_returns": len(inverse),
        "primitive_counts_are_not_all_flops_or_system_libm_calls": True,
        "all256_codes_are_paid_even_if_the_candidate_is_rejected": True}
