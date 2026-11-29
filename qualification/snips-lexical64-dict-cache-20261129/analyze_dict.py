"""Analyze every frozen case; a failed or absent case cannot be discarded."""
import json
import os
import sys

from dict_common import BASELINE, ROOT, THREAD_KEYS, encoded, sha, source_check, write_synced

if any(os.environ.get(key) != "1" for key in THREAD_KEYS):
    raise RuntimeError("analysis requires the same single-thread environment")
sys.path.insert(0, str(BASELINE))
import numpy as np
from study_analysis import paired_ratio
from run_dict_experiment import read_prior


def main():
    config, harness_sha, _ = source_check()
    schedule = json.loads((ROOT / "SCHEDULE.json").read_bytes())
    records = read_prior(schedule, harness_sha)
    expected_environment_sha = sha(encoded(json.loads((ROOT / "ENVIRONMENT_LOCK.json").read_bytes())))
    by_case = {record["case_id"]: record for record in records}
    results, failures = [], []
    for case in schedule:
        record = by_case.get(case["case_id"])
        item = {"case": case, "recorded": record is not None}
        if record is None:
            failures.append(case["case_id"] + ": absent completed process record")
            results.append(item)
            continue
        observation = record["observation"]
        checks = {
            "exit_zero": record["returncode"] == 0,
            "observation_present": isinstance(observation, dict),
            "record_case": record["case"] == case,
        }
        if isinstance(observation, dict):
            checks.update({
                "case_identity": all(observation[key] == case[key] for key in ("case_id", "block", "position", "method", "encoder", "cells")),
                "new_harness_identity": observation["new_harness_manifest_sha256"] == harness_sha,
                "old_harness_identity": observation["old_harness_manifest_sha256"] == config["baseline"]["harness_sha256"],
                "old_selection_identity": observation["old_selection_sha256"] == config["baseline"]["selection_sha256"],
                "environment_identity": observation["environment_lock_sha256"] == expected_environment_sha,
                "python_hash_seed": observation["python_hash_seed"] == config["python_hash_seed"],
                "effective_hash_marker": observation["hash_marker_result_decimal"] == json.loads((ROOT / "ENVIRONMENT_LOCK.json").read_bytes())["hash_marker_result_decimal"],
                "worker_frozen_identity": observation["frozen_identity_gate"] is True and all(observation["frozen_identity_checks"].values()),
                "feature_identity": observation["feature_matrix_sha256"] == config["expected"][case["method"]]["feature_matrix_sha256"],
                "weight_identity": observation["weight_sha256"] == config["expected"][case["method"]]["weight_sha256"],
                "score_identity": observation["heldout_score_sha256"] == config["expected"][case["method"]]["heldout_score_sha256"],
                "weight_bound": observation["method_observation"]["max_abs_weight"] <= 8.0,
            })
            if case["method"] == "ridge":
                numerical = observation["method_observation"]["numerical"]
                checks["ridge_system"] = numerical["system_gate"] is True
                checks["ridge_residual"] = numerical["residual_gate"] is True
            if case["encoder"] == "cache":
                cache = observation["cache"]
                checks["cache_limit"] = (
                    cache["enabled"] is True
                    and 0 < cache["structural_maximum_retained_bytes"] <= config["cache"]["max_retained_object_bytes"]
                    and 0 < cache["observed_conservative_peak_retained_bytes"] <= cache["structural_maximum_retained_bytes"]
                    and cache["observed_max_dict_container_bytes"] <= config["cache"]["dict_container_ceiling"]
                )
                checks["cache_parameters"] = (
                    cache["capacity"] == config["cache"]["capacity"]
                    and cache["max_token_utf8_bytes"] == config["cache"]["max_token_utf8_bytes"]
                )
            else:
                checks["no_baseline_cache"] = observation["cache"]["enabled"] is False
            artifact_root = (ROOT / record["observation_relative_path"]).parent
            artifact_ok = True
            for artifact in observation["artifacts"]:
                raw = (artifact_root / artifact["path"]).read_bytes()
                artifact_ok &= len(raw) == artifact["bytes"] and sha(raw) == artifact["sha256"]
            checks["artifact_bytes"] = artifact_ok
            with np.load(artifact_root / "state.npz", allow_pickle=False) as restored:
                weights = restored["weights"]
                checks["weight_readback"] = sha(weights.astype("<f8", copy=False).tobytes()) == config["expected"][case["method"]]["weight_sha256"]
                checks["finite_readback"] = bool(np.isfinite(weights).all()) and float(np.max(np.abs(weights))) <= 8.0
            scores = np.load(artifact_root / "holdout_scores.npy", allow_pickle=False)
            checks["score_readback"] = sha(scores.astype("<f8", copy=False).tobytes()) == config["expected"][case["method"]]["heldout_score_sha256"]
            checks["finite_scores"] = bool(np.isfinite(scores).all())
        item["checks"] = checks
        item["gate"] = all(checks.values())
        if not item["gate"]:
            failures.append(case["case_id"] + ": " + ", ".join(key for key, value in checks.items() if not value))
        results.append(item)
    cost, summaries = {}, {}
    for method in config["methods"]:
        baseline_records, cache_records = [], []
        for block in range(config["schedule"]["blocks"]):
            baseline_case = next(case for case in schedule if (case["block"], case["method"], case["encoder"]) == (block, method, "baseline"))
            cache_case = next(case for case in schedule if (case["block"], case["method"], case["encoder"]) == (block, method, "cache"))
            baseline_records.append(by_case.get(baseline_case["case_id"]))
            cache_records.append(by_case.get(cache_case["case_id"]))
        complete = all(record is not None for record in baseline_records + cache_records)
        method_cost = {"all_21_pairs_present": complete, "metrics": {}}
        if complete:
            for metric in (*config["qualification"]["primary_metrics"], *config["qualification"]["supplemental_metrics"]):
                baseline_values = [record[metric] for record in baseline_records]
                cache_values = [record[metric] for record in cache_records]
                if min(baseline_values + cache_values) <= 0:
                    method_cost["metrics"][metric] = {"gate": False, "reason": "nonpositive measurement"}
                    continue
                ratio = paired_ratio(cache_values, baseline_values, config["qualification"]["bootstrap_seed"])
                ratio["baseline_values_ns"] = baseline_values
                ratio["cache_values_ns"] = cache_values
                if metric in config["qualification"]["primary_metrics"]:
                    ratio["gate"] = bool(
                        ratio["geometric_ratio"] <= config["qualification"]["geometric_ratio_max"]
                        and ratio["bootstrap_95_percent"][1] < config["qualification"]["bootstrap_upper_strictly_less_than"]
                    )
                method_cost["metrics"][metric] = ratio
        method_cost["primary_gate"] = complete and all(
            method_cost["metrics"].get(metric, {}).get("gate") is True
            for metric in config["qualification"]["primary_metrics"]
        )
        cost[method] = method_cost
        for encoder, method_records in (("baseline", baseline_records), ("cache", cache_records)):
            observations = [record["observation"] for record in method_records if record and isinstance(record["observation"], dict)]
            if len(observations) == 21:
                summaries[method + "/" + encoder] = {
                    "cases": len(observations),
                    "median_parent_wall_ns": float(np.median([record["parent_wall_ns"] for record in method_records])),
                    "median_child_cpu_ns": float(np.median([record["child_cpu_ns"] for record in method_records])),
                    "median_total_cpu_ns": float(np.median([record["total_cpu_ns"] for record in method_records])),
                    "median_max_rss_kib_linux": float(np.median([observation["max_rss_kib_linux"] for observation in observations])),
                    "phases_median_ns": {
                        phase: {
                            clock: float(np.median([observation["phases"][phase][clock] for observation in observations]))
                            for clock in ("wall_ns", "cpu_ns")
                        }
                        for phase in observations[0]["phases"]
                    },
                    "holdout_accuracy": sorted({observation["holdout"]["accuracy"] for observation in observations}),
                    "holdout_mse": sorted({observation["holdout"]["mse"] for observation in observations}),
                    "training_objective": sorted({observation["training_objective"] for observation in observations}),
                }
    cache_reports = [
        record["observation"]["cache"] for record in records
        if isinstance(record["observation"], dict) and record["observation"].get("encoder") == "cache"
    ]
    cache_statistics_identical = len(cache_reports) == 42 and all(report == cache_reports[0] for report in cache_reports)
    if not cache_statistics_identical:
        failures.append("cache reports differ across deterministic cases or fewer than 42 were recorded")
    exact_pair_readbacks = []
    for method in config["methods"]:
        for block in range(21):
            pair = [case for case in schedule if (case["block"], case["method"]) == (block, method)]
            records_pair = [by_case.get(case["case_id"]) for case in pair]
            equal = False
            if all(record is not None and isinstance(record["observation"], dict) for record in records_pair):
                roots = [(ROOT / record["observation_relative_path"]).parent for record in records_pair]
                with np.load(roots[0] / "state.npz", allow_pickle=False) as left, np.load(roots[1] / "state.npz", allow_pickle=False) as right:
                    weights_equal = (left["weights"].dtype == right["weights"].dtype and left["weights"].shape == right["weights"].shape and left["weights"].tobytes() == right["weights"].tobytes())
                left_scores = np.load(roots[0] / "holdout_scores.npy", allow_pickle=False)
                right_scores = np.load(roots[1] / "holdout_scores.npy", allow_pickle=False)
                equal = (weights_equal and left_scores.dtype == right_scores.dtype and left_scores.shape == right_scores.shape and left_scores.tobytes() == right_scores.tobytes())
            exact_pair_readbacks.append({"method": method, "block": block, "weights_and_scores_bytes_equal": equal})
    if not all(item["weights_and_scores_bytes_equal"] for item in exact_pair_readbacks):
        failures.append("saved weight or score bytes differ in a baseline/cache pair")
    result = {
        "schema": "snips.lexical64.dict-cache.analysis.v1",
        "new_harness_manifest_sha256": harness_sha,
        "scope": "already observed holdout; frozen byte-identity engineering study only",
        "scheduled_cases": len(schedule), "completed_process_records": len(records),
        "all_case_gates": len(records) == len(schedule) and all(item.get("gate", False) for item in results),
        "case_results": results, "paired_cost": cost, "summaries": summaries,
        "cache_statistics_identical": cache_statistics_identical,
        "cache_report": cache_reports[0] if cache_reports else None,
        "exact_saved_pair_byte_comparisons": exact_pair_readbacks,
        "failures": failures,
        "global_qualification": not failures and all(item["primary_gate"] for item in cost.values()),
        "rule": "both methods must pass both primary cost gates plus all correctness gates; no selecting one favorable component",
    }
    destination = ROOT / "results" / "ANALYSIS.json"
    write_synced(destination, encoded(result))
    print(json.dumps({
        "completed": len(records), "correctness_failures": failures,
        "paired_cost": cost, "global_qualification": result["global_qualification"],
    }, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
