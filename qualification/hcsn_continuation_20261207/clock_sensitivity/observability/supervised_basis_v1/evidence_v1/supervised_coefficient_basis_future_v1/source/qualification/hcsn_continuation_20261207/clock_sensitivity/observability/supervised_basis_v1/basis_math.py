"""Fold-local full-state fit and fixed-rank compression in common physical units."""
import time

import numpy as np

RHO = 1e-4
MESH = 10.0


def provisional(feature, target):
    start = time.perf_counter()
    if feature.shape[0] != 2 or feature.shape[-1] != 226 or target.shape != (*feature.shape[1:-1], 4):
        raise ValueError("paired_full_native_feature_shape")
    if not np.isfinite(feature).all() or not np.isfinite(target).all():
        raise ValueError("finite_provisional_inputs")
    scale = np.maximum(np.sqrt(np.mean(feature ** 2, axis=(0, 1, 2))), 1e-12)
    target_scale = np.maximum(np.sqrt(np.mean(target ** 2, axis=(0, 1))), 1e-12)
    normalized = feature / scale
    truth = target / target_scale
    x = normalized.reshape(-1, 226)
    y = np.broadcast_to(truth, (2, *truth.shape)).reshape(-1, 4)
    mesh = (normalized[0] - normalized[1]).reshape(-1, 226)
    a = np.vstack((x / np.sqrt(len(x)), np.sqrt(RHO) * np.eye(226), np.sqrt(MESH / len(mesh)) * mesh))
    b = np.vstack((y / np.sqrt(len(y)), np.zeros((226 + len(mesh), 4))))
    solve_start = time.perf_counter()
    weight, _, rank, singular = np.linalg.lstsq(a, b, rcond=None)
    solve_seconds = time.perf_counter() - solve_start
    if rank != 226 or not np.isfinite(weight).all():
        raise ArithmeticError("provisional_augmented_rank")
    prediction = normalized @ weight
    record = {"ridge": RHO, "mesh": MESH, "physical_train_rows": len(mesh), "paired_view_rows": len(x),
        "training_scalar_label_equations": y.size, "target_rms_scalar_values": target.size,
        "training_residual_scalar_comparisons": y.size, "fitted_weights": 904,
        "feature_rms_statistics": 226, "target_rms_statistics": 4,
        "augmented_shape": list(a.shape), "rank": int(rank), "singular_values": singular.tolist(),
        "augmented_condition": float(singular[0] / singular[-1]),
        "stationarity_linf": float(abs(a.T @ (a @ weight - b)).max()),
        "train_mse_per_view_output": np.mean((prediction - truth) ** 2, axis=(1, 2)).tolist(),
        "lstsq_seconds": solve_seconds, "seconds": time.perf_counter() - start}
    return weight, scale, target_scale, prediction * target_scale, record


def observe(feature, effective_basis):
    fast = feature[..., :224].reshape(*feature.shape[:-1], 8, 28)
    return np.concatenate(((fast @ effective_basis).reshape(*feature.shape[:-1], 24), feature[..., -2:]), axis=-1)


def compress(feature, weight, scale, target_scale):
    start = time.perf_counter()
    fast = feature[..., :224].reshape(*feature.shape[:-1], 8, 28)
    channel_scale = np.maximum(np.sqrt(np.mean(fast ** 2, axis=(0, 1, 2, 3))), 1e-12)
    physical_coefficient = weight / scale[:, None]
    blocks = physical_coefficient[:224].reshape(8, 28, 4) * channel_scale[None, :, None]
    coefficients = blocks.transpose(1, 0, 2).reshape(28, 32)
    svd_start = time.perf_counter()
    left, singular, _ = np.linalg.svd(coefficients, full_matrices=False)
    svd_seconds = time.perf_counter() - svd_start
    cutoff = max(coefficients.shape) * np.finfo(np.float64).eps * singular[0]
    rank = int(np.count_nonzero(singular > cutoff))
    if rank < 3 or not np.isfinite(left).all():
        raise ArithmeticError("supervised_coefficient_rank")
    q = left[:, :3].copy()
    for column in range(3):
        pivot = int(np.argmax(abs(q[:, column])))
        if q[pivot, column] < 0:
            q[:, column] *= -1
    orthogonality = float(abs(q.T @ q - np.eye(3)).max())
    if orthogonality > 2e-12:
        raise ArithmeticError("basis_orthogonality")
    basis = q / channel_scale[:, None]
    feature26 = observe(feature, basis)
    initial_head = np.vstack(((q.T @ coefficients).reshape(3, 8, 4).transpose(1, 0, 2).reshape(24, 4), physical_coefficient[-2:]))
    initial_prediction = feature26 @ initial_head
    full_prediction = (feature / scale) @ weight
    tail_squared = float(np.sum(singular[3:] ** 2))
    actual_tail = float(np.sum((coefficients - q @ (q.T @ coefficients)) ** 2))
    if abs(tail_squared - actual_tail) > 2e-10 * (1 + actual_tail):
        raise ArithmeticError("coefficient_svd_tail_identity")
    state_norm = np.sqrt(np.sum((fast / channel_scale) ** 2, axis=(-1, -2)))
    bound = state_norm * np.sqrt(tail_squared)
    difference = np.sqrt(np.sum((full_prediction - initial_prediction) ** 2, axis=-1))
    excess = float(np.max(difference - bound))
    if excess > 2e-10 * (1 + float(np.max(bound))):
        raise ArithmeticError("coefficient_compression_norm_bound")
    saved = {"basis": basis, "orthogonal_basis": q, "channel_scale": channel_scale,
        "provisional_coefficients_common_units": coefficients, "provisional_initial_compressed_head": initial_head,
        "provisional_initial_prediction": initial_prediction * target_scale,
        "compression_norm_per_sample": difference, "compression_bound_per_sample": bound,
        "coefficient_singular_values": singular, "train_feature": feature26}
    return saved, {"coefficient_shape": [28, 32], "rank": rank, "threshold": float(cutoff),
        "basis_columns": 3, "effective_basis_coefficients": 84, "shared_channel_rms_statistics": 28,
        "orthogonality_linf": orthogonality, "tail_squared": tail_squared,
        "coefficient_compression_error_squared": actual_tail, "norm_bound_excess_max": excess,
        "normalized_compression_error_max": float(np.max(difference)),
        "normalized_bound_max": float(np.max(bound)),
        "physical_output_error_bound_max": float(np.max(bound) * np.max(target_scale)),
        "projection_scalar_multiplies": int(np.prod(feature.shape[:-1]) * 8 * 28 * 3),
        "svd_seconds": svd_seconds, "seconds": time.perf_counter() - start}

