"""Predeclared refinement for the rare early-event count approximation error."""
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.sparse import diags

import study


HERE = Path(__file__).resolve().parent


def compact_grid(bridge, count, top, cell):
    dx = top / count
    x = dx * np.arange(1, count + 1)
    channels = np.array([bridge.prices(cell, float(z)) for z in x])
    force = x + .1 * channels[:, 0] + .6 * channels[:, 1]**2 / (channels[:, 1]**2 + .03**2)
    pe = (bridge.INPUT - force) * dx / bridge.DIFFUSION
    up = bridge.DIFFUSION / dx**2 * bridge.bernoulli_function(-pe)
    down = bridge.DIFFUSION / dx**2 * bridge.bernoulli_function(pe)
    up[-1] = 0.
    q = diags((down[1:], -up - down, up[:-1]), (-1, 0, 1), format="csc")
    indices = np.rint(bridge.SUPPORT / dx).astype(int) - 1
    if np.max(np.abs(x[indices] - bridge.SUPPORT)) > 1e-12:
        raise ArithmeticError("Reset support not aligned")
    return {"q": q, "x": x, "channels": channels, "indices": indices}


def main():
    started = time.perf_counter()
    study.OUTPUT.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((HERE / "REFINEMENT_MANIFEST.json").read_text())
    checksums = {"protocol_sha256": "REFINEMENT_PROTOCOL.md", "initial_results_sha256": "results.json",
                 "initial_script_sha256": "study.py"}
    for key, filename in checksums.items():
        if hashlib.sha256((HERE / filename).read_bytes()).hexdigest() != manifest[key]:
            raise ArithmeticError(f"Frozen first-stage artifact changed: {filename}")
    bridge, legacy, weights, names, source_manifest = study.inputs()
    cell, _ = bridge.smooth_contract(.6, premium=.08)
    wall_prices = bridge.prices(cell, 0.)
    original = bridge.make_grid(260, 1.3, cell)
    compact = compact_grid(bridge, 260, 1.3, cell)
    delta = compact["q"] - original["q"]
    builder_error = float(np.max(np.abs(delta.data))) if delta.nnz else 0.
    if builder_error != 0 or np.max(np.abs(compact["channels"] - original["channels"])) != 0:
        raise ArithmeticError("Compact builder differs from original formula")
    grids = {n: compact_grid(bridge, n, top, cell) for n, top in [(520, 1.3), (1040, 1.3), (1280, 1.6)]}
    runs = {}
    for n, dt in [(520, .00125), (520, .000625), (520, .0003125), (1040, .0003125), (1280, .0003125)]:
        runs[(n, dt)] = study.propagate(grids[n], weights, dt, legacy, wall_prices)
    coarse, primary, fine_time = [runs[(520, dt)] for dt in [.00125, .000625, .0003125]]
    reference, upper = runs[(1040, .0003125)], runs[(1280, .0003125)]
    approximations = {"time_coarse_to_medium": study.discrepancy(coarse, primary),
                      "time_medium_to_fine": study.discrepancy(primary, fine_time),
                      "space_520_to_1040_same_dt": study.discrepancy(fine_time, reference),
                      "upper_1_3_to_1_6_same_dx_dt": study.discrepancy(reference, upper)}
    predictions = study.prediction(primary, reference, names)
    baseline = predictions[1]
    scientific = {row["model"]: {
        "joint_tv_improves_at_3_6_12": all(row["joint_tv_by_time"][i] < baseline["joint_tv_by_time"][i] for i in [1, 2, 3]),
        "instantaneous_price_improves_at_3_6_12": all(row["price_l2_error_by_time"][i] < baseline["price_l2_error_by_time"][i] for i in [1, 2, 3]),
    } for row in predictions[2:]}
    checks = {
        "compact_builder_exact_match": builder_error == 0,
        "mass": max(run["record"]["mass_max_error"] for run in runs.values()) < 1e-9,
        "positivity": min(min(run["record"]["minimum_active_or_event_mass"], run["record"]["minimum_refractory_mass"]) for run in runs.values()) >= -1e-13,
        "projected_mass": max(run["record"]["projected_mass_max_error"] for run in runs.values()) < 1e-9,
        "time_tv": approximations["time_medium_to_fine"]["max_joint_tv"] < .01,
        "time_count": approximations["time_medium_to_fine"]["max_relative_count_difference"] < .01,
        "space_tv": approximations["space_520_to_1040_same_dt"]["max_joint_tv"] < .01,
        "space_count": approximations["space_520_to_1040_same_dt"]["max_relative_count_difference"] < .01,
        "upper_tv": approximations["upper_1_3_to_1_6_same_dx_dt"]["max_joint_tv"] < 1e-8,
    }
    np.savez_compressed(study.OUTPUT / "refinement_arrays.npz", weights=weights, names=np.array(names), times=study.TIMES,
                        primary_exits=primary["exits"], primary_joint=primary["joint"], primary_price=primary["price"],
                        primary_count=primary["count"], reference_exits=reference["exits"],
                        reference_joint=reference["joint"], reference_price=reference["price"], reference_count=reference["count"])
    result = {"kind": "predeclared refinement after preserved early-count numerical gate failures",
              "refinement_manifest": manifest, "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "times": study.TIMES.tolist(), "compact_builder_max_difference": builder_error,
              "mesh_records": [run["record"] for run in runs.values()], "approximation": approximations,
              "primary_predictions": predictions, "reset_only_same_fine_solver": study.prediction(reference, reference, names),
              "scientific_endpoints": scientific, "numerical_checks": {k: bool(v) for k, v in checks.items()},
              "all_numerical_checks_pass": bool(all(checks.values())),
              "arrays_sha256": hashlib.sha256((study.OUTPUT / "refinement_arrays.npz").read_bytes()).hexdigest(),
              "elapsed_seconds": time.perf_counter() - started}
    (study.OUTPUT / "refinement_results.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"all_numerical_checks_pass": result["all_numerical_checks_pass"], "checks": checks,
                      "scientific_endpoints": scientific, "elapsed_seconds": result["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
