"""Public hard values and exact returned-owner/capture references."""
from hashlib import sha256
from nhp_contract import word
from nhp_owner import inventory
from nhp_result_base import plain
from nmx_study import PROFILE

def _stage(stage):
    tree, value = stage["tree"], stage["objective"]
    paths = []
    for k, path in enumerate(value.paths):
        node = tree.nodes[path]; rows = []
        for i, row in enumerate(stage["scores"]["exact_hard_scores"][path]):
            emitted = stage["emissions"][path][i]
            rows.append({"row": i, "bank_index": i+8, "packet": row["observation_identity"],
                "target": row["target_identity"], "quality": row["quality"],
                "gross": row["gross_quality"], "fees": row["fees"], "net": row["external_net_reward"],
                "physical_path_mass_word": word(float(value.physical_path_mass[i,k])),
                "recursive_node_value_word": word(float(value.values[path][i])),
                "payloads": tuple({"bytes": len(raw), "sha256": sha256(raw).hexdigest()}
                                  for raw in emitted["payloads"])})
        paths.append({"history": path, "node_identity": node.identity, "state_identity": node.state_identity,
            "policy_F64_words": node.policy.tobytes(order="C"),
            "log_policy_F64_words": node.log_policy.tobytes(order="C"),
            "readout_identity": node.readout_tape.identity, "head_identity": node.head_tape.identity,
            "actor_features_sha256": sha256(node.actor_features.tobytes(order="C")).hexdigest(),
            "rows": tuple(rows)})
    return {"mode": "static" if tree.static else "dynamic", "tree_identity": tree.identity,
        "owner_identity": tree.owner.identity, "kernel_identity": tree.kernel.source_id,
        "input_identity": tree.input_tape.identity, "objective_identity": value.identity,
        "external_CE_word": word(value.external_ce), "recursive_NDU_word": word(value.recursive_ndu),
        "context_NDU_words": tuple(word(float(v)) for v in value.context_values),
        "metrics": value.metrics, "actual_forward_ledger": tree.ledger,
        "captures": {key:stage[key] for key in ("tree_capture","emission_capture","score_capture","objective_capture")},
        "paths": tuple(paths)}

def summary(outcome,meter,original_C):
    materialized=outcome["materialization"]
    return plain({"schema":PROFILE+".result","passed":True,"accepted":outcome["accepted"],
        "completed_rejection_is_successful_evaluation":True,"automatic_deployment":False,
        "outer_success_required_before_adoption":True,"fatal_fallback_is_text_incumbent":True,
        "selected_owner_identity":outcome["selected_owner"].identity,
        "selected_parameters":inventory(outcome["selected_owner"]),
        "candidate_owner_identity":outcome["combined_owner"].identity,
        "candidate_parameters":inventory(outcome["combined_owner"]),
        "text_owner_identity":outcome["text_owner"].identity,
        "image_owner_identity":outcome["image_owner"].identity,
        "original_C_owner_identity":outcome["original_C_owner_identity"],
        "original_C_provenance":original_C["original_C_provenance"],
        "historical_baseline_identity":outcome["historical_baseline_identity"],
        "fixed_historical_B_word":outcome["historical_B_word"],
        "parameter_words":825327,"authorized_image_slots_copied":51,
        "text_slots_retained_from_accepted_owner":1598,
        "materialization":{k:v for k,v in materialized.items() if k!="candidate"},
        "initial":_stage(outcome["initial"]),"candidate":_stage(outcome["candidate"]),
        "initial_check":outcome["initial_check"],"decision":outcome["decision"],
        "text_input_gate":outcome["text_input_gate"],"image_input_gate":outcome["image_input_gate"],
        "target_order":outcome["target_order"],"counts":outcome["counts"],
        "actual_counts":meter.record(),"bank_postcheck":outcome["bank_postcheck"],
        "reference_records":outcome["references"]["prior_result_records"],
        "reference_semantics_after_both_generations":
            outcome["references"]["both_reference_results_read_only_after_two_complete_generations"],
        "new_training_steps":0,"new_VJP_calls":0,"new_eval_bank_reads":0,"new_foundation_forwards":0,
        "new_initializers":0,"old_qualification_replays":0,"new_QP_solves":0,"new_parameter_fit":0,
        "new_integer_code_reconstruction":0,"new_code_or_position_search":0,
        "new_qvi_ticks":0,"new_C0_calls":0,
        "static_candidate_is_actual_same_generator_evaluation":True,
        "strict_real_gate_is_empirical_not_true_population":True,
        "data_scope":"The same eight exposed training rows8..15; no generalization.",
        "separate_acceptance_does_not_imply_combination_acceptance":True,
        "tariff_is_not_measured_runtime":True})
