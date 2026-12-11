"""Fit frozen-feature heads with an explicit raw coefficient norm budget.

Read access is restricted to three named pre-existing train/validation files.
This program has no holdout generation, holdout loading, or encoder training.
The finite cap is selected globally over every arm, seed, and validation view.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import time

import numpy as np


HERE = Path(__file__).resolve().parent
DEFAULT_INPUT = HERE.parent / "hcsn_snapshot/qualification/hcsn_rollover_audit_20261206/robustness_results"
INPUT_NAMES = ("fit_arrays.npz", "candidates.npz", "FIT.json")
SEEDS = (860201, 860203, 860209, 860213, 860221, 860239)
ARMS = ("hcsn", "financial_polynomial", "generic_financial", "generic_polynomial",
        "affine_financial", "affine_polynomial", "quadratic_financial", "quadratic_polynomial", "tanh")
CONDITIONS = ("id", "amplitude", "timing", "distractor", "half_step", "quarter_step")
CAPS = (10.0, 100.0, 1000.0, 10000.0, None)
CAP_LABELS = ("10", "100", "1000", "10000", "unconstrained")
THREAD_VARS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def protocol(input_dir, output):
    output.mkdir(parents=True, exist_ok=False)
    p = {
        "name": "Raw-feature norm budget repair of frozen HCSN comparison heads",
        "version": 1,
        "created_at_utc": utc_now(),
        "source_sha256": {"fit_raw_norm.py": digest(Path(__file__))},
        "input_sha256": {name: digest(input_dir / name) for name in INPUT_NAMES},
        "model_seeds": SEEDS, "arms": ARMS, "conditions": CONDITIONS,
        "train_latent_examples": 256, "validation_latent_examples": 128,
        "views_per_example": 6, "views_are_independent_labels": False,
        "feature_count": 24,
        "finite_caps": list(CAPS[:-1]), "uncapped_diagnostic_included": True,
        "uncapped_diagnostic_eligible_for_selection": False,
        "training_objective": "min mean((X_raw @ a + b - y)^2) subject to ||a||_2 <= B; all six training views equally weighted",
        "intercept": "Unpenalized; fitted by training-only centering",
        "solver": "FP64 SVD of centered raw features; nonnegative secular multiplier solved by monotone bisection, not reverse-mode differentiation",
        "rank_tolerance": "eps64 * max(n,d) * largest singular value for unconstrained minimum-norm solution",
        "serialization": "FP32 center, unit scale, raw coefficients and centered intercept; radial shrink after cast if FP64-readback norm exceeds finite B",
        "prediction_arithmetic": "FP32 ((features-center)/ones) @ weights[:-1] + weights[-1]",
        "selection": "One finite cap minimizes maximum validation NMSE over all 9 arms, 6 model seeds, and 6 conditions; absolute ties within 1e-12 choose smaller cap",
        "hcsn_specific_optimum_claimed": False,
        "nmse_denominator": "per-condition mean squared validation target (zero-predictor MSE)",
        "retention": "Every cap, arm, seed, training fit and validation prediction is retained",
        "sensitivity_scope": "For the mathematical serialized affine head, |delta prediction| <= ||a32||_2 * ||delta raw features||_2 <= B * ||delta raw features||_2. FP32 operation error is additional. No distribution-wide physical feature error is assumed.",
        "fixed_encoder": True, "hidden_optimizer_steps": 0,
        "holdout_access_by_this_program": False,
        "input_access_allowlist": INPUT_NAMES,
    }
    write(output / "PROTOCOL.json", p)
    write(output / "PROTOCOL_SEAL.json", {
        "sha256": {"PROTOCOL.json": digest(output / "PROTOCOL.json")},
        "created_at_utc": utc_now(), "fit_started": False, "evaluation_accessed": False,
    })
    print(json.dumps({"phase": "sealed_before_fit", "protocol_sha256": digest(output / "PROTOCOL.json")}))


def decomposition(x, y):
    mean_x = x.mean(axis=0)
    mean_y = float(y.mean())
    xc = x - mean_x
    yc = y - mean_y
    root_n = np.sqrt(len(x))
    u, s, vt = np.linalg.svd(xc / root_n, full_matrices=False)
    target_coordinates = u.T @ (yc / root_n)
    tol = np.finfo(np.float64).eps * max(x.shape) * s[0] if s.size else 0.0
    good = s > tol
    a0 = vt[good].T @ (target_coordinates[good] / s[good])
    return mean_x, mean_y, xc, yc, s, vt, target_coordinates, good, a0


def solve_budget(parts, budget):
    mean_x, mean_y, xc, yc, s, vt, coordinates, good, a0 = parts
    c = s * coordinates
    iterations = 0
    if budget is None or np.linalg.norm(a0) <= budget:
        a, lam = a0, 0.0
    else:
        def candidate(value):
            return vt.T @ (c / (s * s + value))
        # ||(G+lambda I)^-1 h|| <= ||h||/lambda brackets the root.
        hi = max(float(np.linalg.norm(c) / budget), np.finfo(float).tiny)
        while np.linalg.norm(candidate(hi)) > budget:
            hi *= 2.0
        lo = 0.0
        for iterations in range(1, 161):
            mid = 0.5 * (lo + hi)
            if np.linalg.norm(candidate(mid)) > budget:
                lo = mid
            else:
                hi = mid
            if hi - lo <= 2e-14 * hi:
                break
        lam, a = hi, candidate(hi)
    gradient = xc.T @ (xc @ a - yc) / len(xc)
    stationarity = gradient + lam * a
    normalizer = max(float(np.linalg.norm(xc.T @ yc / len(xc))), np.finfo(float).tiny)
    kkt_relative = float(np.linalg.norm(stationarity) / normalizer)
    if kkt_relative > 1e-7:
        raise ArithmeticError("Raw-space KKT stationarity did not pass")
    if budget is not None and np.linalg.norm(a) > budget * (1 + 5e-12):
        raise ArithmeticError("Raw-space norm budget did not pass")
    return a, lam, iterations, kkt_relative


def serialize(parts, a, budget):
    mean_x, mean_y = parts[:2]
    center = mean_x.astype(np.float32)
    scale = np.ones(len(mean_x), dtype=np.float32)
    slope = a.astype(np.float32)
    contractions = 0
    while budget is not None and np.linalg.norm(slope.astype(float)) > budget:
        factor = budget / np.linalg.norm(slope.astype(float)) * (1.0 - 8 * np.finfo(np.float32).eps)
        slope = (slope.astype(float) * factor).astype(np.float32)
        contractions += 1
        if contractions > 8:
            raise ArithmeticError("FP32 norm admission failed")
    # Retain the training mean after rounding both the slope and stored center.
    bias = np.float32(mean_y + (center.astype(float) - mean_x) @ slope.astype(float))
    weights = np.r_[slope, bias].astype(np.float32)
    return weights, center, scale, contractions


def predict(features, weights, center, scale):
    value = ((features - center) / scale) @ weights[:-1] + weights[-1]
    if value.dtype != np.float32 or not np.isfinite(value).all():
        raise ArithmeticError("FP32 prediction contract failed")
    return value


def qualify():
    # Orthogonal centered design has a known radial constrained solution.
    x = np.array([[1., 0.], [-1., 0.], [0., 1.], [0., -1.]])
    y = x @ np.array([3., 4.]) + 2.
    parts = decomposition(x, y)
    a, lam, _, residual = solve_budget(parts, 2.)
    if not np.allclose(a, [1.2, 1.6], atol=1e-12, rtol=0.):
        raise AssertionError("Orthogonal constrained optimum mismatch")
    if not np.allclose(lam, .75, atol=1e-12, rtol=0.):
        raise AssertionError("Secular multiplier mismatch")
    constant_parts = decomposition(np.ones((4, 2)), np.array([1., 2., 3., 4.]))
    zero, _, _, _ = solve_budget(constant_parts, 10.)
    if not np.array_equal(zero, np.zeros(2)):
        raise AssertionError("Rank-zero intercept-only solution mismatch")
    w, center, scale, shrink = serialize(parts, a, 2.)
    if np.linalg.norm(w[:-1].astype(float)) > 2.:
        raise AssertionError("Rounded coefficient budget mismatch")
    return {"passed": True, "orthogonal_optimum": a.tolist(), "multiplier": lam,
            "stationarity_relative": residual, "rank_zero_intercept_case": True,
            "postcast_norm": float(np.linalg.norm(w[:-1].astype(float))),
            "postcast_shrink_steps": shrink, "uses_archived_data": False}


def fit(input_dir, output):
    started = time.perf_counter()
    seal = json.loads((output / "PROTOCOL_SEAL.json").read_text())
    if digest(output / "PROTOCOL.json") != seal["sha256"]["PROTOCOL.json"]:
        raise ValueError("Changed protocol")
    p = json.loads((output / "PROTOCOL.json").read_text())
    if digest(Path(__file__)) != p["source_sha256"]["fit_raw_norm.py"]:
        raise ValueError("Changed fitting source after protocol seal")
    for name in INPUT_NAMES:
        if digest(input_dir / name) != p["input_sha256"][name]:
            raise ValueError("Changed archived input: " + name)
    for name in THREAD_VARS:
        if os.environ.get(name) != "1":
            raise ValueError("Set all four numerical thread limits to one")
    if (output / "CANDIDATES_SEAL.json").exists():
        raise ValueError("Refusing to overwrite already sealed candidates")
    write(output / "QUALIFICATION.json", qualify())
    input_begin = time.perf_counter()
    old_fit = json.loads((input_dir / "FIT.json").read_text())
    fit_data = np.load(input_dir / "fit_arrays.npz", allow_pickle=False)
    old_candidates = np.load(input_dir / "candidates.npz", allow_pickle=False)
    targets = fit_data["train_targets"].astype(float)
    validation_targets = fit_data["validation_targets"].astype(float)
    denominator = np.mean(validation_targets ** 2, axis=1)
    if targets.shape != (6, 256) or validation_targets.shape != (6, 128) or np.any(denominator <= 0):
        raise ValueError("Target geometry or normalization mismatch")
    input_seconds = time.perf_counter() - input_begin
    hidden = {k: old_candidates[k].copy() for k in old_candidates.files if "__hidden__" in k}
    bundles = [dict(hidden) for _ in CAPS]
    arrays, rows = {}, []
    per_cap_scores = [[] for _ in CAPS]
    for seed in SEEDS:
        for arm in ARMS:
            key = f"{seed}_{arm}"
            row_start = time.perf_counter()
            train = fit_data[f"{key}__train_features"]
            validation = fit_data[f"{key}__validation_features"]
            if train.shape != (6, 256, 24) or validation.shape != (6, 128, 24):
                raise ValueError("Feature geometry mismatch")
            if train.dtype != np.float32 or validation.dtype != np.float32:
                raise TypeError("FP32 archived features required")
            if not np.isfinite(train).all() or not np.isfinite(validation).all():
                raise ValueError("Nonfinite archived features")
            train_flat = train.reshape(-1, 24)
            valid_flat = validation.reshape(-1, 24)
            y = targets.reshape(-1)
            begin = time.perf_counter()
            parts = decomposition(train_flat.astype(float), y)
            decomposition_seconds = time.perf_counter() - begin
            grid, all_weights, all_train, all_validation = [], [], [], []
            for cap_index, budget in enumerate(CAPS):
                begin = time.perf_counter()
                a, lam, iterations, residual = solve_budget(parts, budget)
                solve_seconds = time.perf_counter() - begin
                begin = time.perf_counter()
                weights, center, scale, contractions = serialize(parts, a, budget)
                serialization_seconds = time.perf_counter() - begin
                begin = time.perf_counter()
                train_prediction = predict(train_flat, weights, center, scale)
                val_prediction = predict(valid_flat, weights, center, scale).reshape(6, 128)
                prediction_seconds = time.perf_counter() - begin
                mse = np.mean((val_prediction.astype(float) - validation_targets) ** 2, axis=1)
                nmse = mse / denominator
                norm = float(np.linalg.norm(weights[:-1].astype(float)))
                exact_affine_validation = (valid_flat.astype(float) - center.astype(float)) @ weights[:-1].astype(float) + float(weights[-1])
                numerical_error = val_prediction.reshape(-1).astype(float) - exact_affine_validation
                record = {
                    "cap": budget, "cap_label": CAP_LABELS[cap_index], "lambda": lam,
                    "raw_feature_weight_norm_fp64": float(np.linalg.norm(a)),
                    "raw_feature_weight_norm": norm, "serialized_budget_pass": budget is None or norm <= budget,
                    "postcast_shrink_steps": contractions,
                    "centered_intercept": float(weights[-1]),
                    "effective_raw_intercept": float(weights[-1] - center.astype(float) @ weights[:-1].astype(float)),
                    "validation_condition_mse": mse.tolist(), "validation_condition_nmse": nmse.tolist(),
                    "worst_validation_nmse": float(nmse.max()),
                    "training_mse": float(np.mean((train_prediction.astype(float) - y) ** 2)),
                    "secular_iterations": iterations, "kkt_stationarity_relative": residual,
                    "solver_seconds": solve_seconds, "serialization_seconds": serialization_seconds,
                    "train_validation_prediction_seconds": prediction_seconds,
                    "validation_fp32_affine_error_max": float(np.max(np.abs(numerical_error))),
                    "validation_fp32_affine_error_rms": float(np.sqrt(np.mean(numerical_error ** 2))),
                }
                grid.append(record)
                per_cap_scores[cap_index].append(float(nmse.max()))
                all_weights.append(weights)
                all_train.append(train_prediction.reshape(6, 256))
                all_validation.append(val_prediction)
                for name, value in (("weights", weights), ("center", center), ("scale", scale)):
                    bundles[cap_index][f"{key}__{name}"] = value
            arrays[f"{key}__grid_weights"] = np.asarray(all_weights)
            arrays[f"{key}__center"] = center
            arrays[f"{key}__scale"] = scale
            arrays[f"{key}__grid_train_predictions"] = np.asarray(all_train)
            arrays[f"{key}__grid_validation_predictions"] = np.asarray(all_validation)
            arrays[f"{key}__raw_centered_singular_values"] = parts[4]
            rows.append({"seed": seed, "arm": arm, "grid": grid,
                         "raw_centered_rank": int(parts[7].sum()),
                         "raw_centered_singular_values": parts[4].tolist(),
                         "validation_zero_mse": denominator.tolist(),
                         "decomposition_seconds": decomposition_seconds,
                         "whole_head_seconds": time.perf_counter() - row_start,
                         "hidden_optimizer_steps": 0, "head_scalars": 25, "normalization_scalars": 48})
    scores = [max(values) for values in per_cap_scores]
    best = min(scores[:-1])
    selected = next(i for i in range(len(CAPS) - 1) if scores[i] <= best + 1e-12)
    for row in rows:
        row["selected_index"] = selected
    for label, bundle in zip(CAP_LABELS, bundles):
        np.savez_compressed(output / f"candidates_cap_{label}.npz", **bundle)
    shutil.copyfile(output / f"candidates_cap_{CAP_LABELS[selected]}.npz", output / "candidates.npz")
    np.savez_compressed(output / "all_caps.npz", **arrays)
    selection = {
        "selected_cap": CAPS[selected], "selected_index": selected,
        "objective": p["selection"], "scores_by_cap": [
            {"cap": cap, "label": label, "worst_validation_nmse": score,
             "eligible": cap is not None,
             "max_serialized_raw_norm": max(row["grid"][i]["raw_feature_weight_norm"] for row in rows)}
            for i, (cap, label, score) in enumerate(zip(CAPS, CAP_LABELS, scores))],
        "candidate_count_all_caps": len(rows) * len(CAPS), "selected_bundle_candidates": len(rows),
        "selection_uses_evaluation": False, "hcsn_specific_optimum_claimed": False,
        "created_at_utc": utc_now(),
    }
    write(output / "SELECTION.json", selection)
    write(output / "FIT.json", {
        "rows": rows, "selected_cap": CAPS[selected], "head_solver": p["solver"],
        "prediction_dtype": "float32", "input_read_seconds": input_seconds,
        "wall_seconds_after_imports": time.perf_counter() - started,
        "versions": {"python": platform.python_version(), "numpy": np.__version__},
        "threads": {k: os.environ.get(k) for k in THREAD_VARS},
        "latent_train_count": 256, "latent_validation_count": 128,
        "training_trajectories": 1536, "validation_trajectories": 768,
        "label_views_independent": False,
        "feature_computation_reused": True,
        "prior_all_feature_setup_train_validation_seconds": sum(
            c["setup_seconds"] + c["train_seconds"] + c["validation_seconds"]
            for row in old_fit["rows"] for c in row["feature_costs"]),
        "prior_whole_fit_seconds_including_old_heads": old_fit["wall_seconds_after_imports"],
        "hidden_optimizer_steps": 0,
        "scope": "Frozen archived feature heads; no holdout loaded; no encoder learned",
    })
    names = ["PROTOCOL.json", "PROTOCOL_SEAL.json", "QUALIFICATION.json", "FIT.json", "SELECTION.json",
             "all_caps.npz", "candidates.npz"] + [f"candidates_cap_{label}.npz" for label in CAP_LABELS]
    write(output / "CANDIDATES_SEAL.json", {
        "sha256": {name: digest(output / name) for name in names},
        "source_sha256": p["source_sha256"], "parent_input_sha256": p["input_sha256"],
        "created_at_utc": utc_now(), "evaluation_generated": False,
        "candidate_count": len(rows), "all_cap_candidate_count": len(rows) * len(CAPS),
        "selected_cap": CAPS[selected],
    })
    print(json.dumps({"phase": "fit_complete_sealed", "selected_cap": CAPS[selected],
                      "scores": selection["scores_by_cap"], "output": str(output),
                      "candidate_sha256": digest(output / "candidates.npz")}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("seal", "fit"))
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=HERE / "artifacts")
    arguments = parser.parse_args()
    if arguments.action == "seal":
        protocol(arguments.input, arguments.output)
    else:
        fit(arguments.input, arguments.output)
