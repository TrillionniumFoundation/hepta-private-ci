"""Reconstruct saved training calibration and inspect pinned small adapters.

No target forward pass, gradient, model mutation, or prospective evaluation.
Fractions are exact for serialized binary64 statistics, not unavailable rows.
"""

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import struct


def read_adapter(path, expected_sha):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_sha:
        raise ValueError("ADAPTER_SHA_MISMATCH")
    length = struct.unpack("<Q", data[:8])[0]
    header = json.loads(data[8 : 8 + length])
    payload = data[8 + length :]
    tensors = {}
    for name, meta in header.items():
        if name == "__metadata__":
            continue
        count = math.prod(meta["shape"])
        lo, hi = meta["data_offsets"]
        if meta["dtype"] != "F32" or not 0 <= lo < hi <= len(payload) or hi - lo != 4 * count:
            raise ValueError("ADAPTER_FORMAT")
        values = struct.unpack("<" + str(count) + "f", payload[lo:hi])
        if not all(math.isfinite(value) for value in values):
            raise ValueError("ADAPTER_NONFINITE")
        tensors[name] = (meta["shape"], values)
    return tensors


def calibration(profile, prior_brier):
    n = profile["training_rows"]
    alpha = Fraction(profile["model_weight"])
    cap = Fraction(profile["model_weight_max"])
    covariance = Fraction(profile["quadratic_numerator"])
    variance = Fraction(profile["quadratic_denominator"])
    if n <= 0 or variance <= 0 or not 0 <= alpha <= cap <= 1:
        raise ValueError("CALIBRATION_DOMAIN")
    optimum = min(cap, max(Fraction(0), covariance / variance))
    if abs(float(alpha - optimum)) > 5e-16:
        raise ValueError("CALIBRATION_OPTIMUM_MISMATCH")
    gain = (2 * alpha * covariance - alpha * alpha * variance) / n
    return {
        "alpha": float(alpha), "prior_gain": float(gain),
        "reconstructed_mean_brier": float(prior_brier - gain),
        "gain_exact_from_serialized_statistics": str(gain),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--parent", type=Path, required=True)
    parser.add_argument("--child", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    metadata_bytes = args.metadata.read_bytes()
    info = json.loads(metadata_bytes)
    parent = read_adapter(args.parent, info["parent_adapter_sha256"])
    child = read_adapter(args.child, info["child_adapter_sha256"])
    p, c, measurement = info["parent_calibration"], info["child_calibration"], info["training_measurement"]
    for field in ("training_rows", "real_target_class_counts", "train_prior_probs", "training_row_ids_digest"):
        if p[field] != c[field]:
            raise ValueError("UNEQUAL_CALIBRATION_POPULATIONS")
    if not (p["calibration_is_train_only"] and c["calibration_is_train_only"] and measurement["training_only"]):
        raise ValueError("UNEXPECTED_POPULATION_SCOPE")
    if measurement["held_out"] or p["future_value_proven"] or c["future_value_proven"]:
        raise ValueError("UNEXPECTED_PROSPECTIVE_CLAIM")
    n, counts = c["training_rows"], c["real_target_class_counts"]
    if sum(counts) != n:
        raise ValueError("CLASS_COUNTS")
    prior = [Fraction(count + 1, n + len(counts)) for count in counts]
    prior_exact = 1 + sum(v * v for v in prior) - 2 * sum(Fraction(k, n) * v for k, v in zip(counts, prior))
    prior_brier = Fraction(measurement["models"]["train_prior"]["mean_brier"])
    if abs(float(prior_exact - prior_brier)) > 2e-15:
        raise ValueError("PRIOR_MEASUREMENT_MISMATCH")
    parent_fit, child_fit = calibration(p, prior_brier), calibration(c, prior_brier)
    observed_child = measurement["models"]["calibrated_child"]["mean_brier"]
    if abs(child_fit["reconstructed_mean_brier"] - observed_child) > 2e-15:
        raise ValueError("CHILD_MEASUREMENT_MISMATCH")
    incremental_gain = Fraction(child_fit["gain_exact_from_serialized_statistics"]) - Fraction(parent_fit["gain_exact_from_serialized_statistics"])
    a_shape, a = child["model.act_head.2.A"]
    b_shape, b = child["model.act_head.2.B"]
    if a_shape != [1, 64] or b_shape != [2, 1] or b[0] != -b[1]:
        raise ValueError("ACTION_PROFILE_MISMATCH")
    contrast_squared = sum(((Fraction(b[0]) - Fraction(b[1])) * Fraction(value)) ** 2 for value in a)
    contrast_norm = math.sqrt(float(contrast_squared))
    contrast_bound = contrast_norm
    while Fraction(contrast_bound) ** 2 < contrast_squared:
        contrast_bound = math.nextafter(contrast_bound, math.inf)
    effective = {}
    for name in ("model.scorer.1", "model.scorer.3", "model.act_head.2"):
        shape_a, factor_a = child[name + ".A"]
        shape_b, factor_b = child[name + ".B"]
        rank, columns = shape_a
        rows, rank_b = shape_b
        if rank != rank_b:
            raise ValueError("FACTOR_SHAPES")
        current = [math.fsum(factor_b[r * rank + k] * factor_a[k * columns + j] for k in range(rank)) for r in range(rows) for j in range(columns)]
        if name + ".A" in parent:
            parent_a_shape, parent_a = parent[name + ".A"]
            parent_b_shape, parent_b = parent[name + ".B"]
            if parent_a_shape != shape_a or parent_b_shape != shape_b:
                raise ValueError("PARENT_FACTOR_SHAPES")
            previous = [math.fsum(parent_b[r * rank + k] * parent_a[k * columns + j] for k in range(rank)) for r in range(rows) for j in range(columns)]
        elif name == "model.act_head.2":
            previous = [0.0] * len(current)
        else:
            raise ValueError("MISSING_PARENT_PRICE_ADAPTER")
        effective[name] = {
            "editable_coordinates": len(current), "rank_cap": rank,
            "parent_adapter_frobenius": math.sqrt(math.fsum(x * x for x in previous)),
            "child_adapter_frobenius": math.sqrt(math.fsum(x * x for x in current)),
            "delta_adapter_frobenius": math.sqrt(math.fsum((x - y) ** 2 for x, y in zip(current, previous))),
        }
    result = {
        "schema": "hepta.pocket4.saved-calibration-weight-diagnosis.v1",
        "metadata_sha256": hashlib.sha256(metadata_bytes).hexdigest(),
        "scope": "Read-only pinned adapter analysis and saved training-statistic reconstruction; no new quality evaluation.",
        "parent": parent_fit, "child": child_fit,
        "child_gain_over_parent_same_calibration_budget": float(incremental_gain),
        "incremental_gain_exact_from_serialized_statistics": str(incremental_gain),
        "training_rows": n, "independent_rows": 0, "held_out": False,
        "new_actor_calls": 0, "gradient_steps": 0, "live_weight_writes": 0,
        "effective_adapter_changes": effective,
        "effective_norm_scope": "Approximate norms of real-arithmetic B*A from stored F32 factors; frozen base excluded. Not a bitwise complete-forward or full-model relative-trust check.",
        "tensor_inventory": {label: {key: {"shape": shape, "scalars": len(values), "nonzero": sum(x != 0 for x in values), "l2": math.sqrt(sum(x*x for x in values))} for key, (shape, values) in tensors.items()} for label, tensors in (("parent", parent), ("child", child))},
        "action": {
            "semantic_labels": ["ACT", "ESCALATE"], "trade_permission": False,
            "base_input_channels": 256, "editable_input_channels": 64,
            "bias_editable": False, "contrast_row_l2": contrast_norm,
            "unit_input_contrast_change_upper_bound": contrast_bound,
            "contrast_bound_scope": "Real arithmetic with stored F32 factors; does not bound complete inference rounding.",
            "common_mode_delta_exact_zero": True,
            "parent_missing_action_adapter_means": "Seeded random A, zero B: zero effective update, not both-zero initialization.",
            "base_temperature_buffers": info["base_temperature_buffers"],
            "training_only_temperature": info["training_only_temperature"],
            "natural_population_correct_probability_calibrated": False,
        },
    }
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")


if __name__ == "__main__":
    main()
