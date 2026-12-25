"""Verify a complete caller-recorded path against existing execution types."""
from policy_column_math import digest, fields, integer, need

SNAP = "session_id version state remaining_refinements remaining_units observation_digest"

def snapshot(value):
    fields(value, SNAP, "trace_snapshot_fields")
    integer(value["session_id"], 1)
    integer(value["version"], 0, 33)
    integer(value["state"], 0, 255)
    integer(value["remaining_refinements"], 0, 32)
    integer(value["remaining_units"], 0, 4096)
    digest(value["observation_digest"])
    return value

def verify_path(records, path, nodes, owner, common):
    need(type(records) is list and len(records) == len(path), "complete_owner_trace_required")
    config = owner["config"]
    expected = {
        "session_id": config["session_id"], "version": 0,
        "state": config["initial_state"],
        "remaining_refinements": common["horizon"],
        "remaining_units": common["model_budget_units"],
        "observation_digest": config["initial_observation_digest"],
    }
    for index, (nid, record) in enumerate(zip(path, records)):
        fields(record, "node_id decision observation after physical_cost", "trace_fields")
        need(record["node_id"] == nid, "trace_node_binding")
        node = nodes[nid]
        decision = fields(record["decision"],
            "before version action value_bits cost_units", "decision_fields")
        need(snapshot(decision["before"]) == expected, "trace_before_binding")
        integer(decision["version"], 1, 33)
        integer(decision["cost_units"], 1, 4096)
        need(decision["version"] == expected["version"] + 1
             and decision["cost_units"] == node["cost"]["modeled_units"],
             "decision_version_cost")
        word = decision["value_bits"]
        need(type(word) is str and len(word) == 16
             and all(c in "0123456789abcdef" for c in word)
             and ((int(word, 16) >> 52) & 2047) != 2047, "decision_value_bits")
        physical = fields(record["physical_cost"], "kind mac receipt_sha", "physical_cost_fields")
        need(physical["kind"] == "physical_forward_mac", "tilted_cost_trace")
        integer(physical["mac"])
        digest(physical["receipt_sha"])
        need(physical["mac"] == node["cost"]["physical_mac"]
             and physical["receipt_sha"] == node["cost"]["receipt_sha"], "physical_cost_binding")
        after = dict(expected)
        after["version"] = decision["version"]
        after["remaining_units"] -= decision["cost_units"]
        if node["kind"] == "refine":
            action = fields(decision["action"], "kind index", "refine_action_fields")
            integer(action["index"], 0, 7)
            need(action["kind"] == "Refine" and action["index"] == node["action_index"],
                 "refine_action_binding")
            observation = fields(record["observation"],
                "kind version next_state observation_digest", "refinement_observation_fields")
            integer(observation["version"], 1, 33)
            integer(observation["next_state"], 0, 255)
            digest(observation["observation_digest"])
            need(index + 1 < len(path) and observation["kind"] == "Refinement"
                 and observation["version"] == decision["version"]
                 and observation["next_state"] == nodes[path[index + 1]]["state_index"],
                 "refinement_observation_binding")
            after["state"] = observation["next_state"]
            after["remaining_refinements"] -= 1
            after["observation_digest"] = observation["observation_digest"]
        else:
            action = fields(decision["action"], "kind", "emit_action_fields")
            observation = fields(record["observation"], "kind evidence", "emission_observation_fields")
            emission = fields(observation["evidence"],
                "session_id version task_digest validator_digest output_digest", "trace_emission_evidence")
            integer(emission["session_id"], 1)
            integer(emission["version"], 1, 33)
            for key in ("task_digest", "validator_digest", "output_digest"):
                digest(emission[key])
            need(index + 1 == len(path) and action["kind"] == "Emit"
                 and observation["kind"] == "Emission"
                 and observation["evidence"] == owner["evidence"], "emission_observation_binding")
        need(snapshot(record["after"]) == after, "trace_after_binding")
        expected = after
    need(expected == owner["snapshot"], "trace_final_owner_binding")
