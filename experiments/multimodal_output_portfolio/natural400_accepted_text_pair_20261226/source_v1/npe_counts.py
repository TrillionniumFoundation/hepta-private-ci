"""Fixed source-level successful-call matrix; never substitutes for actual prefixes."""
PHASE = "accepted_text_static_dynamic"
ROLES = {
    "tree_forward": 2,
    "input_forward": 2,
    "q_initial": 2,
    "composed_forward": 22,
    "readout_forward": 22,
    "actor": 22,
    "kernel_forward": 10,
    "q_rollout": 20,
    "q_step": 320,
    "emit_all": 2,
    "compose": 176,
    "serialize": 704,
    "decode": 1472,
    "score_tree": 2,
    "score_leaf": 176,
    "conditional_actual": 176,
    "objective_actual": 2,
    "c0_forward": 10,
    "memory_admit": 32,
    "bank_construct": 1,
    "bank_observations": 1,
    "bank_targets": 1,
    "bank_postcheck": 1,
    "pair_preflight": 1,
    "pair_observations": 1,
    "pair_comparison": 1
}
RESTORATION = {"c0_adapter_construct": 1, "input_owner": 2, "head_owner": 2, "core_owner": 2}
MEASURED = {"c0_scalar_forwards_returned": 80, "c0_scalar_reverses_returned": 0,
    "qvi_step_examples_returned": 2560, "complete_head_examples_returned": 176,
    "complete_tree_examples_returned": 16, "conditional_exp_terms_returned": 176,
    "actual_objective_exp_terms_returned": 176}

def expected_calls():
    return {phase + ":" + role: {"requested": count, "attempted": count, "returned": count,
            "failed": 0, "refused_before_call": 0}
        for phase, roles in ((PHASE, ROLES), ("restoration", RESTORATION))
        for role, count in roles.items()}

def report(meter, post, callback_start):
    actual = meter.record()
    expected = expected_calls()
    callbacks = meter.c0_records[callback_start:]
    checks = {"all_actual_calls": actual["calls"] == expected,
        "all_returns_acknowledged": actual["retained_by_role"] == {k:v["returned"] for k,v in expected.items()},
        "all_measured_returns": actual["measured_after_complete_retention"] == MEASURED,
        "no_arithmetic_or_VJP_program": actual["arithmetic"] == {},
        "no_logging_errors": actual["logging_errors"] == [],
        "no_open_calls": actual["open_call_ids"] == [],
        "actual10_C0_request_return_pairs": len(callbacks) == 20
            and all(callbacks[i]["phase"] == ("request" if i % 2 == 0 else "returned")
                and callbacks[i]["operation"] == "c0_forward" for i in range(len(callbacks)))
            and all(callbacks[i]["path"] == callbacks[i+1]["path"]
                and callbacks[i]["action"] == callbacks[i+1]["action"] for i in range(0,len(callbacks),2)),
        "train_only": post is not None and post["target_reads"] == 32 and post["new_foundation_forwards"] == 0
            and all(r["index"] in range(8,16) for r in post["reads"])}
    return {"passed": all(checks.values()), "checks": checks, "actual": actual,
        "expected_calls": expected, "actual_C0_callbacks": tuple(callbacks),
        "static_batches": 1, "dynamic_batches": 1, "batch_size": 8,
        "terminal_rows": 176, "hard_payloads": 704, "modality_head_examples": 704,
        "actual_q_step_batches": 320, "actual_q_step_examples": 2560,
        "actual_C0_batches": 10, "actual_C0_scalar_forwards": 80,
        "actual_actor_batches": 22, "actual_actor_examples": 176,
        "static_actor_batches_including_forced_emit": 1,
        "dynamic_actor_batches_including16_depth2_forced_emit": 21,
        "actual_decode_returns": 1472, "bank_target_payload_reads": 32,
        "tariffs": {"static_path": 15, "dynamic_paths_by_depth": (16,34,52), "dynamic_cap": 52},
        "enumeration_is_not_single_deployment_work": True,
        "counters_are_not_all_flops_or_elapsed_cost": True}
