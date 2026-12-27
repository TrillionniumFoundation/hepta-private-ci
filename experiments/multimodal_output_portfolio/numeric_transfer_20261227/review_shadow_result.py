"""Independent artifact-level recomputation; never trains or reads evaluation inputs."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import zipfile

import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def phi(delta, epsilon, width):
    return math.log((1.0 - delta) * math.exp(2.0 * epsilon) + delta * math.exp(2.0 * width)) / 2.0


def run(args):
    summary = json.loads((args.result / "SHADOW_TRANSFER_SUMMARY.json").read_text())
    manifest = json.loads((args.result / "FILE_MANIFEST.json").read_text())
    for name, entry in manifest.items():
        path = args.result / name
        if path.stat().st_size != entry["bytes"] or sha(path) != entry["sha256"]:
            raise AssertionError("Scientific artifact identity mismatch: " + name)
    with zipfile.ZipFile(args.artifact) as archive:
        if archive.testzip() is not None:
            raise AssertionError("Collected artifact CRC mismatch")
    if (summary["completed_models"] != 9 or summary["training_rows_per_model"] != 1078
            or summary["new_evaluation_data_read"] or summary["HIA_executed"] or not summary["no_candidate_updates"]):
        raise AssertionError("Finite diagnostic scope changed")
    with np.load(args.result / "SHADOW_TRANSFER_ROWS.npz", allow_pickle=False) as archive:
        rows = {name: archive[name].copy() for name in archive.files}
    if rows["conditional_tv"].shape != (9, 1078, 6) or not np.array_equal(rows["seeds"], np.repeat([1103, 2207, 3301], 3)):
        raise AssertionError("Model or conditional row layout changed")
    if not np.array_equal(rows["models"], np.tile(["initial_soft", "joint_moment", "joint_expected_net"], 3)):
        raise AssertionError("Frozen model order changed")
    records = []
    for index, record in enumerate(summary["records"]):
        delta = rows["conditional_tv"][index]
        branch = np.asarray([1.0 - (1.0 - d[0]) * (1.0 - d[1]) * min(
            1.0, (1.0 - d[2]) * (1.0 - d[3]), (1.0 - d[4]) * (1.0 - d[5])) for d in delta])
        pixel = rows["pixel_linf_error"][index]
        quality_bound = np.asarray([2.0 * value - value * value for value in pixel])
        ce_difference = np.asarray([math.log(a / b) / 2.0 for a, b in
                                    zip(rows["moment_f64"][index], rows["moment_f32"][index])])
        conditional_bound = np.asarray([phi(d, e, 1.09) for d, e in zip(branch, quality_bound)])
        root64 = -math.log(math.fsum(float(v) for v in rows["moment_f64"][index]) / 1078) / 2.0
        root32 = -math.log(math.fsum(float(v) for v in rows["moment_f32"][index]) / 1078) / 2.0
        errors = {
            "branch_bound_recomputation": float(np.max(np.abs(branch - rows["branch_path_bound"][index]))),
            "quality_bound_recomputation": float(np.max(np.abs(quality_bound - rows["quality_error_bound"][index]))),
            "conditional_CE_recomputation": float(np.max(np.abs(ce_difference - rows["conditional_ce_f32_minus_f64"][index]))),
            "conditional_Phi_recomputation": float(np.max(np.abs(conditional_bound - rows["conditional_ce_bound_R1"][index]))),
            "root_CE_F64_recomputation": abs(root64 - record["root_CE_F64"]),
            "root_CE_F32_recomputation": abs(root32 - record["root_CE_F32_shadow"]),
        }
        slack = {"path_TV_below_branch": float(np.min(branch - rows["path_tv"][index])),
                 "quality_error_below_pixel_bound": float(np.min(quality_bound - rows["observed_quality_error"][index])),
                 "conditional_CE_below_Phi": float(np.min(conditional_bound - np.abs(ce_difference)))}
        if max(errors.values()) > 2e-12 or min(slack.values()) < -2e-12:
            raise AssertionError("A row-level independent transfer check failed")
        direct_delta = math.fsum(float(v) for v in rows["path_tv"][index]) / 1078
        mixture_delta = math.fsum(float(v) for v in branch) / 1078
        d = delta.max(axis=0)
        uniform_delta = 1.0 - (1.0-d[0]) * (1.0-d[1]) * min(
            1.0, (1.0-d[2]) * (1.0-d[3]), (1.0-d[4]) * (1.0-d[5]))
        registered_bounds = {}
        for name, width in (("R1_conservative", 1.09), ("R2_R3_registered_dense", 1.04114)):
            independent = {"direct_full_path_TV_bound": phi(direct_delta, float(quality_bound.max()), width),
                           "fixed_input_mixture_bound": phi(mixture_delta, float(quality_bound.max()), width),
                           "uniform_all_prefix_bound": phi(float(uniform_delta), float(quality_bound.max()), width)}
            if any(abs(value-record["root_CE_bounds"][name][key]) > 2e-12 for key, value in independent.items()):
                raise AssertionError("Independent root transfer bound differs")
            if abs(root32-root64) > min(independent.values()) + 2e-12:
                raise AssertionError("Measured root CE difference exceeds a declared bound")
            registered_bounds[name] = independent
        records.append({"seed": int(rows["seeds"][index]), "model": str(rows["models"][index]),
                        "actual_mean_path_TV": direct_delta, "maximum_row_path_TV": float(rows["path_tv"][index].max()),
                        "maximum_pixel_Linf": float(pixel.max()), "maximum_same_path_quality_error": float(rows["observed_quality_error"][index].max()),
                        "root_CE_F32_minus_F64": root32-root64, "maximum_conditional_CE_error": float(np.abs(ce_difference).max()),
                        "root_bounds": registered_bounds, "minimum_row_slack": slack,
                        "maximum_recomputation_errors": errors, "all_row_checks_passed": True})
    report = {"schema": "hepta.numeric-transfer.collected-independent-review.v1", "completed_models": 9,
              "rows_per_model": 1078, "row_comparisons": 9702, "full_leaf_outcomes_two_profiles": 6209280,
              "all_checks_passed": True, "records": records,
              "summary_sha256": sha(args.result / "SHADOW_TRANSFER_SUMMARY.json"),
              "rows_sha256": sha(args.result / "SHADOW_TRANSFER_ROWS.npz"), "manifest_sha256": sha(args.result / "FILE_MANIFEST.json"),
              "artifact_sha256": sha(args.artifact), "reviewer_source_sha256": sha(__file__),
              "maximum_absolute_root_CE_error": max(abs(r["root_CE_F32_minus_F64"]) for r in records),
              "maximum_absolute_conditional_CE_error": max(r["maximum_conditional_CE_error"] for r in records),
              "maximum_same_path_quality_error": max(r["maximum_same_path_quality_error"] for r in records),
              "scope": "Independent scalar recomputation of collected per-row coupling/quality/Phi/root CE diagnostics. Full PMF TV values originate from the frozen complete-leaf computation, not a second generator run or sampled rollouts. Fixed original-training domain only; no HIA execution, outward rounding certificate, or evaluation data read."}
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps({key: report[key] for key in ("all_checks_passed", "row_comparisons", "maximum_absolute_root_CE_error",
                                                "maximum_absolute_conditional_CE_error", "maximum_same_path_quality_error")}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
