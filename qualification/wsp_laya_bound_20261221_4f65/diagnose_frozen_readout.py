#!/usr/bin/env python3
"""Deterministic frozen-readout diagnosis on actual retained Laya training rows.

The reachability calculation uses the real affine score model with frozen
captured h3. It is not a universal bound on native floating-point execution,
upstream edits, or a claim of prospective model quality.
"""
from pathlib import Path
from fractions import Fraction
import argparse
import hashlib
import json
import math
import numpy as np


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(value):
    return Fraction.from_float(float(value))


def metrics(logits, labels):
    shifted = logits.astype(np.float64) - logits.max(axis=1, keepdims=True)
    log_z = np.log(np.exp(shifted).sum(axis=1))
    probabilities = np.exp(shifted - log_z[:, None])
    targets = np.eye(logits.shape[1])[labels]
    return {
        "accuracy": float(np.mean(logits.argmax(axis=1) == labels)),
        "cross_entropy": float(np.mean(log_z - shifted[np.arange(len(labels)), labels])),
        "multiclass_brier_sum": float(np.mean(np.square(probabilities - targets).sum(axis=1))),
    }


def run(inputs, output):
    manifest = json.loads((inputs / "SOURCE_MANIFEST.json").read_text())
    for item in manifest["files"]:
        raw = (inputs / item["name"]).read_bytes()
        if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
            raise ValueError("retained member differs: " + item["name"])
    protocol = json.loads((inputs / "CPU_INPUTS.json").read_text())

    def load(name):
        return np.fromfile(inputs / name, dtype="<f4")

    labels = np.array([row["target_class"] for row in protocol["targets"]])
    h = np.stack([load(f"row-{i:02d}-parent-scorer3-input.f32.bin").reshape(7, 768)
                  for i in range(len(labels))])
    parent = np.stack([load(f"row-{i:02d}-parent-logits.f32.bin")
                       for i in range(len(labels))])
    child = np.stack([load(f"row-{i:02d}-child-logits.f32.bin")
                      for i in range(len(labels))])
    base = load("parent-scorer-3.base.weight.bin")
    a = load("parent-scorer-3.A.bin")
    b = load("parent-scorer-3.B.bin")[0]
    bias = load("parent-scorer-3.base.bias.bin")[0]
    for array in (h, parent, child, base, a):
        if not np.isfinite(array).all():
            raise ValueError("non-finite retained input")
    if not math.isfinite(float(b)) or not math.isfinite(float(bias)):
        raise ValueError("non-finite retained scalar")
    cpu_logits = (h @ base + bias) + (h @ a) * b
    base_norm_squared = sum((exact(w) ** 2 for w in base), Fraction(0))
    radius_squared = base_norm_squared / 40000  # exact (0.005 * ||base||)^2
    radius = math.sqrt(float(radius_squared))
    prediction = parent.argmax(axis=1)
    details = []
    for i, (target, predicted) in enumerate(zip(labels, prediction)):
        margin = exact(parent[i, predicted]) - exact(parent[i, target])
        diff_norm_squared = sum(
            ((exact(x) - exact(y)) ** 2 for x, y in zip(h[i, target], h[i, predicted])),
            Fraction(0),
        )
        maximum_gain_squared = radius_squared * diff_norm_squared
        strict_separation = predicted != target and margin > 0 and margin ** 2 > maximum_gain_squared
        min_radius = (float(margin) / math.sqrt(float(diff_norm_squared))
                      if predicted != target and diff_norm_squared else 0.0)
        details.append({
            "index": i, "row_id": protocol["targets"][i]["training_row_id"],
            "target": int(target), "prediction": int(predicted),
            "margin": float(margin),
            "maximum_linear_margin_gain": math.sqrt(float(maximum_gain_squared)),
            "minimum_required_readout_l2": min_radius,
            "minimum_required_budget_multiplier": min_radius / radius,
            "strict_squared_inequality_exact": bool(strict_separation),
            "margin_squared_exact": str(margin ** 2),
            "maximum_gain_squared_exact": str(maximum_gain_squared),
        })
    wrong = [row for row in details if row["target"] != row["prediction"]]
    result = {
        "schema": "hepta.actual-laya-frozen-readout-reachability.v1",
        "inputs_manifest_sha256": sha((inputs / "SOURCE_MANIFEST.json").read_bytes()),
        "script_sha256": sha(Path(__file__).read_bytes()),
        "verified_input_members": len(manifest["files"]),
        "data_scope": "32 previously exposed historical training rows; no fresh holdout",
        "parent_id": protocol["parent_id"],
        "historical_child_id": protocol["historical_child_id"],
        "historical_child_is_matched_control": False,
        "rows": len(labels), "options": 7, "frozen_feature_dimension": 768,
        "parent_metrics": metrics(parent, labels),
        "historical_child_metrics": metrics(child, labels),
        "label_counts": {str(k): int(np.sum(labels == k)) for k in range(7)},
        "radius_definition": "0.005 times captured base readout L2; ball centered at captured parent effective readout",
        "radius_squared_exact": str(radius_squared),
        "radius": radius,
        "wrong_rows": len(wrong),
        "wrong_rows_outside_readout_ball": sum(r["strict_squared_inequality_exact"] for r in wrong),
        "smallest_necessary_budget_multiplier_among_wrong": min(r["minimum_required_budget_multiplier"] for r in wrong),
        "cpu_nested_f32_vs_original_max_abs_logit_error": float(np.max(np.abs(cpu_logits - parent))),
        "native_rounding_bound_proven": False,
        "fixed_features_linear_model_bound": True,
        "all_upstream_or_joint_edits_ruled_out": False,
        "shared_scalar_bias_changes_softmax": False,
        "scope_note": "A target must overtake the existing predicted class. Cauchy-Schwarz gives a necessary condition; exact rational comparisons use retained F32 values. The historical native logits are treated as fixed intercepts. This is not a native arithmetic proof or a full-model impossibility result.",
        "details": details,
    }
    output.write_text(json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: value for key, value in result.items() if key != "details"}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.inputs, args.output)

