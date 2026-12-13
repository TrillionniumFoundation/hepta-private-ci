"""Independent sparse-LU killed kernels and renewal verification of queue replay."""
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.signal import fftconvolve
from scipy.sparse import csc_matrix, eye
from scipy.sparse.linalg import splu

import study
from refinement import compact_grid


HERE = Path(__file__).resolve().parent


def killed_kernels(grid, dt):
    q = grid["q"]
    n, steps = len(grid["x"]), int(round(study.TIMES[-1] / dt))
    factor = splu(eye(n, format="csc") - dt * q.T.tocsc())
    p = np.zeros((n, 3))
    p[grid["indices"], np.arange(3)] = 1.
    rows = np.searchsorted(np.arange(1, 17) * .1 + 1e-12, grid["x"])
    projection = csc_matrix((np.ones(n), (rows, np.arange(n))), shape=(16, n))
    spatial = np.zeros((steps + 1, 16, 3))
    price = np.zeros((steps + 1, 2, 3))
    first_event = np.zeros((steps + 1, 3))
    spatial[0] = projection @ p
    price[0] = grid["channels"].T @ p
    kill_rate = -float(q[0, :].sum())
    cumulative = np.zeros(3)
    max_mass_error = 0.
    for j in range(1, steps + 1):
        p = factor.solve(p)
        first_event[j] = dt * kill_rate * p[0]
        cumulative += first_event[j]
        spatial[j] = projection @ p
        price[j] = grid["channels"].T @ p
        max_mass_error = max(max_mass_error, float(np.max(np.abs(spatial[j].sum(axis=0) + cumulative - 1))))
    return spatial, price, first_event, max_mass_error


def event_generations(first_event, weights, dt):
    steps = len(first_event) - 1
    delay = int(round(study.HOLD / dt))
    index = np.rint(study.TIMES / dt).astype(int)
    cycle = np.zeros(steps + 1)
    cycle[delay + 1:] = first_event[1:steps - delay + 1] @ weights
    generation = first_event[:, 1].copy()  # Common known initial state.
    total = np.zeros_like(generation)
    max_generations = 1 + (steps - 1) // (delay + 1)
    minimum_fft, truncation_bound = 0., float("inf")
    tails = []
    for k in range(1, max_generations + 1):
        total += generation
        tails.append(np.cumsum(generation)[index])
        truncation_bound = (max_generations - k) * float(generation.sum())
        if truncation_bound < 1e-14 or k == max_generations:
            break
        convolved = fftconvolve(generation, cycle)[:steps + 1]
        minimum_fft = min(minimum_fft, float(convolved.min()))
        convolved[:1 + k * (delay + 1)] = 0.  # Exact finite-delay support.
        generation = np.maximum(convolved, 0.)  # Only roundoff in the independent FFT path.
    tails = np.array(tails)
    count_mean = tails.sum(axis=0)
    count_second = (2 * np.arange(1, len(tails) + 1) - 1) @ tails
    count_variance = count_second - count_mean**2
    pmf = np.vstack((1 - tails[0], tails[:-1] - tails[1:], tails[-1])).T
    return total, {"generations_computed": len(tails), "maximum_feasible_generations": max_generations,
                   "remaining_expected_count_mass_bound": truncation_bound,
                   "minimum_fft_convolution_before_clip": minimum_fft,
                   "cycle_kernel_mass_by_horizon": float(cycle.sum()),
                   "mean_by_time": count_mean.tolist(), "variance_by_time": count_variance.tolist(),
                   "fano_by_time": (count_variance / count_mean).tolist(),
                   "pmf_by_time": pmf.tolist(), "pmf_minimum": float(pmf.min()),
                   "pmf_mass_error": float(np.max(np.abs(pmf.sum(axis=1) - 1)))}


def reconstruct(spatial, price_kernel, total_events, weights, dt, wall_prices):
    mixed_state = spatial @ weights
    mixed_price = price_kernel @ weights
    delay = int(round(study.HOLD / dt))
    age_steps = int(round(study.AGE_BIN / dt))
    joint, prices = [], []
    for horizon in study.TIMES:
        n = int(round(horizon / dt))
        available = n - delay
        active = spatial[n, :, 1].copy()
        price = price_kernel[n, :, 1].copy()
        if available > 0:
            release = total_events[1:available + 1]
            active += release @ mixed_state[:available][::-1]
            price += release @ mixed_price[:available][::-1]
        ref = []
        for b in range(10):
            lower = max(1, n - delay + b * age_steps + 1)
            upper = n - delay + (b + 1) * age_steps
            ref.append(float(total_events[lower:upper + 1].sum()) if upper >= lower else 0.)
        joint.append(np.r_[active, ref])
        prices.append(price + sum(ref) * wall_prices)
    return np.array(joint), np.array(prices)


def verify_case(bridge, cell, wall_prices, n, dt, archive, prefix, names):
    grid = compact_grid(bridge, n, 1.3, cell)
    spatial, price_kernel, first_event, kernel_mass_error = killed_kernels(grid, dt)
    rows = []
    for m, (name, weights) in enumerate(zip(names, archive["weights"])):
        total, stats = event_generations(first_event, weights, dt)
        joint, price = reconstruct(spatial, price_kernel, total, weights, dt, wall_prices)
        errors = {
            "event_sequence_max_error": float(np.max(np.abs(total[1:] - archive[prefix + "_exits"][:, m]))),
            "joint_category_max_error": float(np.max(np.abs(joint - archive[prefix + "_joint"][:, m]))),
            "price_max_error": float(np.max(np.abs(price - archive[prefix + "_price"][:, m]))),
            "count_mean_max_error": float(np.max(np.abs(np.array(stats["mean_by_time"]) - archive[prefix + "_count"][:, m]))),
            "reconstructed_mass_error": float(np.max(np.abs(joint.sum(axis=1) - 1))),
        }
        rows.append({"model": name, "errors": errors, "count_statistics": stats})
    first_counts = np.cumsum(first_event[:, 1])[np.rint(study.TIMES / dt).astype(int)]
    return {"n": n, "dt": dt, "kernel_probability_mass_error": kernel_mass_error, "models": rows,
            "killed_negative_control": {"all_reset_weights_have_identical_first_event_law": True,
                                        "first_event_count_by_time": first_counts.tolist(),
                                        "first_event_count_at_most_one": bool(first_counts.max() <= 1 + 1e-12),
                                        "regenerative_count_at_final_time": rows[0]["count_statistics"]["mean_by_time"][-1]}}


def main():
    started = time.perf_counter()
    study.OUTPUT.mkdir(parents=True, exist_ok=True)
    bridge, _, _, names, _ = study.inputs()
    cell, _ = bridge.smooth_contract(.6, premium=.08)
    wall_prices = bridge.prices(cell, 0.)
    original = np.load(study.OUTPUT / "transient_arrays.npz")
    revised = np.load(study.OUTPUT / "refinement_arrays.npz")
    cases = {
        "original_primary": verify_case(bridge, cell, wall_prices, 260, .0025, original, "primary", names),
        "refined_primary": verify_case(bridge, cell, wall_prices, 520, .000625, revised, "primary", names),
        "refined_reference": verify_case(bridge, cell, wall_prices, 1040, .0003125, revised, "reference", names),
    }
    all_rows = [row for case in cases.values() for row in case["models"]]
    errors = {key: max(row["errors"][key] for row in all_rows) for key in all_rows[0]["errors"]}
    minimum_fft = min(row["count_statistics"]["minimum_fft_convolution_before_clip"] for row in all_rows)
    maximum_truncation = max(row["count_statistics"]["remaining_expected_count_mass_bound"] for row in all_rows)
    checks = {"renewal_queue_agreement": max(errors.values()) < 1e-8,
              "kernel_mass": max(case["kernel_probability_mass_error"] for case in cases.values()) < 1e-9,
              "truncation": maximum_truncation < 1e-10,
              "fft_roundoff": minimum_fft >= -1e-10,
              "pmf_mass": max(row["count_statistics"]["pmf_mass_error"] for row in all_rows) < 1e-10,
              "pmf_nonnegative": min(row["count_statistics"]["pmf_minimum"] for row in all_rows) >= -1e-10,
              "first_event_is_not_regenerative_count": all(case["killed_negative_control"]["first_event_count_at_most_one"]
                                                            and case["killed_negative_control"]["regenerative_count_at_final_time"] > 1
                                                            for case in cases.values())}
    truth_fano = np.array(cases["refined_reference"]["models"][0]["count_statistics"]["fano_by_time"])
    predictions = []
    for row in cases["refined_primary"]["models"]:
        fano = np.array(row["count_statistics"]["fano_by_time"])
        predictions.append({"model": row["model"], "fano_by_time": fano.tolist(),
                            "absolute_fano_error_by_time": np.abs(fano - truth_fano).tolist()})
    baseline = predictions[1]["absolute_fano_error_by_time"]
    scientific = {row["model"]: all(row["absolute_fano_error_by_time"][i] < baseline[i] for i in [1, 2, 3])
                  for row in predictions[2:]}
    result = {"kind": "independent killed-kernel renewal reconstruction of full deterministic-delay transient",
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "input_sha256": {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in
                               [("study.py", HERE / "study.py"), ("refinement.py", HERE / "refinement.py"),
                                ("transient_arrays.npz", study.OUTPUT / "transient_arrays.npz"),
                                ("refinement_arrays.npz", study.OUTPUT / "refinement_arrays.npz")]},
              "times": study.TIMES.tolist(), "cases": cases, "maximum_errors": errors,
              "maximum_remaining_expected_count_mass_bound": maximum_truncation,
              "minimum_fft_before_clip": minimum_fft,
              "refined_reference_fano_by_time": truth_fano.tolist(),
              "refined_primary_fano_predictions": predictions,
              "fano_scientific_endpoints": scientific, "checks": {key: bool(val) for key, val in checks.items()},
              "all_checks_pass": bool(all(checks.values())), "elapsed_seconds": time.perf_counter() - started,
              "precision_note": "Truncation bound follows the finite nonnegative generation series; FFT roundoff is separately reported. These are discrete-model checks, not a continuum certificate."}
    (study.OUTPUT / "verification.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"all_checks_pass": result["all_checks_pass"], "maximum_errors": errors,
                      "fano_scientific_endpoints": scientific, "elapsed_seconds": result["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
