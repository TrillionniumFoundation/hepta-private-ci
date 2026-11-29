"""Frozen analysis of every scheduled trial; no adaptive trial selection."""
import argparse
import json
from pathlib import Path

import numpy as np

from study_common import ROOT, clock, elapsed, features, json_bytes, load_rows, normal_diagnostics, protocol, sha
from study_worker import write_synced


def distribution(values):
    values = np.asarray(values, dtype=np.float64)
    return {
        "n": len(values), "median": float(np.median(values)),
        "minimum": float(values.min()), "maximum": float(values.max()),
        "mean": float(values.mean()), "all_values": values.tolist(),
    }


def paired_ratio(numerator, denominator, seed):
    log_ratios = np.log(np.asarray(numerator) / np.asarray(denominator))
    rng = np.random.Generator(np.random.PCG64(seed))
    indices = rng.integers(0, len(log_ratios), size=(10000, len(log_ratios)))
    bootstrap = np.exp(log_ratios[indices].mean(axis=1))
    return {
        "n_pairs": len(log_ratios), "geometric_ratio": float(np.exp(log_ratios.mean())),
        "bootstrap_95_percent": np.quantile(bootstrap, [0.025, 0.975]).tolist(),
        "all_pair_ratios": np.exp(log_ratios).tolist(),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--selected", type=Path, required=True)
    parser.add_argument("--selected-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    started = clock()
    config, harness_sha = protocol()
    if sha(args.selected.read_bytes()) != args.selected_sha256:
        raise ValueError("selection changed")
    args.out.mkdir(parents=True, exist_ok=False)
    schedule = json.loads((ROOT / "SCHEDULE.json").read_bytes())
    journal = [json.loads(line) for line in (ROOT / "results" / "PROCESS_JOURNAL.jsonl").read_bytes().splitlines()]
    by_id = {entry["case_id"]: entry for entry in journal}
    if len(by_id) != len(journal):
        raise ValueError("duplicate process journal identity")
    failures, observations, grouped = [], [], {}
    for case in schedule:
        entry = by_id.get(case["case_id"])
        if entry is None or entry["returncode"] != 0 or entry["observation"] is None:
            failures.append({"case_id": case["case_id"], "reason": "missing or failed scheduled process"})
            continue
        observation = entry["observation"]
        if (observation.get("method"), observation.get("cells")) != (case["method"], case["cells"]):
            failures.append({"case_id": case["case_id"], "reason": "method/cell count differs from fixed schedule"})
        if sha((ROOT / entry["claim_relative_path"]).read_bytes()) != entry["claim_sha256"]:
            failures.append({"case_id": case["case_id"], "reason": "pre-spawn claim changed"})
        if (observation["harness_manifest_sha256"], observation["selection_sha256"]) != (harness_sha, args.selected_sha256):
            failures.append({"case_id": case["case_id"], "reason": "source or selection identity mismatch"})
        path = ROOT / entry["observation_relative_path"]
        if sha(path.read_bytes()) != entry["observation_sha256"]:
            failures.append({"case_id": case["case_id"], "reason": "observation changed"})
        for artifact in observation["artifacts"]:
            raw = (path.parent / artifact["path"]).read_bytes()
            if len(raw) != artifact["bytes"] or sha(raw) != artifact["sha256"]:
                failures.append({"case_id": case["case_id"], "reason": "artifact changed: " + artifact["path"]})
        observations.append((case, entry))
        grouped.setdefault((case["method"], case["cells"]), []).append((case, entry))
    feature_hashes = sorted({entry["observation"]["feature_matrix_sha256"] for _, entry in observations})
    if len(feature_hashes) != 1:
        failures.append({"reason": "feature identity differs across cases"})
    summaries, representatives, repeatability = [], {}, []
    for (method, cells), entries in sorted(grouped.items()):
        entry = entries[0][1]
        observation = entry["observation"]
        representatives[(method, cells)] = entry
        hashes = {(item["observation"]["weight_sha256"], item["observation"]["heldout_score_sha256"]) for _, item in entries}
        repeatability.append({"method": method, "cells": cells, "cases": len(entries), "unique_weight_score_pairs": len(hashes), "pass": len(hashes) == 1})
        summaries.append({
            "method": method, "cells": cells, "holdout": observation["holdout"],
            "training_objective": observation["training_objective"],
            "wall_seconds": distribution([item["parent_wall_ns"] / 1e9 for _, item in entries]),
            "child_cpu_seconds": distribution([item["child_cpu_ns"] / 1e9 for _, item in entries]),
            "parent_cpu_seconds": distribution([item["parent_cpu_ns"] / 1e9 for _, item in entries]),
            "total_cpu_seconds": distribution([item["total_cpu_ns"] / 1e9 for _, item in entries]),
            "pre_spawn_claim_wall_seconds": distribution([item["pre_spawn_claim_wall_ns"] / 1e9 for _, item in entries]),
            "pre_spawn_claim_cpu_seconds": distribution([item["pre_spawn_claim_cpu_ns"] / 1e9 for _, item in entries]),
            "phase_wall_seconds": {
                phase: distribution([item["observation"]["phases"][phase]["wall_ns"] / 1e9 for _, item in entries])
                for phase in observation["phases"]
            },
            "wire_bytes": observation["method_observation"]["wire_bytes"],
            "method_observation": observation["method_observation"],
        })
    rows = load_rows(config)
    x, y, _, roles, _ = features(rows, config)
    train_mask = roles != "holdout"
    gram, cross = x[train_mask].T @ x[train_mask], x[train_mask].T @ y[train_mask]
    prior = int(train_mask.sum()) * 0.01
    models, numeric = {}, []
    for key, entry in representatives.items():
        path = ROOT / entry["observation_relative_path"]
        with np.load(path.parent / "state.npz", allow_pickle=False) as stored:
            models[key] = stored["weights"].copy()
        w = models[key]
        finite_bounded = bool(np.isfinite(w).all() and np.max(np.abs(w)) <= 8)
        numeric.append({"method": key[0], "cells": key[1], "gate": "finite_and_weight_bound", "pass": finite_bounded})
        if key[0] == "ridge":
            normal = normal_diagnostics(w, gram, cross, prior)
            numeric.append({"method": key[0], "cells": key[1], "gate": "ridge_system_and_residual", **normal, "pass": normal["system_gate"] and normal["residual_gate"]})
    if ("ridge", 1) in models and ("rls", 1) in models:
        reference, recursive = models[("ridge", 1)], models[("rls", 1)]
        error = float(np.linalg.norm(recursive - reference) / max(np.linalg.norm(reference), np.finfo(float).tiny))
        score_error = float(np.max(np.abs(x @ (recursive - reference).T)))
        covariance_gate = all(entry["observation"]["method_observation"]["covariance_gate"] for _, entry in grouped[("rls", 1)])
        numeric.append({"method": "rls", "cells": 1, "gate": "rls_matches_ridge", "relative_weight_error": error, "max_score_error": score_error, "covariance_gate": covariance_gate, "pass": error <= 1e-8 and score_error <= 1e-8 and covariance_gate})
    for method in ("ridge", "prototype"):
        if (method, 1) not in models:
            continue
        reference_scores = x @ models[(method, 1)].T
        for cells in (2, 4):
            if (method, cells) not in models:
                continue
            scores = x @ models[(method, cells)].T
            score_error = float(np.max(np.abs(scores - reference_scores)))
            equal = bool(np.array_equal(scores.argmax(axis=1), reference_scores.argmax(axis=1)))
            numeric.append({"method": method, "cells": cells, "gate": "merge_matches_central", "max_score_error": score_error, "classification_equal": equal, "pass": score_error <= 1e-8 and equal})
    retention = by_id.get("retention")
    retention_gate = bool(retention and retention["returncode"] == 0 and retention["observation"]["all_numeric_gates_pass"])
    ratios = {}
    primary = {(case["block"], case["method"]): entry for case, entry in observations if case["kind"] == "primary"}
    if all((block, method) in primary for block in range(21) for method in ("ridge", "sgd")):
        for offset, measure in enumerate(("parent_wall_ns", "child_cpu_ns", "total_cpu_ns")):
            ratios[measure] = paired_ratio(
                [primary[(block, "ridge")][measure] for block in range(21)],
                [primary[(block, "sgd")][measure] for block in range(21)],
                config["qualification"]["bootstrap_seed"],
            )
    quality = {}
    if ("ridge", 1) in representatives and ("sgd", 1) in representatives:
        ridge = representatives[("ridge", 1)]["observation"]
        stochastic = representatives[("sgd", 1)]["observation"]
        ratio = ridge["holdout"]["mse"] / stochastic["holdout"]["mse"]
        difference = ridge["holdout"]["accuracy"] - stochastic["holdout"]["accuracy"]
        quality = {
            "ridge_accuracy": ridge["holdout"]["accuracy"], "sgd_accuracy": stochastic["holdout"]["accuracy"],
            "ridge_minus_sgd_accuracy": difference, "ridge_sgd_mse_ratio": ratio,
            "sgd_relative_training_objective_gap": stochastic["training_objective"] / ridge["training_objective"] - 1.0,
            "pass": ridge["holdout"]["accuracy"] >= 0.70 and difference >= -0.01 and ratio <= 1.01,
        }
    complete = len(observations) == 129 and not failures
    mathematical_pass = complete and all(gate["pass"] for gate in numeric) and all(gate["pass"] for gate in repeatability) and retention_gate
    speed_pass = all(
        measure in ratios and ratios[measure]["geometric_ratio"] <= 0.90 and ratios[measure]["bootstrap_95_percent"][1] < 1.0
        for measure in ("parent_wall_ns", "child_cpu_ns")
    )
    search = by_id["development-search"]
    one_time = {"development_search_parent_wall_s": search["parent_wall_ns"] / 1e9, "development_search_child_cpu_s": search["child_cpu_ns"] / 1e9}
    if ("sgd", 1) in grouped:
        one_time["search_plus_median_sgd_fit_parent_wall_s"] = one_time["development_search_parent_wall_s"] + float(np.median([entry["parent_wall_ns"] / 1e9 for _, entry in grouped[("sgd", 1)]]))
        one_time["search_plus_median_sgd_fit_child_cpu_s"] = one_time["development_search_child_cpu_s"] + float(np.median([entry["child_cpu_ns"] / 1e9 for _, entry in grouped[("sgd", 1)]]))
    result = {
        "schema": "snips.lexical64.qualification.v1", "harness_manifest_sha256": harness_sha,
        "selection_sha256": args.selected_sha256, "scheduled_trials": 129, "observed_successful_trials": len(observations),
        "failures": failures, "feature_matrix_sha256": feature_hashes,
        "summaries": summaries, "repeatability": repeatability, "numeric_gates": numeric,
        "retention_numeric_gate": retention_gate, "mathematical_qualification": mathematical_pass,
        "quality": quality, "ridge_sgd_paired_cost_ratios": ratios,
        "cold_cost_gate": speed_pass,
        "useful_head_cold_speed_qualified": bool(mathematical_pass and quality.get("pass", False) and speed_pass),
        "qualification_cpu_measure": "child_cpu_ns; parent/total CPU are separately reported, not substituted",
        "one_time_search_cost": one_time, "analysis_worker_elapsed": elapsed(started),
        "scope": "lexical frozen-feature reference only; no MiniLM/native Rust/production owner/PoUW/foundation-model qualification",
    }
    write_synced(args.out / "observation.json", json_bytes(result))
    print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
