"""Replay fixed learned reset laws through the prior conservative delay scheme."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
from scipy.linalg import solve_banded


HERE = Path(__file__).resolve().parent
BASE = HERE.parent
OUTPUT = Path(os.environ.get("HCSN_TRANSIENT_OUTPUT_DIR", str(HERE))).resolve()
TIMES = np.array([1., 3., 6., 12.])
HOLD = .05
AGE_BIN = .005
SPACE_BIN = .1
COMMON_TOP = 1.6


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def inputs():
    manifest = json.loads((HERE / "SOURCE_MANIFEST.json").read_text())
    for key, record in manifest.items():
        if key == "prior_transient":
            continue  # Provenance path; the identical archived snapshot is used.
        path = BASE / record["path"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]:
            raise ArithmeticError(f"Frozen dependency changed: {key}")
    bridge = load_module("frozen_reset_bridge", BASE / "hx_reset_bridge/study.py")
    legacy = load_module("legacy_transient", HERE / "legacy_source/transient.py")
    prior = json.loads((BASE / "hx_reset_bridge/results.json").read_text())
    weights = np.array([bridge.TRUTH, prior["oracle_rate_matched_control"]["weights"]]
                       + [row["weights"] for row in prior["fits"]])
    names = ["truth", "rate_matched_control"] + [f"learned_{row['seed']}" for row in prior["fits"]]
    return bridge, legacy, weights, names, manifest


def propagate(grid, weights, dt, legacy, wall_prices):
    q = grid["q"]
    n, n_models = len(grid["x"]), len(weights)
    steps = int(round(TIMES[-1] / dt))
    delay = int(round(HOLD / dt))
    if abs(delay * dt - HOLD) > 1e-12:
        raise ValueError("Hard refractory must have an integer step delay")
    up = np.r_[q.diagonal(1), 0.]
    down = np.r_[-float(q[0, :].sum()), q.diagonal(-1)]
    matrix = legacy.system(up, down, dt)
    reset = np.zeros((n, n_models))
    reset[grid["indices"]] = weights.T
    p = np.zeros_like(reset)
    p[grid["indices"][1]] = 1.  # Common known x=.40, independent of reset weights.
    exits = np.zeros((steps, n_models))
    waiting = np.zeros(n_models)
    cumulative = np.zeros(n_models)
    observation_indices = {int(round(t / dt)): i for i, t in enumerate(TIMES)}
    joint = np.zeros((len(TIMES), n_models, 26))
    price = np.zeros((len(TIMES), n_models, 2))
    count = np.zeros((len(TIMES), n_models))
    spatial_bins = np.ceil(grid["x"] / SPACE_BIN - 1e-10).astype(int) - 1
    max_error, minimum, min_waiting, max_top = 0., 1., 1., 0.
    started = time.perf_counter()
    for j in range(steps):
        p = solve_banded((1, 1), matrix, p, check_finite=False)
        event = dt * down[0] * p[0]
        exits[j] = event
        waiting += event
        cumulative += event
        if j >= delay:
            released = exits[j - delay]
            p += reset * released
            waiting -= released
        max_error = max(max_error, float(np.max(np.abs(p.sum(axis=0) + waiting - 1))))
        minimum = min(minimum, float(p.min()), float(event.min()))
        min_waiting = min(min_waiting, float(waiting.min()))
        max_top = max(max_top, float(p[-1].max()))
        index = j + 1
        if index in observation_indices:
            out = observation_indices[index]
            pending_indices = np.arange(max(1, index - delay + 1), index + 1)
            remaining = (pending_indices + delay - index) * dt
            age_bins = np.ceil(remaining / AGE_BIN - 1e-10).astype(int) - 1
            for m in range(n_models):
                active = np.bincount(spatial_bins, weights=p[:, m], minlength=16)
                refractory = np.bincount(age_bins, weights=exits[pending_indices - 1, m], minlength=10)
                joint[out, m] = np.r_[active, refractory]
            price[out] = p.T @ grid["channels"] + waiting[:, None] * wall_prices
            count[out] = cumulative
    record = {"n": n, "top": float(grid["x"][-1]), "dt": dt, "steps": steps,
              "mass_max_error": max_error, "minimum_active_or_event_mass": minimum,
              "minimum_refractory_mass": min_waiting, "maximum_top_node_mass": max_top,
              "projected_mass_max_error": float(np.max(np.abs(joint.sum(axis=2) - 1))),
              "elapsed_seconds": time.perf_counter() - started}
    return {"joint": joint, "price": price, "count": count, "exits": exits, "record": record}


def discrepancy(a, b):
    joint_tv = .5 * np.abs(a["joint"] - b["joint"]).sum(axis=2)
    relative_count = np.abs(a["count"] - b["count"]) / np.maximum(b["count"], 1e-12)
    return {"joint_tv_by_time_model": joint_tv.tolist(), "max_joint_tv": float(joint_tv.max()),
            "relative_count_difference_by_time_model": relative_count.tolist(),
            "max_relative_count_difference": float(relative_count.max()),
            "price_l2_difference_by_time_model": np.linalg.norm(a["price"] - b["price"], axis=2).tolist()}


def prediction(run, truth, names):
    rows = []
    for j, name in enumerate(names):
        rows.append({"model": name,
                     "joint_tv_by_time": (.5 * np.abs(run["joint"][:, j] - truth["joint"][:, 0]).sum(axis=1)).tolist(),
                     "price_l2_error_by_time": np.linalg.norm(run["price"][:, j] - truth["price"][:, 0], axis=1).tolist(),
                     "count_absolute_error_by_time": np.abs(run["count"][:, j] - truth["count"][:, 0]).tolist(),
                     "expected_event_count_by_time": run["count"][:, j].tolist(),
                     "instantaneous_prices_by_time": run["price"][:, j].tolist()})
    return rows


def main():
    started = time.perf_counter()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    bridge, legacy, weights, names, manifest = inputs()
    cell, _ = bridge.smooth_contract(.6, premium=.08)
    wall_prices = bridge.prices(cell, 0.)
    grids = {n: bridge.make_grid(n, top, cell) for n, top in [(260, 1.3), (520, 1.3), (640, 1.6)]}
    runs = {}
    for n, dt in [(260, .005), (260, .0025), (260, .00125), (520, .00125), (640, .00125)]:
        runs[(n, dt)] = propagate(grids[n], weights, dt, legacy, wall_prices)
    coarse, primary, fine_time = [runs[(260, dt)] for dt in [.005, .0025, .00125]]
    reference, upper = runs[(520, .00125)], runs[(640, .00125)]
    approximations = {"time_coarse_to_medium": discrepancy(coarse, primary),
                      "time_medium_to_fine": discrepancy(primary, fine_time),
                      "space_260_to_520_same_dt": discrepancy(fine_time, reference),
                      "upper_1_3_to_1_6_same_dx_dt": discrepancy(reference, upper)}
    comparisons = prediction(primary, reference, names)
    reset_only = prediction(reference, reference, names)
    baseline = comparisons[1]
    scientific = {}
    for row in comparisons[2:]:
        scientific[row["model"]] = {
            "joint_tv_improves_at_3_6_12": all(row["joint_tv_by_time"][i] < baseline["joint_tv_by_time"][i] for i in [1, 2, 3]),
            "instantaneous_price_improves_at_3_6_12": all(row["price_l2_error_by_time"][i] < baseline["price_l2_error_by_time"][i] for i in [1, 2, 3]),
        }
    checks = {
        "mass": max(run["record"]["mass_max_error"] for run in runs.values()) < 1e-9,
        "positivity": min(min(run["record"]["minimum_active_or_event_mass"], run["record"]["minimum_refractory_mass"]) for run in runs.values()) >= -1e-13,
        "projected_mass": max(run["record"]["projected_mass_max_error"] for run in runs.values()) < 1e-9,
        "time_tv": approximations["time_medium_to_fine"]["max_joint_tv"] < .01,
        "time_count": approximations["time_medium_to_fine"]["max_relative_count_difference"] < .01,
        "space_tv": approximations["space_260_to_520_same_dt"]["max_joint_tv"] < .01,
        "space_count": approximations["space_260_to_520_same_dt"]["max_relative_count_difference"] < .01,
        "upper_tv": approximations["upper_1_3_to_1_6_same_dx_dt"]["max_joint_tv"] < 1e-8,
        "more_than_one_expected_event": float(reference["count"][-1, 0]) > 1,
    }
    archive = {"weights": weights, "names": np.array(names), "times": TIMES,
               "primary_exits": primary["exits"], "primary_joint": primary["joint"],
               "primary_price": primary["price"], "primary_count": primary["count"],
               "reference_exits": reference["exits"], "reference_joint": reference["joint"],
               "reference_price": reference["price"], "reference_count": reference["count"]}
    np.savez_compressed(OUTPUT / "transient_arrays.npz", **archive)
    result = {"kind": "synthetic replay of frozen learned reset weights through full regenerative transient",
              "source_manifest": manifest, "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "initial_state": {"active_margin": .4, "refractory_mass": 0., "same_for_all_models": True},
              "times": TIMES.tolist(), "models": [{"name": name, "weights": row.tolist()} for name, row in zip(names, weights)],
              "mesh_records": [run["record"] for run in runs.values()], "approximation": approximations,
              "primary_predictions": comparisons, "reset_only_same_fine_solver": reset_only,
              "scientific_endpoints": scientific, "numerical_checks": {k: bool(v) for k, v in checks.items()},
              "all_numerical_checks_pass": bool(all(checks.values())),
              "arrays_sha256": hashlib.sha256((OUTPUT / "transient_arrays.npz").read_bytes()).hexdigest(),
              "elapsed_seconds": time.perf_counter() - started,
              "limitations": ["Finite spatial grid and implicit Euler event-time bins; not an exact continuous diffusion solution.",
                              "Hard refractory is a deterministic delay, without an Erlang hazard approximation.",
                              "No new weights fitted, no biological data, no training-speed or architecture-superiority claim."]}
    (OUTPUT / "results.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"all_numerical_checks_pass": result["all_numerical_checks_pass"],
                      "scientific_endpoints": scientific, "elapsed_seconds": result["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
