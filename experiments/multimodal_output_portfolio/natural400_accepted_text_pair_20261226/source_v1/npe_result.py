"""Compact public values plus exact original return references; no selection."""
from hashlib import sha256
from nhp_contract import word
from nhp_owner import inventory
from nhp_result_base import plain
from npe_study import PROFILE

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

def summary(outcome, meter, original_C):
    return plain({"schema": PROFILE + ".result", "passed": True,
        "evaluation_complete_is_not_positive_gain": True, "automatic_deployment": False,
        "evaluated_owner_identity": outcome["owner"].identity,
        "evaluated_parameters": inventory(outcome["owner"]), "parameter_words": 825327,
        "original_C_owner_identity": outcome["original_C_owner_identity"],
        "original_C_provenance": original_C["original_C_provenance"],
        "historical_baseline_identity": outcome["historical_baseline_identity"],
        "fixed_historical_B_word": outcome["historical_B_word"],
        "selected_input_gate": outcome["selected_input_gate"],
        "static": _stage(outcome["static"]), "dynamic": _stage(outcome["dynamic"]),
        "comparison": outcome["comparison"], "counts": outcome["counts"],
        "actual_counts": meter.record(), "target_order": outcome["target_order"],
        "new_parameter_updates": 0, "new_VJP_calls": 0, "new_training_steps": 0,
        "new_eval_bank_reads": 0, "new_foundation_forwards": 0, "new_initializers": 0,
        "old_qualification_replays": 0, "new_QP_solves": 0,
        "data_scope": "The same eight exposed training rows, indices8..15; no generalization.",
        "full_enumeration_not_online_prefix": True,
        "tariff_is_not_runtime_or_enumeration_work": True,
        "IEEE_words_not_ideal_real_enclosure": True})
