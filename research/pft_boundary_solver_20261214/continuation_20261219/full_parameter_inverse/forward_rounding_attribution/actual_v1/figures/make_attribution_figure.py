#!/usr/bin/env python3
"""Author-side JSON arithmetic and a figure of six already observed attribution points."""
import argparse
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path

import numpy as np

MAIN_SHA = "5d27a9f9d7bd2388f01e9385232f74fdc9002b9ec7e6b498b32ec966207092b0"
OUTER_SHA = "7c24e3c85b713d2aff18b2060cda9d506a2db78eaa7e5d235491360381d709f1"
FJ_SHA = "fcb775933a6baaa2a8aa6201c189c5a874f2d4828b541b0d448ccc8169984eb5"
CORE_SHA = "84a092c6a7609193b70073b963fed49dedddeacee5a6c98c74b74504948d922e"
SERIES = [
    ("historical_F32_target_residual", "Historical F32 target residual", "#26456e", "o"),
    ("weight_rounding_effect_under_promoted_path", "Weight rounding: A - B", "#c57c16", "D"),
    ("parent_centered_historical_minus_promoted_path", "Parent-centered path difference", "#8655a3", "s"),
    ("promoted_ideal_change_minus_old_J_prediction", "Ideal promoted change - old-J prediction", "#188879", "^"),
]

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def load_fixed(path, expected):
    require(identity(path)["sha256"] == expected, "fixed input SHA: " + str(path))
    return json.loads(path.read_bytes())

def author_check(audit):
    main_path = audit / "FORWARD_ROUNDING_ATTRIBUTION_RESULT.json"
    outer_path = audit / "FORWARD_ROUNDING_ATTRIBUTION_OUTER_RESULT.json"
    fj_path = audit / "FROZEN_J_CORRECTION_RESULT.json"
    core_path = audit / "frozen_j_actual/frozen_j_correction_run_v1/correction/CORRECTION_RESULT.json"
    result = load_fixed(main_path, MAIN_SHA)
    outer = load_fixed(outer_path, OUTER_SHA)
    fj = load_fixed(fj_path, FJ_SHA)
    core = load_fixed(core_path, CORE_SHA)
    require(result["complete"] and result["protocol_completed"], "completed protocol")
    require(result["parent_parameters_and_buffers_restored"] and result["clone_parameters_and_buffers_restored"] and result["original_parent_unchanged"], "recorded parent state checks")
    require(not result["all_F64_forward_claim"] and not result["pure_curvature_or_uniform_error_bound_claim"] and not result["new_training_or_quality_claim"] and not result["raw_parameter_arrays_saved"], "claim limitations")
    require(result["correction_result_sha256"] == FJ_SHA and outer["result_sha256"] == MAIN_SHA, "cross-result identities")
    require(outer["execution"]["returncode"] == 0 and outer["execution"]["owned_process_group_stopped"], "outer completion")
    counts = result["counts"]
    require(counts["ordinary_calls"] == 16 and counts["ordinary_prompts"] == 32 and counts["ordinary_input_token_visits"] == 4096, "ordinary counts")
    require(counts["forward_totals"]["clone"]["calls_completed"] == 14 and counts["forward_totals"]["original_f32"]["calls_completed"] == 2, "clone and original forwards")
    require(counts["clone_installations_started"] == counts["clone_installations_completed"] == 12 and counts["original_model_candidate_installations"] == 0, "install counts")
    require(all(v == 0 for v in counts["new_derivative_and_solve_calls"].values()), "no new derivative/solve")
    controls = result["parent_controls"]
    h0 = np.asarray(core["parent_before"]["log_probs"], dtype=np.float64)
    p0 = np.asarray(controls["promoted_parent_before"]["log_probs"], dtype=np.float64)
    for prefix, baseline in (("original", h0), ("promoted", p0)):
        before, after = (controls[prefix + "_parent_" + suffix] for suffix in ("before", "after"))
        require(np.array_equal(before["log_probs"], baseline) and before["log_probs"] == after["log_probs"], "parent vector repetition")
        require(before["artifact"]["sha256"] == after["artifact"]["sha256"], "recorded parent artifact repetition")
    for name in ("current_F32_parent_exact_repeat", "current_F32_parent_matches_saved_correction_controls", "promoted_parent_exact_repeat", "path_control_qualified"):
        require(result["control_consistency"][name], "control qualification: " + name)
    require(controls["original_parent_before"]["artifact"]["sha256"] == core["parent_before"]["artifact"]["sha256"], "saved F32 parent artifact identity")
    inventory = result["clone_identity"]["full_promoted_parent_word_audit"]
    require(len(inventory["parameter"]) == 76 and len(inventory["buffer"]) == 1, "clone inventory")
    require(sum(x["elements"] for x in inventory["parameter"]) == 14067712, "clone parameter count")
    for row in inventory["parameter"] + inventory["buffer"] + inventory["plain_tensor_attributes"]:
        require(row["exact_word_readback_verified"] and row["unequal_storage_words"] == 0 and row["actual_array_sha256"] == row["expected_array_sha256"], "recorded word audit consistency")
    require(all(x["dtype"] == "float64" for x in inventory["parameter"] + inventory["buffer"]), "promoted registered dtype")
    expected_points = [(e, i) for e in (0.001, 0.01, 0.05) for i in (0, 11)]
    require([(x["epsilon"], x["index"]) for x in result["points"]] == expected_points, "preselected first/last points only")
    checked_points = []
    max_vector_error = max_norm_ulps = max_gram_error = max_identity_error = 0.0
    for point in result["points"]:
        history = core["arms"][point["arm"]]["points"][point["index"]]
        compact = fj["summary"]["arms"][point["arm"]]["points"][point["index"]]
        require(point["label"] == history["label"] and point["historical_F32_log_probs"] == history["actual_log_probs"], "historical point match")
        require(point["section_z"] == history["section_z"] and point["stored_dual_coefficients"] == history["dual_coefficients"], "fixed z and dual")
        require(point["target_log_probs"] == core["arms"][point["arm"]]["target_log_probs"], "original target retained")
        require(point["historical_observation_artifact"] == compact["observation_artifact"], "fixed historical NPZ identity")
        require(point["clone_parent_restored"] and point["original_parent_unchanged"], "point restoration flags")
        ref = history["installation_details_artifact"]
        detail_path = core_path.parent / ref["filename"]
        require(identity(detail_path) == {"bytes": ref["file_bytes"], "sha256": ref["sha256"]}, "fixed historical installation detail")
        per_parameter = json.loads(detail_path.read_bytes())["summary"]["per_parameter"]
        linear = np.sum([x["ideal_linear_change"] for x in per_parameter], axis=0, dtype=np.float64)
        old = np.asarray(point["historical_F32_log_probs"], dtype=np.float64)
        a = np.asarray(point["branches"]["rounded_F32_lifted"]["log_probs"], dtype=np.float64)
        b = np.asarray(point["branches"]["ideal_F64"]["log_probs"], dtype=np.float64)
        target = np.asarray(point["target_log_probs"], dtype=np.float64)
        expected = {
            "historical_F32_target_residual": old - target,
            "promoted_ideal_target_residual": b - target,
            "weight_rounding_effect_under_promoted_path": a - b,
            "historical_F32_minus_promoted_rounded_path": old - a,
            "parent_historical_F32_minus_promoted_path": h0 - p0,
            "historical_F32_change_minus_old_J_prediction": old - h0 - linear,
            "promoted_ideal_change_minus_old_J_prediction": b - p0 - linear,
            "parent_centered_historical_minus_promoted_path": (old - a) - (h0 - p0),
        }
        require(set(expected) == set(point["attribution"]["vectors"]), "eight vector identities")
        norm_ulps = {}
        for key, vector in expected.items():
            observed = np.asarray(point["attribution"]["vectors"][key], dtype=np.float64)
            error = float(np.max(np.abs(vector - observed)))
            max_vector_error = max(max_vector_error, error)
            require(np.array_equal(vector, observed), "vector formula mismatch: " + key)
            norm = math.hypot(*map(float, vector))
            recorded = point["attribution"]["norms"][key]
            error_ulps = abs(norm - recorded) / math.ulp(recorded)
            require(error_ulps <= 2.0, "hypot vs recorded norm: " + key)
            norm_ulps[key] = error_ulps
            max_norm_ulps = max(max_norm_ulps, error_ulps)
        actual_gram = np.asarray(core["gram"]) @ np.asarray(point["stored_dual_coefficients"]) - np.asarray(point["section_z"])
        gram_error = float(np.max(np.abs(actual_gram - np.asarray(point["stored_K_times_dual_minus_z"]))))
        require(gram_error == 0.0, "stored 2x2 Gram multiplication")
        max_gram_error = max(max_gram_error, gram_error)
        direct = expected["promoted_ideal_target_residual"] + expected["weight_rounding_effect_under_promoted_path"] + expected["historical_F32_minus_promoted_rounded_path"]
        centered = expected["promoted_ideal_change_minus_old_J_prediction"] + expected["weight_rounding_effect_under_promoted_path"] + expected["parent_centered_historical_minus_promoted_path"]
        identities = {"target_residual": float(np.linalg.norm(expected["historical_F32_target_residual"] - direct)),
            "parent_centered": float(np.linalg.norm(expected["historical_F32_change_minus_old_J_prediction"] - centered))}
        require(identities == point["attribution"]["identity_roundoff_norms"], "reported vector sum residuals")
        max_identity_error = max(max_identity_error, *identities.values())
        for branch in point["branches"].values():
            require(branch["path"] == "clone" and branch["logits_dtype"] == "float64" and branch["post_forward_state_unchanged"] and branch["parameter_buffer_sha256"] == branch["installed_promoted_state_sha256"], "branch state/dtype metadata")
        checked_points.append({
            "label": point["label"], "epsilon": point["epsilon"], "index_zero_based": point["index"],
            "display_point_number": point["index"] + 1,
            "old_J_nominal_prediction_from_saved_per_parameter_records": linear.tolist(),
            "vectors": {k: v.tolist() for k, v in expected.items()},
            "norms": point["attribution"]["norms"], "hypot_vs_recorded_norm_ulp_difference": norm_ulps,
            "identity_roundoff_norms": identities,
        })
    return {
        "schema": "pft.forward-rounding-attribution.author-recomputation.v1",
        "reviewer_role": "author of attribution core; arithmetic recomputation, not an independent implementation audit",
        "new_model_execution": False,
        "new_array_or_parameter_installation": False,
        "new_derivative_or_linear_solve": False,
        "raw_NPZ_or_J_or_parameter_arrays_read": False,
        "input_identities": {p.name: identity(p) for p in (main_path, outer_path, fj_path, core_path)},
        "six_original_installation_detail_files_checked_by_original_SHA": True,
        "vector_formula_checks": 48, "maximum_vector_formula_absolute_error": max_vector_error,
        "maximum_hypot_vs_recorded_norm_ulp_difference": max_norm_ulps,
        "maximum_stored_gram_residual_recomputation_error": max_gram_error,
        "maximum_vector_sum_identity_roundoff_norm": max_identity_error,
        "counts": counts, "loader": result["loader"],
        "control_consistency": result["control_consistency"],
        "promoted_parent_minus_historical_parent_log_probs": (p0 - h0).tolist(),
        "original_parent_unchanged_recorded": result["original_parent_unchanged"],
        "original_and_clone_restoration_recorded": result["parent_parameters_and_buffers_restored"] and result["clone_parameters_and_buffers_restored"],
        "reported_ML_cost": result["cost"],
        "outer_wall_seconds": outer["wall_seconds"],
        "outer_execution_cost": outer["execution"],
        "disk_usage_before_final_receipt": outer["disk_usage_before_final_receipt"],
        "plain_tensor_attribute_dtypes": [{"module": x["module"], "attribute": x["attribute"], "dtype": x["dtype"]} for x in inventory["plain_tensor_attributes"]],
        "all_F64_forward_claim": False,
        "pure_Taylor_curvature_claim": False,
        "contribution_percentages_from_norm_ratios": False,
        "points": checked_points,
        "limitations": [
            "The historical candidate F32 outputs are saved outputs, not candidate forwards repeated in this run.",
            "A-B compares installed parameter values under the same promoted path, with internal F32 attention/RoPE operations retained.",
            "Cross-path and old-J remainders are not pure Taylor curvature or a uniform derivative bound.",
            "Norms do not add: vector terms may cancel. The figure contains no contribution percentages.",
            "This arithmetic reads original saved JSON only; tensor readbacks and state restoration are recorded evidence, not repeated here.",
        ],
    }

def draw(summary, out):
    os.environ.setdefault("MPLCONFIGDIR", "/tmp/pft_53fa14228509_attribution_mpl")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import LogLocator, NullFormatter
    matplotlib.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10.5,
        "axes.spines.top": False, "axes.spines.right": False, "svg.hashsalt": MAIN_SHA,
        "savefig.facecolor": "white"})
    fig, ax = plt.subplots(figsize=(12.0, 7.1))
    fig.subplots_adjust(left=0.10, right=0.98, bottom=0.22, top=0.76)
    x = np.arange(6)
    for group in (0, 2, 4):
        if group != 2:
            ax.axvspan(group - 0.48, group + 1.48, color="#f1f4f7", zorder=0)
    offsets = (-0.21, -0.07, 0.07, 0.21)
    for (key, label, color, marker), offset in zip(SERIES, offsets):
        values = [p["norms"][key] for p in summary["points"]]
        require(all(v > 0 for v in values), "positive log plot values")
        ax.scatter(x + offset, values, s=70, c=color, marker=marker,
            edgecolors="white", linewidths=0.65, label=label, zorder=3)
    ax.set_yscale("log")
    ax.set_ylim(5e-6, 1.5e-3)
    ax.set_xlim(-0.5, 5.5)
    ax.set_xticks(x, ["Point 1", "Point 12"] * 3)
    ax.set_ylabel("L2 norm of two observed log probabilities", labelpad=10)
    ax.yaxis.set_major_locator(LogLocator(base=10))
    ax.yaxis.set_minor_locator(LogLocator(base=10, subs=(2, 5)))
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.grid(axis="y", which="major", color="#c9cfd5", linewidth=0.75)
    ax.grid(axis="y", which="minor", color="#e0e4e8", linewidth=0.5, linestyle=":")
    for center, label in ((0.5, "epsilon = 0.001"), (2.5, "epsilon = 0.01"), (4.5, "epsilon = 0.05")):
        ax.text(center, -0.13, label, ha="center", va="top", transform=ax.get_xaxis_transform(), fontsize=11)
    fig.suptitle("Fixed first and last iterates: rounding and numerical path effects", x=0.10, y=0.96, ha="left", fontsize=16, fontweight="bold")
    fig.text(0.10, 0.905, "Six pre-registered points  |  Author-side recomputation of saved results", color="#465260", fontsize=11)
    ax.legend(loc="lower left", bbox_to_anchor=(-0.01, 1.02), ncol=2, frameon=False,
        columnspacing=1.7, handletextpad=0.5, fontsize=10)
    fig.text(0.10, 0.072, "Promoted parameters and logits; internal F32 casts remain. No new model evaluation.", fontsize=10, color="#465260")
    fig.text(0.10, 0.036, "Vector terms may cancel: norms are not contribution percentages. Old-J remainders span numerical paths.", fontsize=10, color="#465260")
    fig.savefig(out / "forward_rounding_attribution.png", dpi=240, metadata={"Software": "Saved-result author recomputation; " + MAIN_SHA})
    fig.savefig(out / "forward_rounding_attribution.svg", metadata={"Date": None, "Creator": "Saved-result author recomputation; " + MAIN_SHA})
    plt.close(fig)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    summary = author_check(args.audit)
    summary["source"] = identity(Path(__file__))
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "AUTHOR_RECOMPUTATION.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    stream = io.StringIO()
    fields = ["epsilon", "point_number"] + list(summary["points"][0]["norms"])
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    for point in summary["points"]:
        writer.writerow({"epsilon": point["epsilon"], "point_number": point["display_point_number"], **point["norms"]})
    (args.output / "ATTRIBUTION_VALUES.csv").write_text(stream.getvalue())
    draw(summary, args.output)
    outputs = {p.name: identity(p) for p in sorted(args.output.iterdir()) if p.is_file()}
    manifest = {"schema": "pft.attribution.saved-results-figure.v1", "source": summary["source"],
        "inputs": summary["input_identities"], "author_side_recomputation": True,
        "new_model_execution": False, "outputs": outputs}
    (args.output / "FIGURE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "checks": summary["vector_formula_checks"], "outputs": outputs}, indent=2))

if __name__ == "__main__":
    main()

