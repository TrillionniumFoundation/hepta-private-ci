"""FP64 CPU label-dependent directions and position-aware ridge readouts."""
import numpy as np


def ridge(features, labels):
    raw = np.asarray(features, dtype=np.float64).reshape(len(features), -1)
    mean = raw.mean(axis=0)
    scale = np.maximum(raw.std(axis=0), 1e-6)
    x = (raw - mean) / scale
    # This augmented system also retains the tiny residual standardized feature means.
    design = np.column_stack((x, np.ones(len(x))))
    penalty = np.eye(design.shape[1]) * .001
    penalty[-1, -1] = 0
    target = np.eye(10)[np.asarray(labels)]
    weight = np.linalg.solve(design.T @ design / len(x) + penalty, design.T @ target / len(x))
    if not np.isfinite(weight).all():
        raise FloatingPointError("nonfinite affine map")
    return {"weight": weight, "mean": mean, "scale": scale}


def raw_affine(head):
    slope = head["weight"][:-1] / head["scale"][:, None]
    bias = head["weight"][-1] - head["mean"] @ slope
    return slope, bias


def offline(features, head):
    flat = np.asarray(features, dtype=np.float64).reshape(len(features), -1)
    return ((flat - head["mean"]) / head["scale"]) @ head["weight"][:-1] + head["weight"][-1]


def sign_fixed(u):
    pivot = u[np.argmax(np.abs(u), axis=0), np.arange(u.shape[1])]
    return u * np.where(pivot < 0, -1, 1)


def directions(x, head, seed):
    x = np.asarray(x, dtype=np.float64)
    slope, _ = raw_affine(head)
    A = slope.reshape(8, 13, 10).transpose(1, 0, 2).reshape(13, 80)
    euclidean, values, _ = np.linalg.svd(A, full_matrices=False)
    frames = x.reshape(-1, 13)
    _, pca_values, pca_rows = np.linalg.svd(frames - frames.mean(axis=0), full_matrices=False)
    random, _ = np.linalg.qr(np.random.default_rng(seed).standard_normal((13, 6)), mode="reduced")
    bases = {k: sign_fixed(u[:, :6]) for k, u in
             (("supervised", euclidean), ("pca", pca_rows.T), ("random", random))}
    return bases, {"teacher_unstandardized_A": A, "teacher_singular": values, "pca_singular": pca_values}


def projection_write(x, basis):
    coords = x.reshape(-1, 13).astype(np.float64) @ basis
    center = coords.mean(axis=0)
    scale = np.maximum(coords.std(axis=0), 1e-6)
    return {"first_weight": .6 * basis.T / scale[:, None], "first_bias": -.6 * center / scale,
            "coordinate_mean": center, "coordinate_scale": scale}
