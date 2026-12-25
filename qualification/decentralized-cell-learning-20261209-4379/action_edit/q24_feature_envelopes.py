"""Exact sufficient hard-routing envelopes in fixed Q24 feature coordinates."""

import argparse
import hashlib
import json
from pathlib import Path
import time

from q24_policy_lp import BOUND, Q, native_integer_reference, validate_head
from cell_head_identity import load_identity_json, verify_cell_head_identity


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


def trunc(value):
    return (-1 if value < 0 else 1) * (abs(value) // Q)


def intervals(head, center, radius):
    """Extrema on an integer feature cube intersected with the native range."""
    width, actions = head["input_width"], head["action_width"]
    low = [max(-BOUND, value - radius) for value in center]
    high = [min(BOUND, value + radius) for value in center]
    scores = []
    for row in range(actions + 2):
        lower = upper = head["bias_q24"][row] * Q
        for k, weight in enumerate(head["weights_q24"][row * width:(row + 1) * width]):
            lower += weight * (low[k] if weight >= 0 else high[k])
            upper += weight * (high[k] if weight >= 0 else low[k])
        scores.append([trunc(lower), trunc(upper)])
    return scores


def predicate(heads, center, radius):
    for head, action, minimum_margin in heads:
        actions = head["action_width"]
        score = intervals(head, center, radius)
        if any(lower < -BOUND or upper > BOUND for lower, upper in score):
            return False
        if score[actions + 1][0] < 0 or score[actions + 1][1] > head["abstain_threshold_q24"]:
            return False
        if any(score[action][0] - score[other][1] < minimum_margin for other in range(actions) if other != action):
            return False
    return True


def largest_sufficient_radius(heads, center):
    if not predicate(heads, center, 0):
        raise ValueError("anchor does not satisfy its own required action")
    lower, upper = 0, 2 * BOUND
    while lower < upper:
        mid = (lower + upper + 1) // 2
        if predicate(heads, center, mid):
            lower = mid
        else:
            upper = mid - 1
    return lower


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", required=True)
    parser.add_argument("--request", required=True)
    parser.add_argument("--native-candidate", required=True)
    parser.add_argument("--native-result", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    profile = load_identity_json(args.profile)
    request = load_identity_json(args.request)
    candidate = load_identity_json(args.native_candidate)
    native = load_identity_json(args.native_result)
    parent, child = request["parent"], candidate["head"]
    if sha(args.request) != native["request_source"]["sha256"] or sha(args.profile) != native["profile_source"]["sha256"]:
        raise ValueError("native input source identity mismatch")
    if candidate["encoder_digest"] != request["encoder_digest"] or candidate["generation"] != request["generation"]:
        raise ValueError("native encoder/generation mismatch")
    if native["route_order"] != [branch["edge_id"] for branch in profile["branches"]]:
        raise ValueError("native router roster mismatch")
    if native["candidate_head_digest"] != child["expected_head_digest"] or parent != profile["router"]:
        raise ValueError("actual native artifact/parent identity mismatch")
    if candidate["parent_head_digest"] != parent["expected_head_digest"]:
        raise ValueError("candidate parent mismatch")
    for head in [parent, child] + [branch["head"] for branch in profile["branches"]]:
        verify_cell_head_identity(head, request["encoder_digest"], request["generation"])
    width, actions = validate_head(parent)
    if (width, actions) != validate_head(child) or width != 3072 or actions != 2:
        raise ValueError("unexpected qualified profile")
    if parent["weights_q24"][actions * width:] != child["weights_q24"][actions * width:] or parent["bias_q24"][actions:] != child["bias_q24"][actions:]:
        raise ValueError("value/U rows changed")
    if parent["abstain_threshold_q24"] != child["abstain_threshold_q24"]:
        raise ValueError("uncertainty threshold changed")
    for branch in profile["branches"]:
        validate_head(branch["head"])
    protocol = {"schema": "hepta-q24-fixed-feature-routing-envelopes-v2", "source_sha256": sha(__file__),
                "identity_adapter_sha256": sha(Path(__file__).with_name("cell_head_identity.py")),
                "inputs": {key: {"path": str(path), "sha256": sha(path)} for key, path in
                           [("profile", args.profile), ("request", args.request),
                            ("candidate", args.native_candidate), ("native_result", args.native_result)]},
                "coordinate_system": "same frozen encoder, generation, 3072 Q24 feature coordinates; all |feature_i| <= 8Q",
                "domain": "integer Linf cube around each declared feature vector, intersected with native feature bounds",
                "property": "guards: both routers keep the same strict winner and unchanged selected child keeps semantic action; target: edited router and its selected child keep their new strict winners",
                "integer_rule": "exact sign-aware affine interval, then actual monotone truncation toward zero",
                "radius_selection": "largest radius passing this sufficient independent-row interval rule, not the true largest safe region",
                "new_model_execution": False, "new_task_or_label": False,
                "all_16_anchors_previously_exposed": True,
                "finite_logit_drift_guard_tolerance_not_extended": True,
                "raw_prompt_similarity_and_encoder_stability_not_inferred": True}
    write(out / "PROTOCOL.json", protocol)
    rows, reference_calls = [], 0
    for role in ("guards", "targets"):
        for observation in request[role]:
            center = observation["features_q24"]
            before = native_integer_reference(parent, center)
            after = native_integer_reference(child, center)
            reference_calls += 2
            route = after["unique_action"]
            if route is None or (role == "guards" and before["unique_action"] != route):
                raise ValueError("native guard action mismatch")
            selected_child = profile["branches"][route]["head"]
            semantic = native_integer_reference(selected_child, center)
            reference_calls += 1
            if semantic["unique_action"] is None:
                raise ValueError("selected child has no semantic winner")
            heads = [(child, route, 1), (selected_child, semantic["unique_action"], 1)]
            if role == "guards":
                heads.append((parent, route, 1))
            radius = largest_sufficient_radius(heads, center)
            value = {"request_id": observation["request_id"], "role": role,
                     "candidate_route_index": route, "selected_child_semantic_index": semantic["unique_action"],
                     "radius_feature_q24": radius, "radius_real_feature_units": radius / Q,
                     "router_score_intervals_at_radius": intervals(child, center, radius),
                     "selected_child_score_intervals_at_radius": intervals(selected_child, center, radius),
                     "next_integer_radius_fails_sufficient_rule": radius == 2 * BOUND or not predicate(heads, center, radius + 1)}
            if role == "targets":
                margin_heads = [(child, route, observation["minimum_margin_q24"]), (selected_child, semantic["unique_action"], 1)]
                value["original_target_margin_radius_q24"] = largest_sufficient_radius(margin_heads, center)
            rows.append(value)
    result = {"schema": "hepta-q24-fixed-feature-routing-envelopes-result-v2", "completed": True,
              "protocol_sha256": sha(out / "PROTOCOL.json"), "candidate_head_digest": child["expected_head_digest"],
              "rows": rows, "minimum_guard_radius_feature_q24": min(r["radius_feature_q24"] for r in rows if r["role"] == "guards"),
              "reference_anchor_head_forwards": reference_calls, "native_head_forwards": 0,
              "encoder_forwards": 0, "new_task_episodes": 0, "generalization_claimed": False,
              "total_wall_seconds": time.perf_counter() - started}
    write(out / "RESULT.json", result)
    print(json.dumps({"completed": True, "minimum_guard_radius_feature_q24": result["minimum_guard_radius_feature_q24"],
                      "targets": [r for r in rows if r["role"] == "targets"],
                      "total_wall_seconds": result["total_wall_seconds"]}))


if __name__ == "__main__":
    main()
