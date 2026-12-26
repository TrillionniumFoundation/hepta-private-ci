"""Actual completed-call checks and training/deployment cost separation."""
PHASE = "natural_direct_head_pilot"

def report(meter, before_measured, materialized, bank_postcheck):
    batches = 2 if materialized else 1
    expected = {"direct_preflight": 1, "bank_construct": 1, "bank_observations": 1,
        "direct_observations_check": 1, "tree_forward": batches, "input_forward": batches,
        "q_initial": batches, "composed_forward": batches, "readout_forward": batches,
        "actor": batches, "emit_all": batches, "compose": 8*batches,
        "serialize": 32*batches, "decode": 64+64*batches, "memory_admit": 32,
        "bank_targets": 1, "score_tree": batches, "score_leaf": 8*batches,
        "conditional_actual": 8*batches, "objective_actual": batches,
        "direct_baseline_check": 1, "direct_feature_binding": 1,
        "direct_numeric_builder": 1, "direct_numeric_solver": 1, "bank_postcheck": 1}
    if materialized:
        expected.update({"direct_kkt_check": 1, "direct_materialize": 1,
            "head_owner": 1, "core_owner": 1, "direct_owner_change": 1,
            "direct_candidate_checks": 1})
    else:
        expected["direct_farkas_check"] = 1
    actual = {key[len(PHASE)+1:]: dict(value) for key, value in meter.calls.items()
              if key.startswith(PHASE+":")}
    checks = {"exact_operation_membership": set(actual) == set(expected)}
    for label, number in expected.items():
        checks[label] = actual.get(label) == {"requested": number, "attempted": number,
            "returned": number, "failed": 0, "refused_before_call": 0}
    measured = {name: value-before_measured[name] for name, value in meter.measured.items()}
    expected_measured = {"c0_scalar_forwards_returned": 0, "c0_scalar_reverses_returned": 0,
        "qvi_step_examples_returned": 0, "complete_head_examples_returned": 8*batches,
        "complete_tree_examples_returned": 8*batches,
        "conditional_exp_terms_returned": 8*batches,
        "actual_objective_exp_terms_returned": 8*batches}
    checks["measured_returns"] = measured == expected_measured
    checks["complete_train_only_bank"] = (bank_postcheck["target_reads"] == 32
        and bank_postcheck["new_foundation_forwards"] == 0
        and all(row["index"] in range(8, 16) for row in bank_postcheck["reads"]))
    checks["no_unretained_return_or_open_call"] = (
        not meter.logging_errors and not meter.stack
        and all(meter.retained_by_role.get(PHASE+":"+label) == number
                for label, number in expected.items()))
    return {"passed": all(checks.values()), "checks": checks, "actual": actual,
            "expected_complete_case": expected, "measured_returns": measured,
            "new_static_batches": batches, "new_generated_examples": 8*batches,
            "new_full_modality_head_examples": 32*batches,
            "new_abstract_static_path_work": 120*batches,
            "qp_attempts": 1, "new_dynamic_trees": 0, "new_qvi_ticks": 0,
            "new_reverse_calls": 0, "new_c0_calls": 0, "new_foundation_forwards": 0,
            "eval_or_confirmation_examples": 0,
            "cost_scope": "Offline paid work plus actual per-row fees; QP, restoration, hashing, codecs and storage remain in the ledger/wall/bytes. Only explicitly instrumented exponential terms are counted; this is not all exp arithmetic.",
            "deployment_rule": "A retained accepted head later costs static15 plus setup/copy per row; offline proposal/evaluation is not billed as zero."}
