"""Generate bounded action-head proposals; native validation remains mandatory."""

from copy import deepcopy
from fractions import Fraction
import math
import time

import numpy as np
import scipy
from scipy.optimize import linprog

Q = 1 << 24
BOUND = 8 * Q


def checked_int(value, lower, upper):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError("integer/type/range violation")
    return value


def validate_head(head):
    width = checked_int(head["input_width"], 1, 4096)
    actions = checked_int(head["action_width"], 2, 16)
    if len(head["weights_q24"]) != (actions + 2) * width:
        raise ValueError("weight shape")
    if len(head["bias_q24"]) != actions + 2:
        raise ValueError("bias shape")
    for value in head["weights_q24"] + head["bias_q24"]:
        checked_int(value, -BOUND, BOUND)
    checked_int(head["abstain_threshold_q24"], 0, BOUND)
    return width, actions


def coordinates(mask, width):
    if not 1 <= len(mask) <= 32:
        raise ValueError("mask length")
    values = []
    for item in mask:
        if item == {"kind": "bias"}:
            values.append(width)
        elif set(item) == {"kind", "index"} and item["kind"] == "feature":
            values.append(checked_int(item["index"], 0, width - 1))
        else:
            raise ValueError("mask schema")
    if values != sorted(set(values)):
        raise ValueError("mask must be unique and ordered; bias is last")
    return values


def native_integer_reference(head, features):
    """Match checked CellHead arithmetic on already bounded integers, without identities."""
    width, actions = validate_head(head)
    if len(features) != width:
        raise ValueError("feature shape")
    for value in features:
        checked_int(value, -BOUND, BOUND)
    accumulators = []
    scores = []
    for row in range(actions + 2):
        acc = head["bias_q24"][row] * Q
        for k, value in enumerate(features):
            acc += head["weights_q24"][row * width + k] * value
        if not -(1 << 127) <= acc < (1 << 127):
            raise ValueError("i128 range")
        score = (abs(acc) // Q) * (-1 if acc < 0 else 1)
        checked_int(score, -BOUND, BOUND)
        accumulators.append(acc)
        scores.append(score)
    if scores[actions + 1] < 0:
        raise ValueError("negative uncertainty")
    winners = [i for i, v in enumerate(scores[:actions]) if v == max(scores[:actions])]
    abstain = scores[actions + 1] > head["abstain_threshold_q24"]
    return {
        "action_logits_q24": scores[:actions],
        "value_q24": scores[actions],
        "uncertainty_q24": scores[actions + 1],
        "abstain": abstain,
        "unique_action": winners[0] if len(winners) == 1 and not abstain else None,
        "accumulators": accumulators,
    }


def rounded_delta(value):
    if not math.isfinite(value):
        raise ValueError("nonfinite proposal")
    return round(Fraction.from_float(float(value)) * Q)


def apply_integer_updates(head, mask, updates):
    width, actions = validate_head(head)
    indices = coordinates(mask, width)
    if len(updates) != actions or any(len(row) != len(indices) for row in updates):
        raise ValueError("update shape")
    candidate = deepcopy(head)
    for action, row in enumerate(updates):
        for index, delta in zip(indices, row):
            checked_int(delta, -2 * BOUND, 2 * BOUND)
            array, slot = (candidate["bias_q24"], action) if index == width else (
                candidate["weights_q24"], action * width + index
            )
            array[slot] = checked_int(array[slot] + delta, -BOUND, BOUND)
    # This object is only a numerical reference, never an admitted native artifact.
    candidate.pop("expected_head_digest", None)
    return candidate


def build_problem(head, mask, guards, targets):
    """Build one sufficient Q24 margin/guard polytope for any chosen optimizer."""
    width, actions = validate_head(head)
    indices = coordinates(mask, width)
    count = len(indices)
    if not targets or len(guards) + len(targets) > 96:
        raise ValueError("bounded nonempty target workload required")
    rows = [("guard", r) for r in guards] + [("target", r) for r in targets]
    ids = [r["request_id"] for _, r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("repeated request id")
    a_ub, b_ub = [], []
    bounds = []
    for action in range(actions):
        for index in indices:
            old = head["bias_q24"][action] if index == width else head["weights_q24"][action * width + index]
            bounds.append((-8 - old / Q, 8 - old / Q))
    bounds.append((0.0, 16.0))

    def add(coefficients, rhs):
        if not math.isfinite(rhs) or not np.isfinite(coefficients).all():
            raise ValueError("nonfinite constraint")
        a_ub.append(coefficients)
        b_ub.append(rhs)

    parent_readouts = {}
    for role, row in rows:
        original = native_integer_reference(head, row["features_q24"])
        parent_readouts[row["request_id"]] = original
        if original["abstain"]:
            raise ValueError("this action-only proposal does not change abstention")
        target = original["unique_action"] if role == "guard" else row["action_index"]
        if target is None:
            raise ValueError("strict-unique guard policy does not silently discard ties")
        target = checked_int(target, 0, actions - 1)
        margin = 1 if role == "guard" else checked_int(row["minimum_margin_q24"], 1, 2 * BOUND)
        phi = np.array([1.0 if i == width else row["features_q24"][i] / Q for i in indices])
        quantization = float(np.abs(phi).sum()) / (2 * Q)
        offsets = np.array([float(Fraction(v, Q * Q)) for v in original["accumulators"][:actions]])
        for other in range(actions):
            if other == target:
                continue
            coefficients = np.zeros(actions * count + 1)
            coefficients[target * count:(target + 1) * count] = -phi
            coefficients[other * count:(other + 1) * count] = phi
            required = (margin + 2) / Q + 2 * quantization
            add(coefficients, offsets[target] - offsets[other] - required)
        for action in range(actions):
            coefficients = np.zeros(actions * count + 1)
            coefficients[action * count:(action + 1) * count] = phi
            limit = 8 - quantization - 1 / Q
            add(coefficients, limit - offsets[action])
            add(-coefficients, limit + offsets[action])
            if role == "guard":
                tolerance = checked_int(row["maximum_logit_change_q24"], 0, 2 * BOUND) / Q
                residual_budget = tolerance - quantization - 2 / Q
                if residual_budget < 0:
                    raise ValueError("requested score tolerance is below this sufficient rounding budget")
                add(coefficients, residual_budget)
                add(-coefficients, residual_budget)
    for index in range(actions * count):
        coefficients = np.zeros(actions * count + 1)
        coefficients[index], coefficients[-1] = 1, -1
        add(coefficients, 0)
        coefficients = np.zeros(actions * count + 1)
        coefficients[index], coefficients[-1] = -1, -1
        add(coefficients, 0)
    objective = np.zeros(actions * count + 1)
    objective[-1] = 1
    return {"width": width, "actions": actions, "count": count, "rows": rows,
            "parent_readouts": parent_readouts, "objective": objective,
            "a_ub": np.array(a_ub), "b_ub": np.array(b_ub), "bounds": np.array(bounds)}


def solve_proposal(head, mask, guards, targets, time_limit=30.0):
    if type(time_limit) not in (int, float) or not math.isfinite(time_limit) or not 0 < time_limit <= 60:
        raise ValueError("solver time limit")
    problem = build_problem(head, mask, guards, targets)
    actions, count, rows = problem["actions"], problem["count"], problem["rows"]
    parent_readouts = problem["parent_readouts"]
    objective, a_ub, b_ub, bounds = (problem[k] for k in ("objective", "a_ub", "b_ub", "bounds"))
    started = time.perf_counter()
    result = linprog(objective, A_ub=a_ub, b_ub=b_ub, bounds=bounds,
                     method="highs", options={"time_limit": time_limit, "primal_feasibility_tolerance": 1e-9})
    report = {"scipy_version": scipy.__version__, "status": int(result.status),
              "message": str(result.message), "solver_wall_seconds": time.perf_counter() - started,
              "rows": len(rows), "variables": len(objective), "inequalities": len(a_ub),
              "solver_success_is_not_admission": True, "exact_infeasibility_claim": False,
              "native_materialization_required": True, "native_head_forwards": 0,
              "reference_head_forwards": len(rows), "fresh_encoder_forwards": 0,
              "teacher_calls": 0, "backward_calls": 0}
    if not result.success or result.x is None:
        report["outcome"] = "no_proposal"
        return None, report
    try:
        updates = [[rounded_delta(result.x[a * count + k]) for k in range(count)] for a in range(actions)]
        candidate = apply_integer_updates(head, mask, updates)
    except ValueError as error:
        report.update({"outcome": "reference_rejected", "reason": str(error)})
        return None, report
    failures, observed = [], []
    for role, row in rows:
        before = parent_readouts[row["request_id"]]
        report["reference_head_forwards"] += 1
        try:
            after = native_integer_reference(candidate, row["features_q24"])
        except ValueError as error:
            failures.append(row["request_id"])
            observed.append({"request_id": row["request_id"], "role": role, "error": str(error)})
            continue
        record = {"request_id": row["request_id"], "role": role,
                  "before": {k: v for k, v in before.items() if k != "accumulators"},
                  "after": {k: v for k, v in after.items() if k != "accumulators"}}
        good = all(before[k] == after[k] for k in ["value_q24", "uncertainty_q24", "abstain"])
        if role == "guard":
            good &= before["unique_action"] == after["unique_action"]
            good &= max(abs(a - b) for a, b in zip(before["action_logits_q24"], after["action_logits_q24"])) <= row["maximum_logit_change_q24"]
        else:
            target = row["action_index"]
            gap = min(after["action_logits_q24"][target] - after["action_logits_q24"][a] for a in range(actions) if a != target)
            good &= after["unique_action"] == target and gap >= row["minimum_margin_q24"]
            record["target_gap_q24"] = gap
        if not good:
            failures.append(row["request_id"])
        observed.append(record)
    report.update({"outcome": "reference_pass" if not failures else "reference_rejected",
                   "objective_linf": float(result.fun), "changed_parameters": sum(v != 0 for row in updates for v in row),
                   "maximum_integer_delta": max(abs(v) for row in updates for v in row),
                   "integer_reference_checks": observed, "failures": failures})
    if failures:
        return None, report
    plan = {"parent_head_digest": head["expected_head_digest"], "mask": mask,
            "action_updates": [[{"numerator": str(v), "denominator": str(Q)} for v in row] for row in updates]}
    return plan, report
