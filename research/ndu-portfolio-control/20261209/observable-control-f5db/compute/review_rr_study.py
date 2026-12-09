"""Recompute all retained endpoint statistics without loading a model or torch."""

import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np


PINS = {
    "RESULTS.json": "d0e9cd50d26b2160c8dac7cea32c6df76627c265fab4c8f94a8ff7fbe799f566",
    "ALL_ENDPOINTS_AND_BOOTSTRAP.npz": "3695e15d96cc1e646d22446fd66a991e4d720c1f3745422f553b037d40b4efa6",
    "FROZEN.json": "d8d4989fa3e181e8ee0b186b87a606278f63f4e229fa6ec60d484700a37a60de",
    "SELECTION.json": "97b18a0624d18b75515feb36a439914a23a49277703c4c0a78cac2c606f6c9f1",
    "EXECUTION.json": "0aa1ea9e034fe8f10d1deb2d077dba2be564f54d02b3c8f7a780e160cf95755b",
}
METRICS = ["ndu_J", "joint", "marginal", "joint_sampled_text"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def mean(values):
    flat = np.asarray(values).reshape(-1)
    return math.fsum(map(float, flat)) / len(flat)


def percentile(sorted_values, probability):
    position = probability * (len(sorted_values) - 1)
    low, high = math.floor(position), math.ceil(position)
    return sorted_values[low] + (position - low) * (sorted_values[high] - sorted_values[low])


def main(root, output):
    require(not output.exists(), "Output must be new")
    for name, expected in PINS.items():
        require(hashlib.sha256((root / name).read_bytes()).hexdigest() == expected, "Original file identity: " + name)
    report, frozen, selected, execution = [
        json.loads((root / name).read_text())
        for name in ("RESULTS.json", "FROZEN.json", "SELECTION.json", "EXECUTION.json")]
    require(report["status"] == "complete_registered_actual_RR_NDU_training_study"
            and execution["scientific_complete"] is True, "Original study incomplete")
    require(report["metrics"] == METRICS
            and report["array_file_sha256"] == PINS["ALL_ENDPOINTS_AND_BOOTSTRAP.npz"]
            and execution["analysis_result_sha256"] == PINS["RESULTS.json"]
            and execution["analysis_array_sha256"] == PINS["ALL_ENDPOINTS_AND_BOOTSTRAP.npz"],
            "Original result/array binding")
    for key, name in (("freeze_sha256", "FROZEN.json"), ("selection_sha256", "SELECTION.json")):
        require(report[key] == execution[key] == PINS[name], "Freeze/selection binding")
    endpoints = report["all_endpoint_order"]
    require(len(endpoints) == len(set(endpoints)) == 9 and endpoints[0] == "ancestor"
            and set(endpoints) == set(frozen["endpoints"]), "Complete nine-endpoint population")
    require(frozen["training_updates"] == 960
            and frozen["actual_full_training_model_Adam_dual_restores"] == 8,
            "Actual endpoint restores")
    for name in endpoints[1:]:
        row = frozen["endpoints"][name]
        require(row["actual_complete_original_restore"] is True and len(row["completed_case_ids"]) == 120,
                "Complete trained checkpoint prefix")
    jobs = report["all101_jobs"]
    require(len(jobs) == len({row["job_id"] for row in jobs}) == 101, "All original jobs")
    roles = Counter(row["job_id"].split("/")[0] for row in jobs)
    require(roles == {"PREFLIGHT": 1, "TRAIN": 64, "FIT": 18, "CONFIRMATION": 18}, "Job role counts")
    with np.load(root / "ALL_ENDPOINTS_AND_BOOTSTRAP.npz", allow_pickle=False) as archive:
        require(set(archive.files) == {"bootstrap_indices", *[f"endpoint{i:02d}" for i in range(9)]},
                "Exact retained array members")
        samples = archive["bootstrap_indices"].copy()
        arrays = {name: archive[f"endpoint{i:02d}"].copy() for i, name in enumerate(endpoints)}
    require(samples.shape == (2000, 15, 8) and samples.dtype == np.int64
            and bool(((samples >= 0) & (samples < 8)).all()), "Original within-mask paired resamples")
    require(all(v.shape == (15, 8, 4) and v.dtype == np.float64 and np.isfinite(v).all()
                for v in arrays.values()), "Complete confirmation arrays")
    maximum_error = 0.0
    checked_scalars = 0

    def equal(actual, reference):
        nonlocal maximum_error, checked_scalars
        error = abs(actual - reference)
        require(error <= 5e-15, "Statistical replay difference exceeds explicit floating tolerance")
        maximum_error = max(maximum_error, error)
        checked_scalars += 1

    means = {name: {metric: mean(array[:, :, j]) for j, metric in enumerate(METRICS)}
             for name, array in arrays.items()}
    for row in report["all_nine_confirmation_means"]:
        name = row["endpoint"]
        require(len(row["by_mask"]) == 15 and {r["mask"] for r in row["by_mask"]} == set(range(1, 16)),
                "Complete mask population")
        for j, metric in enumerate(METRICS):
            equal(means[name][metric], row["means"][metric])
            for group in row["by_mask"]:
                equal(mean(arrays[name][group["mask"] - 1, :, j]), group[metric])

    pairs = {(name, "ancestor") for name in endpoints[1:]}
    seeds = sorted({name.split("-seed")[1] for name in endpoints[1:]})
    require(len(seeds) == 2, "Original two training seeds")
    for seed in seeds:
        for left, right in (("cv_ndu", "raw_ndu"), ("cv_fixed_risk", "cv_ndu"),
                            ("cv_dual_risk", "cv_ndu"), ("cv_dual_risk", "cv_fixed_risk")):
            pairs.add((left + "-seed" + seed, right + "-seed" + seed))
    comparisons = report["all64_nominal_paired_comparisons"]
    require(len(comparisons) == 64
            and {(r["left"], r["right"], r["metric"]) for r in comparisons}
            == {(a, b, m) for a, b in pairs for m in METRICS}, "All predeclared comparisons")
    for row in comparisons:
        j = METRICS.index(row["metric"])
        delta = arrays[row["left"]][:, :, j] - arrays[row["right"]][:, :, j]
        equal(mean(delta), row["mean_left_minus_right"])
        for index, expected in enumerate(row["mask_mean_differences"]):
            equal(mean(delta[index]), expected)
        # Use compensated means and explicit order statistics, without importing
        # the scientific analyzer or generating new bootstrap randomness.
        resampled = sorted(mean(delta[np.arange(15)[:, None], indices]) for indices in samples)
        for actual, expected in zip((percentile(resampled, .025), percentile(resampled, .975)),
                                    row["nominal_percentile95_interval"], strict=True):
            equal(actual, expected)
        require(row["descriptive_not_familywise_or_accepted_update"] is True,
                "Do not promote nominal intervals into an acceptance gate")
    fit = selected["all_endpoint_FIT_means"]
    eligible = [name for name in endpoints[1:] if fit[name]["joint"] <= .65]
    choice = min(eligible, key=lambda name: (fit[name]["ndu_J"], fit[name]["joint"], endpoints.index(name))) if eligible else min(
        endpoints[1:], key=lambda name: (fit[name]["joint"], fit[name]["ndu_J"], endpoints.index(name)))
    require(eligible == selected["eligible_candidate_ids"] == []
            and choice == selected["chosen_candidate"] == report["FIT_chosen_candidate"]
            and selected["confirmation_results_read"] is False
            and selected["candidate_accepted_or_deployed"] is False,
            "Original FIT-only fallback selection")
    require(selected["chosen_model_sha256"] == frozen["endpoints"][choice]["model_sha256"],
            "Original selected checkpoint")
    require(report["actual_population_counts"] == execution["actual_population_counts"],
            "Original execution counts")
    output.mkdir(parents=True)
    with (output / "ALL_NINE_ENDPOINTS.csv").open("x", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["endpoint", *METRICS, "reciprocal_capped_J",
                                                     "delta_J", "delta_joint", "FIT_selected"],
                                lineterminator="\n")
        writer.writeheader()
        for name in endpoints:
            writer.writerow({"endpoint": name, **means[name], "reciprocal_capped_J": 1 / means[name]["ndu_J"],
                             "delta_J": means[name]["ndu_J"] - means["ancestor"]["ndu_J"],
                             "delta_joint": means[name]["joint"] - means["ancestor"]["joint"],
                             "FIT_selected": name == choice})
    result = {
        "schema": "hepta.rr-study.independent-retained-statistics.v1", "status": "passed",
        "source_file_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "original_file_sha256": PINS, "numpy": str(np.__version__),
        "endpoint_arrays": 9, "confirmation_cases_per_endpoint": 120, "metrics": METRICS,
        "all_nominal_comparisons_checked": 64, "retained_bootstrap_resamples": 2000,
        "scalar_comparisons": checked_scalars, "maximum_absolute_replay_difference": maximum_error,
        "actual_population_counts": report["actual_population_counts"], "original_job_role_counts": dict(roles),
        "original_fit_eligible_candidate_ids": eligible, "unchanged_fit_choice": choice,
        "original_FIT_means": fit, "all_confirmation_means": means,
        "selected_minus_ancestor": [r for r in comparisons if r["left"] == choice and r["right"] == "ancestor"],
        "scope": "Recomputed all retained endpoint means and paired intervals; did not reconstruct media, gradients or checkpoints",
        "raw_neural_outputs_and_gradient_tensor_readback_here": False,
        "new_neural_calls": 0, "new_optimizer_updates": 0, "new_statistical_random_draws": 0,
        "familywise_confirmation_or_joint_gate_executed": False,
        "reciprocal_J_is_a_truncated_objective_summary_not_population_NDU": True,
    }
    with (output / "RESULT.json").open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps({k: result[k] for k in ("status", "scalar_comparisons",
                                           "maximum_absolute_replay_difference", "unchanged_fit_choice")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    main(options.evidence, options.output)
