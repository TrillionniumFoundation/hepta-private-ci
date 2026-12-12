"""Matched-mask linear-head Adam comparison, with all attempts retained."""

import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from q24_policy_lp import Q, apply_integer_updates, coordinates, native_integer_reference, rounded_delta


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


def assess(head, mask, updates, request):
    result = {"passed": False, "failures": [], "reference_head_forwards": 0, "readouts": []}
    try:
        candidate = apply_integer_updates(head, mask, updates)
    except ValueError as error:
        result["failures"].append({"kind": "parameters", "message": str(error)})
        return result
    for role in ("guards", "targets"):
        for row in request[role]:
            result["reference_head_forwards"] += 1
            try:
                after = native_integer_reference(candidate, row["features_q24"])
                record = {"request_id": row["request_id"], "role": role,
                          "action_logits_q24": after["action_logits_q24"], "action": after["unique_action"]}
                if role == "guards":
                    result["reference_head_forwards"] += 1
                    before = native_integer_reference(head, row["features_q24"])
                    difference = max(abs(a - b) for a, b in zip(after["action_logits_q24"], before["action_logits_q24"]))
                    record["maximum_logit_change_q24"] = difference
                    good = before["unique_action"] == after["unique_action"] and difference <= row["maximum_logit_change_q24"]
                else:
                    target = row["action_index"]
                    gap = min(after["action_logits_q24"][target] - after["action_logits_q24"][a]
                              for a in range(head["action_width"]) if a != target)
                    record["target_gap_q24"] = gap
                    good = after["unique_action"] == target and gap >= row["minimum_margin_q24"]
                if after["abstain"] or not good:
                    result["failures"].append({"kind": "contract", "request_id": row["request_id"]})
                result["readouts"].append(record)
            except ValueError as error:
                result["failures"].append({"kind": "forward", "request_id": row["request_id"], "message": str(error)})
    result["passed"] = not result["failures"]
    result["maximum_integer_delta"] = max(abs(v) for row in updates for v in row)
    result["changed_parameters"] = sum(v != 0 for row in updates for v in row)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    request = json.loads(Path(args.request).read_text())
    head, mask = request["parent"], request["plan"]["mask"]
    width, actions = head["input_width"], head["action_width"]
    indices = coordinates(mask, width)
    rows = request["guards"] + request["targets"]
    n_guard = len(request["guards"])
    if len(rows) != 16 or n_guard != 15 or actions != 2:
        raise ValueError("this frozen comparison is only the declared 15+1 two-action workload")
    checkpoints, learning_rates, penalties = [200, 1000, 2000], [0.01, 0.1], [1.0, 10.0, 100.0]
    protocol = {"schema": "hepta-q24-feedback-gradient-comparison-v1", "request_sha256": sha(args.request),
                "source_sha256": {Path(__file__).name: sha(__file__), "q24_policy_lp.py": sha(Path(__file__).with_name("q24_policy_lp.py"))},
                "declared_after_lp_result": True, "fresh_holdout": False,
                "same_parent_features_mask_targets_guards": True,
                "optimizer": "Adam with exact analytic backward for the frozen-feature affine head",
                "float_dtype": "float64", "learning_rates": learning_rates, "guard_logit_mse_penalties": penalties,
                "checkpoints": checkpoints, "steps_per_run": 2000,
                "beta1": 0.9, "beta2": 0.999, "epsilon": 1e-8, "delta_l2_penalty": 0.001,
                "loss": "weighted CE (target weight 15, each guard weight 1) + lambda*mean squared guard logit drift + 0.001*mean(delta**2)",
                "constraint_enforcement": "parameter-box projected updates, then exact integer-reference guard/target gate; native gate still mandatory",
                "selection": "among all passing checkpoints choose minimum quantized Linf update, then earlier run/checkpoint; otherwise no accepted candidate",
                "native_head_forwards": 0, "new_teacher_calls": 0, "new_encoder_forwards": 0,
                "numpy_version": np.__version__}
    write(out / "PROTOCOL.json", protocol)
    feature = np.array([[1.0 if i == width else row["features_q24"][i] / Q for i in indices] for row in rows])
    original = [native_integer_reference(head, row["features_q24"]) for row in rows]
    offset = np.array([[v / (Q * Q) for v in row["accumulators"][:actions]] for row in original])
    labels = np.array([row["unique_action"] for row in original[:n_guard]] + [r["action_index"] for r in request["targets"]])
    case_weight = np.array([1.0] * n_guard + [float(n_guard)])
    case_weight /= case_weight.sum()
    base_parameters = np.array([[head["bias_q24"][a] / Q if i == width else head["weights_q24"][a * width + i] / Q
                                 for i in indices] for a in range(actions)])
    lower, upper = -8 - base_parameters, 8 - base_parameters
    records, trials = [], []
    best = None
    backward_steps = 0
    for learning_rate in learning_rates:
        for penalty in penalties:
            trial_start = time.perf_counter()
            delta, moment, second = np.zeros_like(base_parameters), np.zeros_like(base_parameters), np.zeros_like(base_parameters)
            trial = {"run_index": len(trials), "learning_rate": learning_rate, "guard_mse_penalty": penalty,
                     "started_steps": 0, "completed_steps": 0, "checkpoints": []}
            for step in range(1, 2001):
                trial["started_steps"] += 1
                logits = offset + feature @ delta.T
                exp = np.exp(logits - logits.max(axis=1, keepdims=True))
                probabilities = exp / exp.sum(axis=1, keepdims=True)
                gradient_logits = probabilities.copy()
                gradient_logits[np.arange(len(rows)), labels] -= 1
                gradient_logits *= case_weight[:, None]
                gradient_logits[:n_guard] += 2 * penalty * (logits[:n_guard] - offset[:n_guard]) / (n_guard * actions)
                gradient = gradient_logits.T @ feature + 0.002 * delta / delta.size
                moment = 0.9 * moment + 0.1 * gradient
                second = 0.999 * second + 0.001 * gradient * gradient
                delta -= learning_rate * (moment / (1 - 0.9 ** step)) / (np.sqrt(second / (1 - 0.999 ** step)) + 1e-8)
                delta = np.clip(delta, lower, upper)
                if not np.isfinite(delta).all():
                    raise ValueError("nonfinite Adam state")
                trial["completed_steps"] += 1
                backward_steps += 1
                if step in checkpoints:
                    updates = [[rounded_delta(float(v)) for v in row] for row in delta]
                    assessment = assess(head, mask, updates, request)
                    record = {"run_index": trial["run_index"], "step": step, "assessment": assessment,
                              "updates_q24": updates, "elapsed_run_wall_seconds": time.perf_counter() - trial_start}
                    record_index = len(records)
                    records.append(record)
                    trial["checkpoints"].append(record_index)
                    if assessment["passed"]:
                        key = (assessment["maximum_integer_delta"], record_index)
                        if best is None or key < best[0]:
                            best = (key, record_index)
            trial["wall_seconds"] = time.perf_counter() - trial_start
            trials.append(trial)
            write(out / ("RUN_%02d.json" % trial["run_index"]), {"trial": trial, "checkpoints": [records[i] for i in trial["checkpoints"]]})
    selected = None if best is None else best[1]
    if selected is not None:
        chosen = json.loads(json.dumps(request))
        chosen["plan"]["action_updates"] = [[{"numerator": str(v), "denominator": str(Q)} for v in row]
                                             for row in records[selected]["updates_q24"]]
        write(out / "SELECTED_REQUEST.json", chosen)
    result = {"schema": "hepta-q24-feedback-gradient-comparison-result-v1", "protocol_sha256": sha(out / "PROTOCOL.json"),
              "complete": True, "trials": trials, "checkpoint_count": len(records), "selected_checkpoint": selected,
              "selected_request_sha256": None if selected is None else sha(out / "SELECTED_REQUEST.json"),
              "selection_observations": [{"run_index": r["run_index"], "step": r["step"], "passed": r["assessment"]["passed"],
                                           "failure_count": len(r["assessment"]["failures"]),
                                           "maximum_integer_delta": r["assessment"].get("maximum_integer_delta")} for r in records],
              "linear_head_backward_steps": backward_steps, "batch_forward_calls": backward_steps,
              "repeated_feature_rows_in_gradient_forward": backward_steps * len(rows),
              "reference_head_forwards": len(original) + sum(r["assessment"]["reference_head_forwards"] for r in records),
              "native_head_forwards": 0, "teacher_calls": 0, "encoder_calls": 0,
              "total_wall_seconds": time.perf_counter() - started,
              "scientific_scope": "Retrospective comparison on one exposed feedback correction and 15 exposed guards; no general BP superiority claim."}
    write(out / "RESULT.json", result)
    print(json.dumps({"complete": True, "checkpoints": len(records), "selected_checkpoint": selected,
                      "linear_head_backward_steps": backward_steps, "total_wall_seconds": result["total_wall_seconds"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
