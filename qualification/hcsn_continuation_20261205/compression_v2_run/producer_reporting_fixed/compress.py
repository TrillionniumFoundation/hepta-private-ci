"""Deterministic positive nullspace reduction; independent certification is separate."""
from decimal import Context, Decimal, ROUND_FLOOR
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import time
import warnings

import numpy as np
import scipy
from scipy.linalg import svd


HERE = Path(__file__).resolve().parent
ANCHORS = np.array([-40., -31., -22., -13., -4., 0., 9., 18., 27.])
INPUT_SHA = "36192439c6d11a3162274350f906371d472e80d579c66b59bca46a01422b7fb0"
LOW = Context(prec=80, rounding=ROUND_FLOOR, Emin=-999999, Emax=999999)


def positive_step(eta, indices, direction):
    positive = np.flatnonzero(direction > 0)
    if len(positive) == 0 or not np.any(direction < 0):
        raise ArithmeticError("Numerical null direction does not have both signs")
    bounds = [LOW.divide(Decimal.from_float(float(eta[indices[j]])),
                         Decimal.from_float(float(direction[j]))) for j in positive]
    selected = min(range(len(bounds)), key=lambda j: bounds[j])
    pivot, alpha_decimal = int(positive[selected]), bounds[selected]
    alpha = float(alpha_decimal)
    if Decimal.from_float(alpha) > alpha_decimal:
        alpha = float(np.nextafter(alpha, 0.))
    if not np.isfinite(alpha) or alpha <= 0 or Decimal.from_float(alpha) > alpha_decimal:
        raise ArithmeticError("Failed to form a positive downward-rounded step")
    updated = eta[indices]-alpha*direction
    if not np.isfinite(updated).all() or np.any(updated < 0):
        raise ArithmeticError("Non-pivot weight became negative or nonfinite; no clipping")
    removed_residual = float(updated[pivot])
    # This single declared roundoff adjustment is logged; it is not exact moment preservation.
    updated[pivot] = 0.
    return updated, pivot, alpha, removed_residual


def main():
    started = time.perf_counter()
    if (HERE/"arrays.npz").exists() or (HERE/"results.json").exists():
        raise FileExistsError("Scientific output exists; no overwrite or silent retry")
    seal = json.loads((HERE/"SOURCE_SEAL.json").read_text())
    for relative, expected in seal["sha256"].items():
        if hashlib.sha256((HERE/relative).read_bytes()).hexdigest() != expected:
            raise ArithmeticError("Frozen source mismatch: "+relative)
    source = HERE.parent/"normalized_flux"/"arrays.npz"
    if hashlib.sha256(source.read_bytes()).hexdigest() != INPUT_SHA:
        raise ArithmeticError("Original kernel identity mismatch")
    with np.load(source, allow_pickle=False) as raw:
        original = {key: raw["fine_"+key].copy() for key in ["log_weights", "slopes", "features"]}
    q, features = original["slopes"][1:], original["features"][1:]
    if len(q) != 256 or np.any(q <= 0) or np.any(q > 1):
        raise ArithmeticError("Wrong positive active support")
    if np.any(features < 0) or np.any(features > 1):
        raise ArithmeticError("Feature bounds fail")
    if not (original["slopes"][0] == 0 and np.array_equal(original["features"][0], [1., 0., 0.])):
        raise ArithmeticError("Wrong fixed refractory atom")
    rows = []
    for u in ANCHORS:
        logits = original["log_weights"][1:]-u*q
        weight = np.exp(logits-logits.max())
        for f in [np.ones_like(q), features[:, 1], features[:, 2]]:
            for k in [0, 1]:
                contribution = weight*f*(q if k else 1.)
                if contribution.sum() <= 0:
                    raise ArithmeticError("Zero normalized moment")
                rows.append(contribution/contribution.sum())
    matrix = np.array(rows)
    spec = importlib.util.spec_from_file_location("frozen_flux_v2", HERE.parent/"normalized_flux"/"flux_operator.py")
    flux = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(flux)
    eta = np.ones(256)
    histories, subsets, directions, pivots, scales, removals, null_residuals = [eta.copy()], [], [], [], [], [], []
    moment_baseline = matrix@eta
    singular_values, moment_residuals = [], [matrix@eta-moment_baseline]
    arrays = {"anchors": ANCHORS, "normalized_moments": matrix, "moment_baseline": moment_baseline}
    arrays.update({"original_"+k: v for k, v in original.items()})
    report = {"environment": {"python": platform.python_version(), "numpy": np.__version__,
                              "scipy": scipy.__version__, "device": "cpu", "dtype": "float64"},
              "input_sha256": INPUT_SHA, "source_seal": seal, "training_steps": 0,
              "algorithm": "positive elimination on first 55 live columns using full gesvd null vector",
              "construction_gates": {}, "exceptions": [], "timing": [],
              "interval_certificate": "pending unchanged independent frozen verifier",
              "finite_kernel_only": True}
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        reduction_started = time.perf_counter()
        try:
            for _ in range(202):
                live = np.flatnonzero(eta > 0)
                if len(live) <= 54:
                    break
                indices = live[:55]
                block = matrix[:, indices]
                report["last_attempt"] = {"iteration": len(pivots), "stage": "svd",
                                          "subset_indices": indices.tolist()}
                _, spectrum, vh = svd(block, full_matrices=True, check_finite=True, lapack_driver="gesvd")
                if vh.shape != (55, 55):
                    raise ArithmeticError("Expected a full 55-dimensional right orthogonal factor")
                direction = vh[-1].copy()
                if direction[np.argmax(abs(direction))] < 0:
                    direction = -direction
                report["last_attempt"].update({"stage": "positive_step", "singular_values": spectrum.tolist(),
                                               "direction": direction.tolist(),
                                               "null_residual": (block@direction).tolist()})
                updated, pivot, alpha, removed = positive_step(eta, indices, direction)
                subsets.append(indices)
                directions.append(direction)
                pivots.append(int(indices[pivot]))
                scales.append(alpha)
                removals.append(removed)
                null_residuals.append(block@direction)
                singular_values.append(spectrum)
                eta[indices] = updated
                histories.append(eta.copy())
                moment_residuals.append(matrix@eta-moment_baseline)
                report["last_attempt"]["stage"] = "complete"
            selected = np.flatnonzero(eta > 0)
            positivity = bool(np.all(np.isfinite(eta)) and np.all(eta >= 0))
            report["construction_gates"] = {"nonnegative_finite_eta": positivity,
                                             "at_most54_active_atoms": len(selected) <= 54,
                                             "at_least_one_active_atom": len(selected) > 0}
            if not all(report["construction_gates"].values()):
                raise ArithmeticError("Positive support reduction did not meet fixed construction contract")
            compressed = {"log_weights": np.r_[original["log_weights"][0],
                                               original["log_weights"][1:][selected]+np.log(eta[selected])],
                          "slopes": np.r_[original["slopes"][0], q[selected]],
                          "features": np.vstack([original["features"][0], features[selected]])}
            report["construction_gates"]["finite_tables"] = all(np.isfinite(v).all() for v in compressed.values())
            if not report["construction_gates"]["finite_tables"]:
                raise ArithmeticError("Compressed binary64 parameter table is not finite")
            arrays["selected_original_indices"] = np.r_[0, selected+1]
            arrays.update({"compressed_"+k: v for k, v in compressed.items()})
            report["total_atoms"] = len(compressed["slopes"])
            report["reduction_seconds"] = time.perf_counter()-reduction_started
            grid = np.linspace(-40., 27., 6701)
            arrays["float_diagnostic_grid"] = grid
            values, derivatives = [], []
            for name, kernel in [("original", original), ("compressed", compressed)]:
                value, derivative = flux.numpy_forward(kernel, grid)
                arrays[name+"_diagnostic_value"] = value
                arrays[name+"_diagnostic_derivative"] = derivative
                values.append(value)
                derivatives.append(derivative)
            report["float_node_maximum_value_difference"] = float(np.max(abs(values[0]-values[1])))
            report["float_node_maximum_derivative_difference"] = float(np.max(abs(derivatives[0]-derivatives[1])))
            for batch in [1, 4096]:
                u = np.array([0.]) if batch == 1 else np.linspace(-40., 27., batch)
                kernels = [original, compressed]
                for kernel in kernels:
                    for _ in range(3):
                        flux.numpy_forward(kernel, u)
                timings, checksums = np.zeros((20, 2)), np.zeros((20, 2))
                for repeat in range(20):
                    for index in ([0, 1] if repeat % 2 == 0 else [1, 0]):
                        begin = time.perf_counter()
                        value, derivative = flux.numpy_forward(kernels[index], u)
                        timings[repeat, index] = time.perf_counter()-begin
                        checksums[repeat, index] = float(value.sum()+derivative.sum())
                arrays[f"batch{batch}_times_original_compressed"] = timings
                arrays[f"batch{batch}_checksums"] = checksums
                ratios = timings[:, 0]/timings[:, 1]
                report["timing"].append({"batch": batch,
                    "median_seconds_original_compressed": np.median(timings, axis=0).tolist(),
                    "min_seconds_original_compressed": timings.min(axis=0).tolist(),
                    "max_seconds_original_compressed": timings.max(axis=0).tolist(),
                    "paired_original_over_compressed_median": float(np.median(ratios)),
                    "paired_ratio_range": [float(ratios.min()), float(ratios.max())]})
        except Exception as exc:
            report["exceptions"].append({"type": type(exc).__name__, "message": str(exc)})
    arrays.update({"eta": eta, "eta_history": np.array(histories), "subset_history": np.array(subsets),
                   "direction_history": np.array(directions), "pivot_history": np.array(pivots),
                   "step_history": np.array(scales), "removed_roundoff_mass": np.array(removals),
                   "null_residual_history": np.array(null_residuals),
                   "singular_value_history": np.array(singular_values),
                   "moment_residual_history": np.array(moment_residuals)})
    np.savez_compressed(HERE/"arrays.npz", **arrays)
    payload = (HERE/"arrays.npz").read_bytes()
    report.update({"arrays_bytes": len(payload), "arrays_sha256": hashlib.sha256(payload).hexdigest(),
                   "warnings": [str(w.message) for w in caught], "elimination_steps": len(pivots),
                   "eta_maximum": float(eta.max()),
                   "moment_maximum_absolute_residual": float(np.max(abs(matrix@eta-moment_baseline))),
                   "unit_row_normalization_error": float(np.max(abs(moment_baseline-1))),
                   "maximum_null_direction_residual": float(np.max(np.abs(np.asarray(null_residuals)))) if null_residuals else None,
                   "maximum_removed_roundoff_weight": max(removals) if removals else None,
                   "sum_removed_roundoff_weights": float(sum(removals)),
                   "all_construction_gates_pass": bool(report["construction_gates"]
                       and all(report["construction_gates"].values()) and not report["exceptions"]),
                   "main_seconds_before_results_json": time.perf_counter()-started})
    (HERE/"results.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k: report.get(k) for k in ["all_construction_gates_pass", "total_atoms",
                     "elimination_steps", "exceptions", "float_node_maximum_value_difference",
                     "float_node_maximum_derivative_difference", "main_seconds_before_results_json"]}), flush=True)


if __name__ == "__main__":
    main()
