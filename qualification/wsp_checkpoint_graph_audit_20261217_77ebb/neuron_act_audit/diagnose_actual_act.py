#!/usr/bin/env python3
"""Read-only, source-bound ACT snapshot controllability diagnosis.

No labels, parameter write, model forward, quality score, or optimizer is used.
Exact rank and norm feasibility refer to real arithmetic on stored F32 values.
The original unmerged Torch backend is not certified by these calculations.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np


SNAPSHOTS = {
    "parent": ("private/act_capture/act_snapshot_4.npz",
               "act_capture/ACTUAL_RESULT.json",
               "5e33dafd52c752865bfbee8c49cf90da2f6d3f9a9e907a959dfe8f1d03e53ce3"),
    "source": ("private/source_act_capture/source_act_snapshot_4.npz",
               "private/source_act_capture/ACTUAL_RESULT.json",
               "1b1e62af65cbc5f050278ecd9a624b3e676d89c1314ffd8009e1697b9185b73c"),
}
SOURCE_MERGED_SHA = "00b394aa141ee1855fe604116181a788ab18e44690ddf83bf676db83b164e3b0"
PARENT_MERGED_SHA = "1c6eb4f79ccd9167befead4ee916584039d2a58d9551c4965eb01c815d7baff3"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fx(x):
    return F(float(x))


def dot(a, b):
    return sum((x * y for x, y in zip(a, b)), F(0))


def mv(a, b):
    return [dot(row, b) for row in a]


def inverse(a):
    """Exact Gauss-Jordan; only at most four rows in this audit."""
    n = len(a)
    m = [list(row) + [F(i == j) for j in range(n)] for i, row in enumerate(a)]
    pivots = []
    for j in range(n):
        pivot = next((i for i in range(j, n) if m[i][j]), None)
        require(pivot is not None, "singular exact Gram matrix")
        m[j], m[pivot] = m[pivot], m[j]
        q = m[j][j]
        pivots.append(q)
        m[j] = [x / q for x in m[j]]
        for i in range(n):
            if i != j:
                q = m[i][j]
                m[i] = [x - q * y for x, y in zip(m[i], m[j])]
    require(all(m[i][j] == F(i == j) for i in range(n) for j in range(n)),
            "inverse exact identity")
    return [row[n:] for row in m], pivots


def fraction_record(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator),
            "display_only": float(x)}


def sqrt_upper(x, bits=80):
    require(x >= 0, "nonnegative radicand")
    scale = 1 << bits
    z = math.isqrt((x.numerator * scale * scale) // x.denominator)
    if z * z * x.denominator < x.numerator * scale * scale:
        z += 1
    return F(z, scale)


def exp_rational_upper(x, degree=16):
    term = F(1)
    total = term
    for k in range(1, degree + 1):
        term *= x / k
        total += term
    omitted = term * x / (degree + 1)
    ratio = x / (degree + 2)
    require(0 <= ratio < 1, "Taylor positive remainder bound")
    return total + omitted / (1 - ratio)


def snapshot(root, role):
    npz_name, receipt_name, expected = SNAPSHOTS[role]
    p = root / npz_name
    raw = p.read_bytes()
    require(sha(raw) == expected, role + " NPZ SHA")
    receipt_raw = (root / receipt_name).read_bytes()
    receipt = json.loads(receipt_raw)
    require(receipt["snapshot_sha256"] == expected, role + " receipt snapshot pin")
    require(receipt["snapshot_bytes"] == len(raw), role + " receipt snapshot size")
    with np.load(p, allow_pickle=False) as z:
        data = {k: z[k].copy() for k in z.files}
    require(set(data) == set(receipt["arrays"]), role + " complete array roster")
    for name, array in data.items():
        bound = receipt["arrays"][name]
        require(list(array.shape) == bound["shape"], role + " shape " + name)
        require(str(array.dtype) == bound["dtype"], role + " dtype " + name)
        require(sha(array.tobytes(order="C")) == bound["raw_c_order_sha256"],
                role + " raw array SHA " + name)
        require(array.dtype.kind in "fiu" and np.isfinite(array).all(),
                role + " numeric finite " + name)
    return data, {"path": str(p), "bytes": len(raw), "sha256": expected,
                  "arrays_verified": len(data), "receipt_sha256": sha(receipt_raw)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source_root", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    started = time.perf_counter()
    root = args.source_root
    parent, pp = snapshot(root, "parent")
    source, sp = snapshot(root, "source")

    public = root / "publication/qualification/wsp_r22_20261217/source_act_capture"
    manifest_raw = (public / "ACTUAL_MANIFEST.json").read_bytes()
    manifest = json.loads(manifest_raw)
    receipt_entry = next(x for x in manifest["files"] if x["name"] == "ACTUAL_RESULT.json")
    raw_receipt = (root / SNAPSHOTS["source"][1]).read_bytes()
    require(receipt_entry["sha256"] == sha(raw_receipt)
            and receipt_entry["bytes"] == len(raw_receipt), "source public manifest pin")
    for name in parent:
        if name.startswith("parent_factor__"):
            require(parent[name].tobytes() == source[name].tobytes(),
                    "identical configured-parent factors")
    require(parent["act_final_base_weight"].tobytes()
            == source["act_final_base_weight"].tobytes(), "same frozen ACT base")
    require(parent["act_final_base_bias"].tobytes()
            == source["act_final_base_bias"].tobytes(), "same frozen ACT final bias")
    require(not np.any(parent["parent_factor__model.act_head.2.B"]), "zero parent ACT B")

    w0 = source["act_final_base_weight"].copy()
    a = source["source_factor__model.act_head.2.A"]
    b = source["source_factor__model.act_head.2.B"]
    ws = w0.copy()
    ws[:, :64] += b @ a
    require(sha(w0.tobytes()) == PARENT_MERGED_SHA, "full parent effective matrix")
    require(sha(ws.tobytes()) == SOURCE_MERGED_SHA, "full source F32 merged matrix")
    require(np.array_equal(ws[:, 64:], w0[:, 64:]), "uneditable suffix unchanged")
    hh = source["act_final_input"].astype(np.float64)
    require(np.array_equal(source["act_final_input"], source["act_hidden"]),
            "stored final input equals ACT hidden")
    h = [[fx(x) for x in row[:64]] for row in hh]
    hf = [[fx(x) for x in row] for row in hh]
    weight0 = [[fx(x) for x in row] for row in w0]
    weights = [[fx(x) for x in row] for row in ws]
    bias = [fx(x) for x in source["act_final_base_bias"]]
    outputs0 = [[dot(weight0[j], row) + bias[j] for j in range(2)] for row in hf]
    outputss = [[dot(weights[j], row) + bias[j] for j in range(2)] for row in hf]
    dy = [[outputss[i][j] - outputs0[i][j] for j in range(2)] for i in range(4)]
    m0 = [y[0] - y[1] for y in outputs0]
    ms = [y[0] - y[1] for y in outputss]
    q = sum((x * x for row in weight0 for x in row), F(0))
    radius2 = q / 40000
    actual_delta2 = sum(((weights[i][j] - weight0[i][j]) ** 2
                         for i in range(2) for j in range(256)), F(0))
    require(actual_delta2 <= radius2, "actual source meets per-ACT exact norm budget")

    # The actual four-state Gram matrix is exact dyadic; rank proof uses Fraction.
    gram = [[dot(x, y) for y in h] for x in h]
    gi, pivots = inverse(gram)
    norm_ref_path = root / "act_reachability/NORM_REFERENCE.json"
    norm_ref = json.loads(norm_ref_path.read_text())
    q_ref = F(int(norm_ref["exact_squared_norms"]["act_head.2"]
                  ["denominator_scaled_2p298"]), 1 << 298)
    require(q == q_ref, "ACT norm recomputed from raw full matrix equals old reference")
    h64 = hh[:, :64]
    singular = np.linalg.svd(h64, compute_uv=False)
    cosines = h64 @ h64.T / np.outer(np.linalg.norm(h64, axis=1), np.linalg.norm(h64, axis=1))

    # A fixed rank-one A permits only one independent margin vector.
    af = [fx(x) for x in a[0]]
    fixed_a_scores = [dot(row, af) for row in h]
    require(all(t != 0 for t in fixed_a_scores), "nonzero response in all four retained rows")
    bdiff = fx(b[0, 0]) - fx(b[1, 0])
    require(bdiff != 0, "source B permits nonzero A tangent")
    parent_a = [fx(x) for x in parent["parent_factor__model.act_head.2.A"][0]]
    parent_h = [[fx(x) for x in row[:64]] for row in parent["act_final_input"]]
    parent_a_scores = [dot(row, parent_a) for row in parent_h]
    require(all(t != 0 for t in parent_a_scores), "nonzero parent fixed-A margin direction")
    inference_lock_path = (root / "publication/qualification/wsp_r22_20261217"
                           / "act_threshold/INFERENCE_LOCK.json")
    inference_lock_raw = inference_lock_path.read_bytes()
    inference_lock = json.loads(inference_lock_raw)
    require(inference_lock["npz_pins"] == {
        "parent_npz": pp["sha256"], "source_npz": sp["sha256"]}, "inference snapshot pins")
    source_receipt = json.loads(raw_receipt)
    require(source_receipt["source_sha256"] == inference_lock["source_adapter_sha256"]
            == source_receipt["input_sha256"]["source"], "source adapter identity across receipts")
    require(source_receipt["input_sha256"]["parent_act_capture"] == pp["sha256"]
            and source_receipt["input_sha256"]["parent_act_receipt"] == pp["receipt_sha256"],
            "source capture binds the verified parent capture and receipt")
    temperature = F(2753449, 1024)
    require(fx(inference_lock["temperature"]) == temperature, "actual frozen inference temperature")
    threshold_lower = temperature * F(8, 5)
    e_upper = exp_rational_upper(F(8, 5))
    require(e_upper < 5, "strict log(5) > 8/5 certificate")

    rows = []
    for i in range(4):
        retained = [j for j in range(4) if j != i]
        gr = [[gram[j][k] for k in retained] for j in retained]
        gri, _ = inverse(gr)
        g = [gram[j][i] for j in retained]
        projection_coeff = mv(gri, g)
        residual2 = gram[i][i] - dot(g, projection_coeff)
        require(residual2 > 0, "strict state residual feature direction")
        yd = [[dy[j][output] for j in retained] for output in range(2)]
        beta = [mv(gri, x) for x in yd]
        energy_retained = sum((dot(yd[k], beta[k]) for k in range(2)), F(0))
        require(energy_retained <= radius2, "source retention constraints feasible in relaxation")
        center = m0[i] + dot(g, [x - y for x, y in zip(beta[0], beta[1])])
        width2 = 2 * (radius2 - energy_retained) * residual2
        width_upper = sqrt_upper(width2)
        unprotected_width = sqrt_upper(2 * radius2 * gram[i][i])

        def minimum_for_margin(target):
            return energy_retained + (target - center) ** 2 / (2 * residual2)

        plus_one2 = minimum_for_margin(ms[i] + 1)
        # log5 is not used in any exact decision: 8/5 is a strict necessary lower bound.
        require(threshold_lower > center, "necessary threshold above exact retained center")
        threshold_min2 = minimum_for_margin(threshold_lower)
        threshold_without_retention2 = (threshold_lower - m0[i]) ** 2 / (2 * gram[i][i])
        exact_ei_min2 = gi[i][i] / 2
        rows.append({
            "state": i,
            "source_cached_F32_margin_display": float(source["act_logits"][i, 0]) - float(source["act_logits"][i, 1]),
            "source_exact_merged_real_margin": fraction_record(ms[i]),
            "parent_exact_merged_real_margin_at_source_hidden": fraction_record(m0[i]),
            "merged_real_minus_cached_margin_display": float(ms[i]) - (float(source["act_logits"][i, 0]) - float(source["act_logits"][i, 1])),
            "unprotected_parent_centered_margin_radius_upper": fraction_record(unprotected_width),
            "retained_other_three_full_logits": True,
            "retention_minimum_effective_energy": fraction_record(energy_retained),
            "retained_center_margin": fraction_record(center),
            "orthogonal_feature_residual_squared": fraction_record(residual2),
            "conditional_interval_lower_outward": fraction_record(center - width_upper),
            "conditional_interval_upper_outward": fraction_record(center + width_upper),
            "conditional_source_margin_increase_max_upper": fraction_record(center + width_upper - ms[i]),
            "conditional_source_margin_decrease_max_upper": fraction_record(ms[i] - center + width_upper),
            "one_unit_independent_margin_minimum_delta_norm_display": math.sqrt(float(exact_ei_min2)),
            "plus_one_margin_with_full_retention_minimum_parent_energy": fraction_record(plus_one2),
            "plus_one_infeasible_exact_relaxed_norm_gate": plus_one2 > radius2,
            "threshold_necessary_minimum_energy_strict_lower": fraction_record(threshold_min2),
            "threshold_necessary_radius_over_current_strict_lower_display": math.sqrt(float(threshold_min2 / radius2)),
            "threshold_infeasible_exact_relaxed_norm_gate": threshold_min2 > radius2,
            "threshold_no_retention_necessary_radius_over_current_strict_lower_display": math.sqrt(float(threshold_without_retention2 / radius2)),
            "fixed_A_retain_any_other_margin_forces_zero_margin_change_exact": True,
        })

    cached = source["act_logits"].astype(np.float64)
    merged_real = np.array([[float(x) for x in row] for row in outputss])
    # These output vectors never leave the report as weights or new checkpoints.
    result = {
        "schema": "hepta.wsp.actual-act-joint-controllability-audit.v3",
        "audit_script_sha256": sha(Path(__file__).read_bytes()),
        "snapshots": {"parent": pp, "source": sp},
        "source_public_manifest_sha256": sha(manifest_raw),
        "norm_reference_sha256": sha(norm_ref_path.read_bytes()),
        "inference_lock_sha256": sha(inference_lock_raw),
        "source_adapter_sha256": inference_lock["source_adapter_sha256"],
        "frozen_inference_profile_id": inference_lock["profile_id"],
        "source_effective_ACT_sha256": SOURCE_MERGED_SHA,
        "parent_effective_ACT_sha256": PARENT_MERGED_SHA,
        "complete_arrays_verified": pp["arrays_verified"] + sp["arrays_verified"],
        "actual_source_per_ACT_norm_pass_exact": actual_delta2 <= radius2,
        "parent_ACT_squared_Frobenius_exact": fraction_record(q),
        "source_ACT_squared_displacement_exact": fraction_record(actual_delta2),
        "per_ACT_radius_squared_exact": fraction_record(radius2),
        "per_ACT_radius_display": math.sqrt(float(radius2)),
        "source_ACT_relative_norm_display": math.sqrt(float(actual_delta2 / q)),
        "H64_exact_rank": len(pivots),
        "H64_Gram_exact_elimination_pivots_nonzero": all(x != 0 for x in pivots),
        "H64_singular_values_diagnostic_only": singular.tolist(),
        "H64_condition_number_diagnostic_only": float(singular[0] / singular[-1]),
        "H64_pairwise_cosines_diagnostic_only": cosines.tolist(),
        "fixed_source_A_margin_map_exact_rank": 1,
        "fixed_source_A_response_nonzero_all_rows": True,
        "joint_free_A_B_margin_Jacobian_exact_rank_at_source": 4,
        "joint_free_A_B_margin_Jacobian_exact_rank_at_parent_B_zero": 1,
        "source_B_difference_exact": fraction_record(bdiff),
        "fixed_source_A_row_responses_display": [float(t) for t in fixed_a_scores],
        "fixed_parent_A_row_responses_display": [float(t) for t in parent_a_scores],
        "source_A_norm_display": float(np.linalg.norm(a.astype(np.float64))),
        "source_A_minus_parent_A_norm_display": float(np.linalg.norm(a.astype(np.float64) - source["parent_factor__model.act_head.2.A"].astype(np.float64))),
        "strict_exp_eight_fifths_upper": fraction_record(e_upper),
        "temperature_exact": fraction_record(temperature),
        "strict_necessary_margin_for_p_at_least_five_sixths_lower": fraction_record(threshold_lower),
        "T_log5_diagnostic_only": float(temperature) * math.log(5),
        "cached_to_exact_merged_logits_max_abs_display": float(np.max(np.abs(cached - merged_real))),
        "rows": rows,
        "scope": {
            "inputs": "four previously used PRICE training states; no labels consumed; not fresh holdout",
            "new_computation": "exact four-state Gram, full-logit-retaining constrained reachability, fixed-A versus free-A tangent rank from actual captured bytes",
            "norm_family": "per-ACT parent-centered 0.005 relative full effective matrix ball; global budget and rank-one constraints relaxed for impossibility",
            "arithmetic": "real arithmetic on exact stored F32 values; rational feasibility; 80-bit outward square roots; SVD and printed norms diagnostic",
            "physical_FP32_family_certificate": False,
            "unmerged_original_Torch_backend_executed": False,
            "new_encoder_forwards": 0,
            "new_neural_head_forwards": 0,
            "optimizer_steps": 0,
            "weight_writes": 0,
            "new_quality_or_NDU_result": False,
            "threshold_change_recommended": False,
            "no_claim_ESCALATE_is_wrong": True,
        },
        "execution": {"numpy": np.__version__, "elapsed_seconds": time.perf_counter() - started},
    }
    output = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
    with args.output.open("x", encoding="utf-8") as handle:
        handle.write(output)
    print(json.dumps({"output": str(args.output), "sha256": sha(output.encode()),
                      "arrays_verified": result["complete_arrays_verified"],
                      "rank": result["H64_exact_rank"],
                      "condition_number": result["H64_condition_number_diagnostic_only"],
                      "per_ACT_radius": result["per_ACT_radius_display"],
                      "retaining_three_max_margin_increases": [r["conditional_source_margin_increase_max_upper"]["display_only"] for r in rows],
                      "plus_one_infeasible": [r["plus_one_infeasible_exact_relaxed_norm_gate"] for r in rows],
                      "threshold_radius_factors": [r["threshold_necessary_radius_over_current_strict_lower_display"] for r in rows]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
