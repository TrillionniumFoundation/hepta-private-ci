"""Recheck the robust domain on the recovered, canonical native artifact."""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from cell_head_identity import load_identity_json, verify_cell_head_identity
import q24_policy_lp as lp
from q24_robust_policy_lp import box_check


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def indexed(rows):
    result = {row["request_id"]: row for row in rows}
    require(len(result) == len(rows), "duplicate request identity")
    return result


def match_readout(reference, actual):
    for field in ("action_logits_q24", "value_q24", "uncertainty_q24", "abstain"):
        require(reference[field] == actual[field], "actual native readout mismatch: " + field)


def main():
    parser = argparse.ArgumentParser()
    for flag in ("request", "profile", "proposal", "candidate", "native", "out"):
        parser.add_argument("--" + flag, required=True)
    args = parser.parse_args()
    paths = {name: Path(getattr(args, name)) for name in
             ("request", "profile", "proposal", "candidate", "native")}
    inputs = {name: load_identity_json(path) for name, path in paths.items()}
    request, profile, proposal = (inputs[name] for name in ("request", "profile", "proposal"))
    artifact, native = inputs["candidate"], inputs["native"]
    parent, candidate = request["parent"], artifact["head"]
    protocol_path = paths["proposal"].with_name("PROTOCOL.json")
    protocol = load_identity_json(protocol_path)
    require(sha(protocol_path) == proposal["protocol_sha256"], "proposal protocol identity")
    require(protocol["radius_feature_q24"] == 32, "unexpected declared radius")
    require(proposal["accepted_reference"] is True, "proposal was not accepted")
    for name, expected in protocol["dependencies"].items():
        require(sha(Path(__file__).with_name(name)) == expected, "dependency changed: " + name)
    require(sha(Path(__file__).with_name("q24_robust_policy_lp.py")) == protocol["source_sha256"],
            "executed robust source changed")
    require(sha(paths["request"]) == artifact["source_request_digest"] ==
            native["request_source"]["sha256"] == proposal["request_sha256"], "request identity")
    require(sha(paths["profile"]) == native["profile_source"]["sha256"] ==
            protocol["profile_sha256"], "profile identity")
    require(parent == profile["router"], "parent payload changed")
    for field in ("encoder_digest", "generation"):
        require(request[field] == profile[field] == artifact[field], "epoch mismatch: " + field)
    require(native["status"] == "completed" and native["completed_native_processes"] == 6,
            "incomplete native sequence")
    require(native["route_order"] == [branch["edge_id"] for branch in profile["branches"]],
            "route roster mismatch")
    digests = [verify_cell_head_identity(head, request["encoder_digest"], request["generation"])
               for head in [parent, candidate] + [branch["head"] for branch in profile["branches"]]]
    require(digests[0] == artifact["parent_head_digest"] == native["parent_head_digest"],
            "native parent identity")
    require(digests[1] == native["candidate_head_digest"], "native candidate identity")
    updates = [[round(Fraction(int(value["numerator"]), int(value["denominator"])) * lp.Q)
                for value in row] for row in request["plan"]["action_updates"]]
    require(updates == proposal["updates_q24"], "proposal/request update mismatch")
    planned = lp.apply_integer_updates(parent, request["plan"]["mask"], updates)
    actual_without_digest = {key: value for key, value in candidate.items()
                             if key != "expected_head_digest"}
    require(planned == actual_without_digest, "actual native parameters differ from planned increments")
    deltas = [new - old for field in ("weights_q24", "bias_q24")
              for old, new in zip(parent[field], candidate[field])]
    changed = sum(value != 0 for value in deltas)
    require(changed == artifact["changed_parameters"] == native["changed_parameters"],
            "changed-parameter count mismatch")
    rows = [(role, row) for role, key in (("guard", "guards"), ("target", "targets"))
            for row in request[key]]
    require(len(rows) == 16, "unexpected qualified roster")
    request_index = indexed([row for _, row in rows])
    circuit_index = indexed(native["comparisons"])
    head_index = indexed(artifact["guard_outputs"] + artifact["target_outputs"])
    require(request_index.keys() == circuit_index.keys() == head_index.keys(), "native case roster")
    child_targets, center_checks = [], []
    for role, row in rows:
        identity, center = row["request_id"], row["features_q24"]
        before = lp.native_integer_reference(parent, center)
        after = lp.native_integer_reference(candidate, center)
        record = circuit_index[identity]
        match_readout(before, record["parent"]["router"])
        match_readout(after, record["candidate"]["router"])
        match_readout(after, head_index[identity])
        require(head_index[identity]["head_digest"] == digests[1], "head readout identity")
        route = after["unique_action"]
        desired = before["unique_action"] if role == "guard" else row["action_index"]
        require(route is not None and route == desired == record["candidate"]["route_index"],
                "candidate route mismatch")
        require(before["unique_action"] == record["parent"]["route_index"], "parent route mismatch")
        child = profile["branches"][route]["head"]
        semantic = lp.native_integer_reference(child, center)["unique_action"]
        require(semantic is not None and native["child_action_order"][semantic] ==
                record["candidate"]["semantic_action"], "selected child semantic action")
        child_targets.append((child, {"request_id": identity, "features_q24": center,
                                     "action_index": semantic, "minimum_margin_q24": 1}))
        center_checks.append({"request_id": identity, "route_index": route,
                              "semantic_action_index": semantic, "matched_actual_native": True})
    radius = protocol["radius_feature_q24"]
    boxes = box_check(parent, candidate, rows, radius)
    child_boxes = [box_check(child, child, [("target", row)], radius)[0]
                   for child, row in child_targets]
    require(all(row["passed"] for row in boxes + child_boxes), "actual weight box failed")
    require(boxes == proposal["feature_box_checks"] and
            child_boxes == proposal["child_feature_box_checks"], "actual/proposal exact bounds differ")
    guards = [row for row in boxes if row["role"] == "guard"]
    targets = [row for row in boxes if row["role"] == "target"]
    result = {
        "schema": "hepta-q24-actual-native-robust-verification-v1", "passed": True,
        "verifier_sha256": sha(__file__), "radius_feature_q24": radius,
        "inputs": {name: {"sha256": sha(path), "bytes": path.stat().st_size}
                   for name, path in paths.items()},
        "protocol_sha256": sha(protocol_path), "canonical_head_digests": digests,
        "actual_parameters_exactly_equal_planned_integer_updates": True,
        "changed_parameters": changed, "maximum_parameter_delta_q24": max(map(abs, deltas)),
        "center_checks": center_checks, "feature_box_checks": boxes,
        "child_feature_box_checks": child_boxes,
        "maximum_guard_logit_drift_upper_q24": max(max(row["guard_logit_change_upper_bounds_q24"])
                                                     for row in guards),
        "minimum_guard_router_margin_lower_q24": min(row["margin_bounds"][0]["minimum_integer_margin_lower_bound"]
                                                      for row in guards),
        "minimum_target_router_margin_lower_q24": min(row["margin_bounds"][0]["minimum_integer_margin_lower_bound"]
                                                       for row in targets),
        "minimum_selected_child_margin_lower_q24": min(row["margin_bounds"][0]["minimum_integer_margin_lower_bound"]
                                                        for row in child_boxes),
        "reference_head_forwards": 5 * len(rows), "new_native_head_forwards": 0,
        "new_encoder_forwards": 0, "new_solver_calls": 0, "new_task_episodes": 0,
        "domain": "integer feature cube around the same 16 exposed anchors in this frozen encoder epoch",
        "new_generalization_or_prompt_robustness_claimed": False,
    }
    with Path(args.out).open("x") as stream:
        json.dump(result, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: result[key] for key in ("passed", "maximum_parameter_delta_q24",
                      "maximum_guard_logit_drift_upper_q24", "minimum_guard_router_margin_lower_q24",
                      "minimum_target_router_margin_lower_q24", "minimum_selected_child_margin_lower_q24")}))


if __name__ == "__main__":
    main()
