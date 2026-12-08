"""Descriptive arithmetic on fixed, already revealed arrays; no candidate fitting."""
import time

import numpy as np


def projection(design, target):
    began = time.perf_counter()
    x = design.reshape(-1, design.shape[-1])
    y = target.reshape(-1, 4)
    scale = np.maximum(np.sqrt(np.mean(x ** 2, axis=0)), 1e-12)
    left, singular, _ = np.linalg.svd(x / scale, full_matrices=False)
    cutoff = max(x.shape) * np.finfo(np.float64).eps * singular[0]
    keep = singular > cutoff
    q = left[:, keep]
    oracle = q @ (q.T @ y)
    residual = y - oracle
    orthogonality = float(abs(q.T @ residual).max())
    if not np.isfinite(oracle).all() or orthogonality > 2e-10:
        raise ArithmeticError("fixed_projection_orthogonality")
    rank = int(keep.sum())
    return oracle.reshape(target.shape), {
        "shape": list(x.shape), "rank": rank, "threshold": float(cutoff),
        "sample_rows": len(x), "feature_columns": x.shape[-1],
        "residual_degrees_of_freedom": len(x) - rank,
        "singular_values": singular.tolist(), "feature_scale": scale.tolist(),
        "orthogonality_maximum": orthogonality,
        "seconds": time.perf_counter() - began}


def error_record(residual):
    squared = np.mean(residual.reshape(-1, 4) ** 2, axis=0)
    return {"per_output": squared.tolist(), "per_family": squared.reshape(2, 2).mean(-1).tolist()}


def decomposition(truth, prediction, oracle):
    representation = truth - oracle
    remainder = oracle - prediction
    error = truth - prediction
    cross = 2 * np.mean((representation * remainder).reshape(-1, 4), axis=0)
    total = error_record(error)
    first, second = error_record(representation), error_record(remainder)
    balance = np.asarray(total["per_output"]) - np.asarray(first["per_output"]) - np.asarray(second["per_output"]) - cross
    if abs(balance).max() > 2e-10 * (1 + max(total["per_output"])):
        raise ArithmeticError("error_decomposition_identity")
    blocks = []
    for start in (0, 32):
        for member in range(4):
            r = representation[:, start:start + 32, member]
            e = remainder[:, start:start + 32, member]
            blocks.append({"frame_offset": start, "member": member,
                "representation": error_record(r), "readout_remainder": error_record(e),
                "total": error_record(r + e),
                "twice_cross_per_output": (2 * np.mean((r * e).reshape(-1, 4), axis=0)).tolist()})
    return {"total": total, "representation": first, "readout_remainder": second,
        "twice_cross_per_output": cross.tolist(), "identity_residual_linf": float(abs(balance).max()),
        "per_view_output_mse": np.mean(error ** 2, axis=(1, 2)).tolist(), "blocks": blocks}, representation, remainder


def array_summary(array):
    x = array.reshape(-1, array.shape[-1])
    return {"shape": list(array.shape), "mean": x.mean(0).tolist(),
        "rms": np.sqrt(np.mean(x ** 2, axis=0)).tolist(),
        "minimum": x.min(0).tolist(), "maximum": x.max(0).tolist()}


def feature_shift(training, future):
    a, b = array_summary(training), array_summary(future)
    lo, hi = np.asarray(a["minimum"]), np.asarray(a["maximum"])
    x = future.reshape(-1, future.shape[-1])
    return {"train": a, "future": b,
        "future_to_train_rms": (np.asarray(b["rms"]) / np.maximum(a["rms"], 1e-12)).tolist(),
        "future_outside_train_minmax_fraction": np.mean((x < lo) | (x > hi), axis=0).tolist()}


def target_summary(target):
    x = target.reshape(-1, 4)
    centered = x - x.mean(0)
    norm = np.sqrt(np.sum(centered ** 2, axis=0))
    correlation = centered.T @ centered / np.maximum(norm[:, None] * norm[None, :], 1e-300)
    a, b = target[:-1].reshape(-1, 4), target[1:].reshape(-1, 4)
    a, b = a - a.mean(0), b - b.mean(0)
    lag = np.sum(a * b, axis=0) / np.maximum(np.sqrt(np.sum(a * a, axis=0) * np.sum(b * b, axis=0)), 1e-300)
    return {**array_summary(target), "positive_fraction": np.mean(x > 0, axis=0).tolist(),
        "correlation": correlation.tolist(), "lag_one_frame_correlation": lag.tolist(),
        "zero_variance_outputs": (norm == 0).tolist(),
        "per_member": [array_summary(target[:, member]) for member in range(4)]}


def input_summary(raw):
    result = []
    for member in range(4):
        channels = []
        for payload, marker in ((0, 1), (2, 3)):
            active = raw[member, :, marker] == 1
            values = raw[member, active, payload]
            channels.append({"channel": payload // 2, "write_frames": int(active.sum()),
                "positive_write_frames": int(np.count_nonzero(values > 0)),
                "negative_write_frames": int(np.count_nonzero(values < 0)),
                "sum_payload": float(values.sum()), "sum_squared_payload": float(values @ values),
                "mean_active_payload": float(values.mean()) if len(values) else None})
        result.append({"member": member, "channels": channels})
    return result
