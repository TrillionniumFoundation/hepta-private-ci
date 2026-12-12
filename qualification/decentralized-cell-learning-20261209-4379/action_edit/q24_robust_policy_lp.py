"""One robust masked proposal with exact post-quantization feature-box checks."""

import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.optimize import linprog

import q24_policy_lp as lp
from gradient_feedback_baseline import assess
from q24_feature_envelopes import intervals
from cell_head_identity import load_identity_json, verify_cell_head_identity


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


def minimum_affine(weights, bias, center, radius):
    value = bias * lp.Q
    for weight, feature in zip(weights, center):
        low, high = max(-lp.BOUND, feature - radius), min(lp.BOUND, feature + radius)
        value += weight * (low if weight >= 0 else high)
    return value


def box_check(parent, candidate, rows, radius):
    """Check sufficient statements using only integers from final parameters."""
    width, actions = parent["input_width"], parent["action_width"]
    lp.checked_int(radius, 0, 2 * lp.BOUND)
    if lp.validate_head(parent) != lp.validate_head(candidate):
        raise ValueError("head shape mismatch")
    if parent["weights_q24"][actions * width:] != candidate["weights_q24"][actions * width:] or parent["bias_q24"][actions:] != candidate["bias_q24"][actions:] or parent["abstain_threshold_q24"] != candidate["abstain_threshold_q24"]:
        raise ValueError("auxiliary rows or threshold changed")
    result = []
    for role, row in rows:
        center = row["features_q24"]
        before = lp.native_integer_reference(parent, center)
        chosen = before["unique_action"] if role == "guard" else row["action_index"]
        desired = 1 if role == "guard" else row["minimum_margin_q24"]
        tested = [("candidate", candidate)]
        if role == "guard":
            tested.append(("parent", parent))
        bounds = []
        good = True
        for name, head in tested:
            score = intervals(head, center, radius)
            margins = []
            for other in range(actions):
                if other == chosen:
                    continue
                difference = [a - b for a, b in zip(head["weights_q24"][chosen * width:(chosen + 1) * width],
                                                    head["weights_q24"][other * width:(other + 1) * width])]
                low_difference = minimum_affine(difference, head["bias_q24"][chosen] - head["bias_q24"][other], center, radius)
                numerator = low_difference - 2 * (lp.Q - 1)
                pair_bound = -((-numerator) // lp.Q)
                independent_bound = score[chosen][0] - score[other][1]
                margins.append(max(pair_bound, independent_bound))
            required = desired if name == "candidate" else 1
            good &= min(margins) >= required
            good &= all(-lp.BOUND <= lower <= upper <= lp.BOUND for lower, upper in score)
            good &= 0 <= score[actions + 1][0] <= score[actions + 1][1] <= head["abstain_threshold_q24"]
            bounds.append({"head": name, "minimum_integer_margin_lower_bound": min(margins), "score_intervals": score})
        drift = []
        if role == "guard":
            for action in range(actions):
                difference = [a - b for a, b in zip(candidate["weights_q24"][action * width:(action + 1) * width],
                                                    parent["weights_q24"][action * width:(action + 1) * width])]
                bias = candidate["bias_q24"][action] - parent["bias_q24"][action]
                low = minimum_affine(difference, bias, center, radius)
                high = -minimum_affine([-value for value in difference], -bias, center, radius)
                bound = (max(abs(low), abs(high)) + 2 * (lp.Q - 1)) // lp.Q
                drift.append(bound)
                good &= bound <= row["maximum_logit_change_q24"]
        result.append({"request_id": row["request_id"], "role": role, "passed": bool(good),
                       "margin_bounds": bounds, "guard_logit_change_upper_bounds_q24": drift})
    return result


def robust_problem(request, radius):
    lp.checked_int(radius, 0, 2 * lp.BOUND)
    head, mask = request["parent"], request["plan"]["mask"]
    base = lp.build_problem(head, mask, request["guards"], request["targets"])
    width, actions, count = base["width"], base["actions"], base["count"]
    indices = lp.coordinates(mask, width)
    features = sum(index != width for index in indices)
    rho = radius / lp.Q
    a, b = [], []

    def add(coefficients, rhs):
        if not np.isfinite(coefficients).all() or not np.isfinite(rhs):
            raise ValueError("nonfinite robust constraint")
        a.append(coefficients)
        b.append(rhs)

    for role, row in base["rows"]:
        original = base["parent_readouts"][row["request_id"]]
        target = original["unique_action"] if role == "guard" else row["action_index"]
        margin = 1 if role == "guard" else row["minimum_margin_q24"]
        phi = np.array([1.0 if i == width else row["features_q24"][i] / lp.Q for i in indices])
        rounding = (float(np.abs(phi).sum()) + features * rho) / (2 * lp.Q)
        offsets = [value / (lp.Q * lp.Q) for value in original["accumulators"][:actions]]
        for other in range(actions):
            if other == target:
                continue
            coefficients = np.zeros(len(base["objective"]))
            coefficients[target * count:(target + 1) * count] = -phi
            coefficients[other * count:(other + 1) * count] = phi
            coefficients[-1] = 2 * features * rho
            parent_variation = rho * sum(abs(head["weights_q24"][target * width + k] - head["weights_q24"][other * width + k]) for k in range(width)) / lp.Q
            add(coefficients, offsets[target] - offsets[other] - parent_variation - (margin + 2) / lp.Q - 2 * rounding)
        for action in range(actions):
            coefficients = np.zeros(len(base["objective"]))
            coefficients[action * count:(action + 1) * count] = phi
            parent_variation = rho * sum(abs(v) for v in head["weights_q24"][action * width:(action + 1) * width]) / lp.Q
            limit = 8 - rounding - 1 / lp.Q - parent_variation
            for sign in (1, -1):
                bounded = sign * coefficients
                bounded[-1] = features * rho
                add(bounded, limit - sign * offsets[action])
                if role == "guard":
                    tolerance = row["maximum_logit_change_q24"] / lp.Q
                    add(bounded.copy(), tolerance - rounding - 2 / lp.Q)
    a.extend(base["a_ub"][-2 * actions * count:])
    b.extend(base["b_ub"][-2 * actions * count:])
    base["a_ub"], base["b_ub"] = np.array(a), np.array(b)
    return base


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    request = load_identity_json(args.request)
    profile = load_identity_json(args.profile)
    if profile["router"] != request["parent"] or profile["encoder_digest"] != request["encoder_digest"] or profile["generation"] != request["generation"]:
        raise ValueError("frozen profile/request mismatch")
    for head in [request["parent"]] + [branch["head"] for branch in profile["branches"]]:
        verify_cell_head_identity(head, request["encoder_digest"], request["generation"])
    radius = 32
    protocol = {"schema": "hepta-q24-robust-action-proposal-v1", "source_sha256": sha(__file__),
                "input_request_sha256": sha(args.request), "profile_sha256": sha(args.profile), "radius_feature_q24": radius,
                "dependencies": {name: sha(Path(__file__).with_name(name)) for name in
                                 ("q24_policy_lp.py", "q24_feature_envelopes.py", "gradient_feedback_baseline.py", "cell_head_identity.py")},
                "declared_after_point_candidate_fragility_observed": True,
                "candidate_attempts": 1, "solver": "HiGHS min masked Linf with sufficient robust feature-box constraints",
                "optimality_scope": "new robust sufficient polytope, numerical solution only; old point-contract exact optimum does not apply",
                "full_feature_perturbation": "all 3072 coordinates vary by up to32 Q24 units; edits still use original31 features+bias mask",
                "claim": "same finite anchors with conditional feature-domain property; no new labels, user cohort, prompt stability or generalization",
                "native_materialization_still_required": True, "teacher_calls": 0, "encoder_calls": 0}
    write(out / "PROTOCOL.json", protocol)
    problem = robust_problem(request, radius)
    np.savez_compressed(out / "PROBLEM.npz", **{key: problem[key] for key in ("objective", "a_ub", "b_ub", "bounds")})
    solver_start = time.perf_counter()
    numerical = linprog(problem["objective"], A_ub=problem["a_ub"], b_ub=problem["b_ub"],
                        bounds=problem["bounds"], method="highs", options={"time_limit": 30.0, "primal_feasibility_tolerance": 1e-9})
    result = {"schema": "hepta-q24-robust-action-result-v1", "protocol_sha256": sha(out / "PROTOCOL.json"),
              "problem_sha256": sha(out / "PROBLEM.npz"), "solver_success": bool(numerical.success),
              "solver_status": int(numerical.status), "solver_message": str(numerical.message),
              "solver_wall_seconds": time.perf_counter() - solver_start,
              "exact_infeasibility_claim": False, "accepted_reference": False, "native_head_forwards": 0,
              "reference_head_forwards": len(problem["rows"]), "new_task_episodes": 0}
    if numerical.success:
        count, actions = problem["count"], problem["actions"]
        updates = [[lp.rounded_delta(float(numerical.x[action * count + k])) for k in range(count)] for action in range(actions)]
        head = lp.apply_integer_updates(request["parent"], request["plan"]["mask"], updates)
        point = assess(request["parent"], request["plan"]["mask"], updates, request)
        boxes = box_check(request["parent"], head, problem["rows"], radius)
        child_checks = []
        for role, row in problem["rows"]:
            route = problem["parent_readouts"][row["request_id"]]["unique_action"] if role == "guard" else row["action_index"]
            child = profile["branches"][route]["head"]
            observed = lp.native_integer_reference(child, row["features_q24"])
            if observed["unique_action"] is None:
                raise ValueError("child has no strict action")
            child_target = {"request_id": row["request_id"], "features_q24": row["features_q24"],
                            "action_index": observed["unique_action"], "minimum_margin_q24": 1}
            child_checks.extend(box_check(child, child, [("target", child_target)], radius))
        result.update(raw_solution=numerical.x.tolist(), raw_objective=float(numerical.fun),
                      raw_primal_max_violation=max(0.0, float(np.max(problem["a_ub"] @ numerical.x - problem["b_ub"]))),
                      updates_q24=updates, point_checks=point, feature_box_checks=boxes, child_feature_box_checks=child_checks,
                      accepted_reference=point["passed"] and all(row["passed"] for row in boxes + child_checks))
        result["reference_head_forwards"] += point["reference_head_forwards"] + 3 * len(problem["rows"])
        if result["accepted_reference"]:
            candidate = json.loads(json.dumps(request))
            candidate["plan"]["action_updates"] = [[{"numerator": str(v), "denominator": str(lp.Q)} for v in row] for row in updates]
            write(out / "REQUEST.json", candidate)
            result["request_sha256"] = sha(out / "REQUEST.json")
    result["total_wall_seconds"] = time.perf_counter() - started
    write(out / "RESULT.json", result)
    print(json.dumps({key: result.get(key) for key in
                      ("solver_success", "accepted_reference", "raw_objective", "request_sha256", "total_wall_seconds")}))


if __name__ == "__main__":
    main()
