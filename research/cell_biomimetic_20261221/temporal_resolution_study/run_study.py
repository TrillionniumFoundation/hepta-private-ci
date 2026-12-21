"""Run the frozen host-only matched-q study; refuses to replace an existing run."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback

import numpy as np

from mechanics import (
    conditional_observability, features, input_variance, native_probe, population_diagnostics,
    response_matrix, rounding_bound, schedule, target_weights,
)

BASE = Path(__file__).resolve().parent


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def write_csv(path, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fit_readout(cfg, state, labels):
    mean, scale = state.mean(axis=0), state.std(axis=0)
    scale = np.where(scale > 1e-12, scale, 1.0)
    standardized = (state - mean) / scale
    label_mean = labels.mean(axis=0)
    normal = standardized.T @ standardized / len(state)
    normal += cfg["ridge_mean_loss_alpha"] * np.eye(8)
    weights = np.linalg.solve(normal, standardized.T @ (labels - label_mean) / len(state))
    raw_weights = weights / scale[:, None]
    return raw_weights, label_mean - mean @ raw_weights, mean, scale


def run(cfg, output):
    wall_start, cpu_start = time.perf_counter(), time.process_time()
    freeze = json.loads((BASE / "SOURCE_FREEZE.json").read_text())
    for name, expected in freeze["sha256"].items():
        if digest(BASE / name) != expected:
            raise RuntimeError(f"Frozen source changed: {name}")
    output.mkdir()
    write_json(output / "STARTED.json", {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "source_freeze_sha256": digest(BASE / "SOURCE_FREEZE.json"),
        "execution_class": cfg["execution_class"],
    })
    arrays, models, operators, diagnostics, rows, drift_rows = {}, {}, {}, [], [], []
    train_bins = round(cfg["train_horizon"] * cfg["ticks_per_unit_time"] / cfg["event_interval_ticks"])
    max_bins = round(max(cfg["test_horizons"]) * cfg["ticks_per_unit_time"] / cfg["event_interval_ticks"])
    input_var = input_variance(cfg)
    max_response_error, max_drift_excess = 0.0, 0.0
    profile_cache = {}
    for horizon in cfg["test_horizons"]:
        bins = round(horizon * cfg["ticks_per_unit_time"] / cfg["event_interval_ticks"])
        targets = target_weights(cfg, bins)
        for grid in cfg["grids"]:
            for arm in cfg["arms"]:
                matrix = response_matrix(cfg, arm, grid, bins)
                info = population_diagnostics(cfg, matrix, targets)
                key = f"h{horizon}_{grid}_{arm}"
                operators[key] = matrix
                profile_cache[(horizon, grid, arm)] = (matrix, targets)
                diagnostics.append({
                    "horizon": horizon, "grid": grid, "arm": arm,
                    "steps": len(schedule(cfg, grid, bins)),
                    "ideal_q24_state_bound": 0.0 if arm.startswith("history") else rounding_bound(cfg, grid, bins),
                    **info,
                })
    for seed_index, seed in enumerate(cfg["seeds"]):
        codes = []
        for stream, size in ((0, (cfg["train_examples"], train_bins)), (1, (cfg["test_examples"], max_bins))):
            rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([seed, stream])))
            codes.append(rng.integers(cfg["input_code_min"], cfg["input_code_max"] + 1, size=size, dtype=np.int16))
        train_codes, test_codes = codes
        arrays[f"seed_{seed}_train_input_codes"] = train_codes
        arrays[f"seed_{seed}_test_input_codes"] = test_codes
        train_input, test_input = train_codes / cfg["input_scale"], test_codes / cfg["input_scale"]
        train_labels = train_input @ target_weights(cfg, train_bins).T
        arrays[f"seed_{seed}_train_labels"] = train_labels
        if seed_index == cfg["native_probe"]["seed_index"]:
            probe = native_probe(cfg, test_codes[cfg["native_probe"]["test_example_index"]])
            probe["seed"] = seed
            probe["test_example_index"] = cfg["native_probe"]["test_example_index"]
            probe["abi"] = "hepta.hia.temporal-be-q24.v1"
            write_json(output / "native_probe_inputs_and_integer_oracle.json", probe)
        readouts = {}
        for arm in cfg["arms"]:
            train_state = features(cfg, train_input, arm, cfg["train_grid"])
            weights, bias, mean, scale = fit_readout(cfg, train_state, train_labels)
            readouts[arm] = weights, bias
            for name, value in (("weights", weights), ("bias", bias), ("mean", mean), ("scale", scale)):
                models[f"seed_{seed}_{arm}_{name}"] = value
        for horizon in cfg["test_horizons"]:
            bins = round(horizon * cfg["ticks_per_unit_time"] / cfg["event_interval_ticks"])
            inputs = test_input[:, :bins]
            target = target_weights(cfg, bins)
            labels = inputs @ target.T
            arrays[f"seed_{seed}_h{horizon}_test_labels"] = labels
            variance = input_var * np.sum(target * target, axis=1)
            for grid in cfg["grids"]:
                for arm in cfg["arms"]:
                    weights, bias = readouts[arm]
                    state = features(cfg, inputs, arm, grid)
                    rounded = features(cfg, inputs, arm, grid, rounded=True)
                    matrix = profile_cache[(horizon, grid, arm)][0]
                    response_error = float(np.max(np.abs(state - inputs @ matrix.T)))
                    max_response_error = max(max_response_error, response_error)
                    if response_error > 3e-13:
                        raise AssertionError(("input response discrepancy", seed, horizon, grid, arm, response_error))
                    bound = 0.0 if arm.startswith("history") else rounding_bound(cfg, grid, bins)
                    state_drift = float(np.max(np.linalg.norm(rounded - state, axis=1)))
                    excess = state_drift - bound
                    max_drift_excess = max(max_drift_excess, excess)
                    if excess > 1e-12:
                        raise AssertionError(("Q24 drift comparison failed", seed, horizon, grid, arm, excess))
                    pred = state @ weights + bias
                    pred_rounded = rounded @ weights + bias
                    delta = np.max(np.abs(pred_rounded - pred), axis=0)
                    pred_bound = np.linalg.norm(weights, axis=0) * bound
                    if np.max(delta - pred_bound) > 1e-10:
                        raise AssertionError(("readout drift comparison failed", seed, horizon, grid, arm))
                    drift_rows.append({
                        "seed": seed, "horizon": horizon, "grid": grid, "arm": arm,
                        "max_state_l2_drift": state_drift, "ideal_state_bound": bound,
                        **{f"{task}_max_prediction_drift": float(delta[j]) for j, task in enumerate(cfg["targets"])},
                        **{f"{task}_ideal_prediction_bound": float(pred_bound[j]) for j, task in enumerate(cfg["targets"])},
                        **{f"{task}_readout_l2_norm": float(np.linalg.norm(weights[:, j])) for j, task in enumerate(cfg["targets"])},
                    })
                    for precision, prediction in zip(cfg["precision_modes"], (pred, pred_rounded)):
                        mse = np.mean((prediction - labels) ** 2, axis=0)
                        for j, task in enumerate(cfg["targets"]):
                            rows.append({
                                "seed": seed, "horizon": horizon, "grid": grid, "arm": arm,
                                "precision": precision, "target": task, "mse": float(mse[j]),
                                "population_target_variance": float(variance[j]),
                                "nmse": float(mse[j] / variance[j]),
                            })
        print(f"completed seed {seed_index + 1}/{len(cfg['seeds'])}: {seed}", flush=True)
    np.savez_compressed(output / "inputs_and_labels.npz", **arrays)
    np.savez_compressed(output / "frozen_readouts.npz", **models)
    np.savez_compressed(output / "linear_input_response_operators.npz", **operators)
    write_json(output / "population_diagnostics.json", diagnostics)
    write_json(output / "conditional_observability.json", conditional_observability(cfg))
    write_csv(output / "per_seed_metrics.csv", rows)
    write_csv(output / "quantization_drift.csv", drift_rows)
    temporal_arms = sum(not arm.startswith("history") for arm in cfg["arms"])
    test_steps = sum(len(schedule(cfg, grid, round(h * 2))) for h in cfg["test_horizons"] for grid in cfg["grids"])
    result = {
        "status": "complete", "completed_utc": datetime.now(timezone.utc).isoformat(),
        "execution_class": cfg["execution_class"], "native_calls": 0,
        "kernel_parameter_updates": 0, "readout_fits": len(cfg["seeds"]) * len(cfg["arms"]),
        "test_metric_rows": len(rows), "quantization_profile_rows": len(drift_rows),
        "host_temporal_state_updates_training": len(cfg["seeds"]) * temporal_arms * cfg["train_examples"] * train_bins,
        "host_temporal_state_updates_testing": len(cfg["seeds"]) * temporal_arms * cfg["test_examples"] * test_steps * 2,
        "max_float_recurrence_vs_response_matrix_error": max_response_error,
        "max_q24_drift_excess_over_ideal_bound": max_drift_excess,
        "wall_seconds": time.perf_counter() - wall_start,
        "process_cpu_seconds": time.process_time() - cpu_start,
        "python": sys.version, "numpy": np.__version__, "platform": platform.platform(),
        "source_freeze_sha256": digest(BASE / "SOURCE_FREEZE.json"),
        "limitations": ["no HIA execution", "no runtime integration", "synthetic scalar input", "fixed readout only", "Q24 shadow uses binary64 coefficients", "finite seeded outcomes do not prove generalization"],
    }
    write_json(output / "RESULT.json", result)
    write_json(output / "ARTIFACT_MANIFEST.json", {
        "sha256": {p.name: digest(p) for p in sorted(output.iterdir()) if p.is_file()},
    })
    print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="evidence_v1")
    args = parser.parse_args()
    directory = (BASE / args.output).resolve()
    if directory.parent != BASE or directory.exists():
        raise SystemExit("Choose a new immediate child directory; existing evidence is never overwritten.")
    protocol = json.loads((BASE / "PROTOCOL.json").read_text())
    try:
        run(protocol, directory)
    except Exception:
        if directory.exists():
            write_json(directory / "FAILED.json", {"traceback": traceback.format_exc()})
        raise
