"""Run the preregistered calibration candidates on fresh bounded data."""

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

sys.dont_write_bytecode = True
import numpy as np
from calibration import EventMaps, REFERENCE, fit_readout, grid_diagnostics

BASE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def csv_write(path, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def verify_freezes():
    own = json.loads((BASE / "SOURCE_FREEZE.json").read_text())
    for name, value in own["sha256"].items():
        if sha(BASE / name) != value:
            raise RuntimeError("Changed frozen source: " + name)
    cfg = json.loads((BASE / "PROTOCOL.json").read_text())
    if sha(BASE.parent / "SOURCE_FREEZE.json") != cfg["parent_source_freeze_sha256"]:
        raise RuntimeError("Parent source-freeze identity")
    parent = json.loads((BASE.parent / "SOURCE_FREEZE.json").read_text())
    for name, value in parent["sha256"].items():
        if sha(BASE.parent / name) != value:
            raise RuntimeError("Changed parent source: " + name)
    return cfg


def run(out):
    cfg = verify_freezes()
    out.mkdir()
    started, cpu = time.perf_counter(), time.process_time()
    dump(out / "STARTED.json", {"started_utc": datetime.now(timezone.utc).isoformat(), "source_freeze_sha256": sha(BASE / "SOURCE_FREEZE.json")})
    maps = EventMaps(cfg)
    train_bins = round(cfg["train_horizon"] * cfg["ticks_per_unit_time"] / cfg["event_interval_ticks"])
    max_bins = round(max(cfg["test_horizons"]) * cfg["ticks_per_unit_time"] / cfg["event_interval_ticks"])
    input_variance = REFERENCE.input_variance(cfg)
    kinds = sorted({model["feature"] for model in cfg["models"]})
    responses, matrices, transport_checks = {}, {}, []
    for horizon in cfg["test_horizons"]:
        bins = round(horizon * 2)
        for grid, patterns in cfg["grids"].items():
            for feature in kinds:
                matrix = maps.response(feature, grid, bins)
                responses[horizon, grid, feature] = matrix
                matrices[f"h{horizon}_{grid}_{feature}"] = matrix
            error = float(np.max(np.abs(responses[horizon, grid, "rot_terminal_transport"] - responses[horizon, grid, "rot_event_gcal"])))
            fixed = len(patterns) == 1
            if fixed and error > 3e-14:
                raise AssertionError(("fixed-grid transport identity", horizon, grid, error))
            transport_checks.append({"horizon": horizon, "grid": grid, "fixed_repeated_event_pattern": fixed, "terminal_vs_causal_response_max_difference": error})
    arrays, fitted, metric_rows, model_rows = {}, {}, [], []
    max_response_error, actual_fits = 0.0, 0
    for seed_index, seed in enumerate(cfg["seeds"]):
        inputs = []
        for stream, size in ((0, (cfg["train_examples"], train_bins)), (1, (cfg["test_examples"], max_bins))):
            rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([seed, stream])))
            codes = rng.integers(cfg["input_code_min"], cfg["input_code_max"] + 1, size=size, dtype=np.int16)
            arrays[f"seed_{seed}_{'train' if stream == 0 else 'test'}_codes"] = codes
            inputs.append(codes / cfg["input_scale"])
        train_inputs, max_test_inputs = inputs
        train_labels = train_inputs @ REFERENCE.target_weights(cfg, train_bins).T
        arrays[f"seed_{seed}_train_labels"] = train_labels
        readouts = {}
        for fit_name, plan in cfg["fits"].items():
            state = maps.fit_features(train_inputs, plan["feature"], plan["mode"])
            weights, bias, mean, scale = fit_readout(cfg, state, train_labels)
            readouts[fit_name] = weights, bias
            actual_fits += 1
            for name, value in (("weights", weights), ("bias", bias), ("mean", mean), ("scale", scale)):
                fitted[f"seed_{seed}_{fit_name}_{name}"] = value
            model_rows.append({"seed": seed, "fit": fit_name, "training_examples": len(train_inputs), "fits": 1, "train_horizon": cfg["train_horizon"], "training_mode": plan["mode"], **{target + "_readout_norm": float(np.linalg.norm(weights[:, i])) for i, target in enumerate(cfg["targets"])}})
        for horizon in cfg["test_horizons"]:
            bins = round(horizon * 2)
            current_inputs = max_test_inputs[:, :bins]
            target = REFERENCE.target_weights(cfg, bins)
            labels = current_inputs @ target.T
            arrays[f"seed_{seed}_h{horizon}_test_labels"] = labels
            target_variance = input_variance * np.sum(target ** 2, axis=1)
            for grid in cfg["grids"]:
                feature_states = {}
                for feature in kinds:
                    state = maps.features(current_inputs, feature, grid)
                    response = responses[horizon, grid, feature]
                    error = float(np.max(np.abs(state - current_inputs @ response.T)))
                    max_response_error = max(max_response_error, error)
                    if error > 3e-13:
                        raise AssertionError(("feature response identity", seed, horizon, grid, feature, error))
                    feature_states[feature] = state
                for model in cfg["models"]:
                    weights, bias = readouts[model["fit"]]
                    prediction = feature_states[model["feature"]] @ weights + bias
                    mse = np.mean((prediction - labels) ** 2, axis=0)
                    response = responses[horizon, grid, model["feature"]]
                    exact_mse = input_variance * np.sum((target.T - response.T @ weights) ** 2, axis=0) + bias ** 2
                    for index, target_name in enumerate(cfg["targets"]):
                        metric_rows.append({
                            "seed": seed, "horizon": horizon, "grid": grid,
                            "heldout_grid": grid in cfg["heldout_grids"], "heldout_horizon": horizon > cfg["train_horizon"],
                            "model": model["name"], "fit": model["fit"], "target": target_name,
                            "mse": float(mse[index]), "population_target_variance": float(target_variance[index]),
                            "nmse": float(mse[index] / target_variance[index]),
                            "conditional_population_nmse": float(exact_mse[index] / target_variance[index]),
                        })
        print(f"completed fresh seed {seed_index + 1}/{len(cfg['seeds'])}: {seed}", flush=True)
    costs = []
    for name, plan in cfg["fits"].items():
        if plan["feature"].startswith("history"):
            logical_steps = 0
        elif plan["mode"] == "single":
            logical_steps = cfg["train_examples"] * len(REFERENCE.schedule(cfg, cfg["single_train_grid"], train_bins))
        else:
            logical_steps = sum(len(REFERENCE.schedule(cfg, grid, train_bins)) * (cfg["train_examples"] // len(cfg["multi_train_grids"])) for grid in cfg["multi_train_grids"])
        costs.append({"fit": name, "samples_per_seed": cfg["train_examples"], "fits_per_seed": 1, "equivalent_uncomposed_microsteps_per_seed": logical_steps, "actual_hia_calls": 0})
    np.savez_compressed(out / "inputs_and_labels.npz", **arrays)
    np.savez_compressed(out / "frozen_readouts.npz", **fitted)
    np.savez_compressed(out / "response_operators.npz", **matrices)
    csv_write(out / "per_seed_metrics.csv", metric_rows)
    csv_write(out / "fit_ledger.csv", model_rows)
    dump(out / "grid_mechanism_diagnostics.json", grid_diagnostics(maps))
    dump(out / "transport_identity_checks.json", transport_checks)
    dump(out / "training_costs.json", costs)
    result = {
        "status": "complete", "completed_utc": datetime.now(timezone.utc).isoformat(),
        "execution": cfg["execution"], "actual_fits": actual_fits,
        "models": len(cfg["models"]), "seed_count": len(cfg["seeds"]), "metric_rows": len(metric_rows),
        "new_kernel_updates": 0, "native_calls": 0, "test_based_weight_selection": False,
        "examples_per_fit": cfg["train_examples"], "targets_per_fit": len(cfg["targets"]),
        "analytic_models_reuse_fit": "rot_single", "max_response_error": max_response_error,
        "wall_seconds": time.perf_counter() - started, "process_cpu_seconds": time.process_time() - cpu,
        "source_freeze_sha256": sha(BASE / "SOURCE_FREEZE.json"), "python": sys.version, "numpy": np.__version__, "platform": platform.platform(),
        "limitations": ["synthetic scalar inputs", "float64 host event-map composition", "calibrated event G changes the model input map", "canonical event grid uses a different scheduling policy", "equal sample and fit budgets are not equal native microstep costs", "heldout tasks are not general RSI evidence"],
    }
    dump(out / "RESULT.json", result)
    dump(out / "MANIFEST.json", {"sha256": {p.name: sha(p) for p in sorted(out.iterdir()) if p.is_file()}})
    print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="evidence_v1")
    args = parser.parse_args()
    out = (BASE / args.output).resolve()
    if out.parent != BASE or out.exists():
        raise SystemExit("A new direct child evidence directory is required.")
    try:
        run(out)
    except Exception:
        if out.exists():
            dump(out / "FAILED.json", {"traceback": traceback.format_exc()})
        raise
