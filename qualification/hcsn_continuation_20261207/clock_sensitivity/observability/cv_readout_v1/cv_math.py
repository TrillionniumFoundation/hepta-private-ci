"""Fixed paired-view ridge fits and whole-member/forward-time validation folds."""
import time

import numpy as np

GRID = (1e-6, 1e-4, 1e-2, 1.0)
MESH = 10.0


def folds():
    times, members = np.arange(64), np.arange(4)
    result = [(f"member-{member}", times, members[members != member], times, np.asarray([member]))
              for member in members]
    result.append(("forward-half", times[:32], members, times[32:], members))
    return result


def subset(feature, target, times, members):
    return feature[:, times][:, :, members], target[times][:, members]


def fit(feature, target, ridge):
    began = time.perf_counter()
    if feature.shape[0] != 2 or feature.shape[-1] != 26 or target.shape != (*feature.shape[1:-1], 4):
        raise ValueError("paired_fixed_feature_and_target_shape")
    if not np.isfinite(feature).all() or not np.isfinite(target).all() or ridge not in GRID:
        raise ValueError("finite_frozen_grid_fit")
    scale = np.maximum(np.sqrt(np.mean(feature ** 2, axis=(0, 1, 2))), 1e-12)
    target_scale = np.maximum(np.sqrt(np.mean(target ** 2, axis=(0, 1))), 1e-12)
    normalized = feature / scale
    truth = target / target_scale
    x = normalized.reshape(-1, 26)
    y = np.broadcast_to(truth, (2, *truth.shape)).reshape(-1, 4)
    mesh = (normalized[0] - normalized[1]).reshape(-1, 26)
    a = np.vstack((x / np.sqrt(len(x)), np.sqrt(ridge) * np.eye(26), np.sqrt(MESH / len(mesh)) * mesh))
    b = np.vstack((y / np.sqrt(len(y)), np.zeros((26 + len(mesh), 4))))
    started = time.perf_counter()
    weight, _, rank, singular = np.linalg.lstsq(a, b, rcond=None)
    solver_seconds = time.perf_counter() - started
    if rank != 26 or not np.isfinite(weight).all():
        raise ArithmeticError("fold_augmented_design_rank")
    prediction = normalized @ weight
    error = a @ weight - b
    return weight, scale, target_scale, prediction * target_scale, {
        "ridge": ridge, "physical_train_rows": len(mesh), "paired_view_rows": len(x),
        "training_scalar_label_equations": y.size, "fitted_weights": int(weight.size),
        "feature_rms_statistics": scale.size, "target_rms_statistics": target_scale.size,
        "augmented_shape": list(a.shape), "rank": int(rank),
        "singular_values": singular.tolist(), "augmented_condition": float(singular[0] / singular[-1]),
        "stationarity_linf": float(abs(a.T @ error).max()),
        "train_mse_per_view_output": np.mean((prediction - truth) ** 2, axis=(1, 2)).tolist(),
        "lstsq_seconds": solver_seconds, "seconds": time.perf_counter() - began}


def validate(feature, target, weight, scale, target_scale):
    began = time.perf_counter()
    prediction = (feature / scale) @ weight
    error = np.mean((prediction - target / target_scale) ** 2, axis=(1, 2))
    family = error.reshape(2, 2, 2).mean(-1)
    score = float(family.mean())
    if not np.isfinite(score):
        raise ArithmeticError("finite_conditional_validation_score")
    return prediction * target_scale, {"score": score, "family_mse_per_view": family.tolist(),
        "physical_validation_rows": int(np.prod(target.shape[:-1])),
        "validation_scalar_label_equations": 2 * target.size,
        "seconds": time.perf_counter() - began}
