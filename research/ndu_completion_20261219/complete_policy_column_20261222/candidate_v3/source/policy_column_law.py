"""Typed source admission; detached records do not confer execution authority."""
from policy_column_math import (ColumnError, digest, eta_bits, fields, ident,
                                integer, need)

SCOPE = ("source_sha model_id model_sha target_id target_sha objective_sha "
         "task_sha validator_sha eta_bits cost_registry_sha required_mask "
         "model_budget_units horizon evidence_scope")

def scope(value):
    fields(value, SCOPE, "scope_fields")
    for key in ("source_sha", "model_sha", "target_sha", "objective_sha",
                "task_sha", "validator_sha", "cost_registry_sha"):
        digest(value[key])
    ident(value["model_id"])
    ident(value["target_id"])
    eta_bits(value["eta_bits"])
    integer(value["required_mask"], 1, 15)
    integer(value["model_budget_units"], 1, 4096)
    integer(value["horizon"], 0, 32)
    need(value["evidence_scope"] in ("synthetic_fixture", "caller_frozen_saved_evidence"),
         "unsupported_evidence_scope")
    return value

def laws(document, expected_scope):
    fields(document, "schema scope entries", "law_document_fields")
    need(document["schema"] == "hepta.policy-column.joint-counts.v1", "law_schema")
    need(scope(document["scope"]) == expected_scope, "law_scope_mismatch")
    entries = document["entries"]
    need(type(entries) is list and len(entries) <= 8192, "law_entry_cap")
    result, samples, evidences = {}, set(), set()
    for entry in entries:
        fields(entry, "state_id action_id estimate_digest sample_count atoms", "law_fields")
        key = (ident(entry["state_id"]), ident(entry["action_id"]))
        need(key not in result, "duplicate_state_action_law")
        digest(entry["estimate_digest"])
        total = integer(entry["sample_count"], 1, 16384)
        atoms = entry["atoms"]
        need(type(atoms) is list and 1 <= len(atoms) <= 1024, "joint_atom_cap")
        mapped, count = {}, 0
        for atom in atoms:
            fields(atom, "id next_state_id net_reward_q32 count sources", "atom_fields")
            atom_id = ident(atom["id"])
            need(atom_id not in mapped, "duplicate_atom")
            ident(atom["next_state_id"])
            integer(atom["net_reward_q32"], -(1 << 32), 1 << 32)
            n = integer(atom["count"], 1, 16384)
            sources = atom["sources"]
            need(type(sources) is list and len(sources) == n, "atom_source_count")
            for source in sources:
                fields(source, "sample_id evidence_digest", "sample_fields")
                sid, ev = ident(source["sample_id"]), digest(source["evidence_digest"])
                need(sid not in samples and ev not in evidences, "duplicate_sample_evidence")
                samples.add(sid)
                evidences.add(ev)
                need(len(samples) <= 16384, "whole_law_sample_cap")
            count += n
            mapped[atom_id] = atom
        need(count == total, "joint_count_mass")
        result[key] = (entry, mapped)
    return result

def cost(value):
    fields(value, "kind physical_mac modeled_units receipt_sha", "cost_fields")
    need(value["kind"] == "physical_forward_mac", "tilted_or_modeled_cost_not_physical")
    integer(value["physical_mac"])
    integer(value["modeled_units"], 1, 4096)
    digest(value["receipt_sha"])
    return value

def completion(value, common, root_index, leaf_index, path_length, modeled_cost):
    fields(value, "phase config snapshot evidence decoder", "completion_fields")
    need(value["phase"] == "Sealed", "decoder_not_completed")
    config = fields(value["config"],
        "session_id task_digest validator_digest initial_state initial_observation_digest",
        "owner_config_fields")
    snapshot = fields(value["snapshot"],
        "session_id version state remaining_refinements remaining_units observation_digest",
        "owner_snapshot_fields")
    evidence = fields(value["evidence"],
        "session_id version task_digest validator_digest output_digest",
        "owner_completion_evidence_fields")
    decoder = fields(value["decoder"],
        "completed required_mask completed_mask output_digest validator_digest receipt_sha",
        "decoder_fields")
    for field in ("task_digest", "validator_digest", "initial_observation_digest"):
        digest(config[field])
    for field in ("task_digest", "validator_digest", "output_digest"):
        digest(evidence[field])
    digest(snapshot["observation_digest"])
    for field in ("output_digest", "validator_digest", "receipt_sha"):
        digest(decoder[field])
    for item in (config, snapshot, evidence):
        integer(item["session_id"], 1)
    for item in (snapshot, evidence):
        integer(item["version"], 1, 33)
    integer(config["initial_state"], 0, 255)
    integer(snapshot["state"], 0, 255)
    integer(snapshot["remaining_refinements"], 0, 32)
    integer(snapshot["remaining_units"], 0, 4096)
    integer(decoder["required_mask"], 1, 15)
    integer(decoder["completed_mask"], 1, 15)
    need(config["session_id"] == snapshot["session_id"] == evidence["session_id"],
         "owner_session_binding")
    need(snapshot["version"] == evidence["version"] == path_length, "owner_version_binding")
    need(config["initial_state"] == root_index and snapshot["state"] == leaf_index,
         "owner_state_binding")
    need(config["task_digest"] == evidence["task_digest"] == common["task_sha"]
         and config["validator_digest"] == evidence["validator_digest"]
         == decoder["validator_digest"] == common["validator_sha"], "owner_task_validator_binding")
    need(snapshot["remaining_units"] == common["model_budget_units"] - modeled_cost
         and snapshot["remaining_refinements"] == common["horizon"] - (path_length - 1),
         "owner_modeled_budget_binding")
    need(decoder["completed"] is True
         and decoder["required_mask"] == decoder["completed_mask"] == common["required_mask"],
         "incomplete_decoder_bundle")
    need(decoder["output_digest"] == evidence["output_digest"], "decoder_output_binding")
    return (config["session_id"], decoder["receipt_sha"])

def reject_legacy(kind):
    # These are capabilities missing from actual pinned Rust producers, not
    # permission to manufacture a successful expanded record.
    if kind == "GenerationExecutionSessionV1":
        raise ColumnError("unsupported_owner_missing_complete_policy_law_physical_cost_root_moment")
    if kind == "JointEntropicEstimateV1":
        raise ColumnError("unsupported_action_q_not_complete_policy_moment")
    if kind == "mean_conditional_ce":
        raise ColumnError("unsupported_mean_conditional_ce")
    raise ColumnError("unsupported_legacy_source")
