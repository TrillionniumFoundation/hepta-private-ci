"""Scalar-sum feature arithmetic independent of the producer's matrix metrics."""
import math

import numpy as np


def measure(generated, target, gallery, mean, std):
    x = np.asarray(generated, dtype=np.float64)
    y = np.asarray(target, dtype=np.float64)
    reference = np.asarray(gallery, dtype=np.float64)
    raw = x * np.asarray(std, dtype=np.float64) + np.asarray(mean, dtype=np.float64)
    if x.shape != (8, 768) or y.shape != x.shape or reference.shape != x.shape:
        raise ValueError("registered eight-image feature geometry required")
    if not all(np.isfinite(a).all() for a in (x, y, reference, raw)):
        raise ValueError("finite feature inputs required")
    norm = lambda row: math.sqrt(math.fsum(float(v) * float(v) for v in row))
    raw_norm = np.array([norm(row) for row in raw])
    gallery_norm = [norm(row) for row in reference]
    scores = np.full((8, 8), np.nan)
    defined = np.zeros((8, 8), dtype=bool)
    order = np.empty((8, 8), dtype=np.int64)
    ranks = np.empty((8, 8), dtype=np.int64)
    for i in range(8):
        for j in range(8):
            if raw_norm[i] > 0 and gallery_norm[j] > 0:
                dot = math.fsum(float(a) * float(b) for a, b in zip(raw[i], reference[j], strict=True))
                scores[i, j] = dot / (raw_norm[i] * gallery_norm[j])
                defined[i, j] = True
        indices = sorted(range(8), key=lambda j: (-scores[i, j] if defined[i, j] else math.inf, j))
        order[i] = indices
        for rank, j in enumerate(indices, 1):
            ranks[i, j] = rank
    valid = np.diag(defined).copy()
    target_rank = np.array([ranks[i, i] if valid[i] else 9 for i in range(8)], dtype=np.int64)
    shifted = np.array([ranks[i, (i + 1) % 8] if defined[i, (i + 1) % 8] else 9 for i in range(8)], dtype=np.int64)
    return {
        "generated_standardized": np.asarray(generated, dtype=np.float32),
        "reconstructed_raw_float64": raw,
        "standardized_mse": np.array([math.fsum((float(a) - float(b)) ** 2 for a, b in zip(xx, yy, strict=True)) / 768 for xx, yy in zip(x, y, strict=True)]),
        "raw_target_cosine": np.diag(scores).copy(),
        "gallery_cosine": scores, "gallery_defined": defined, "gallery_order": order,
        "target_defined": valid, "target_rank": target_rank, "shifted_context_rank": shifted,
        "recall_at_1": valid & (target_rank <= 1), "recall_at_3": valid & (target_rank <= 3),
        "reciprocal_rank": np.array([1.0 / int(target_rank[i]) if valid[i] else 0.0 for i in range(8)]),
        "standardized_norm": np.array([norm(row) for row in x]), "raw_norm": raw_norm,
    }


def average(values):
    return math.fsum(float(x) for x in values) / len(values)


def summarize(values):
    valid = values["target_defined"]
    return {
        "requests": 8, "defined_target_cosines": int(sum(bool(x) for x in valid)),
        "standardized_mse": average(values["standardized_mse"]),
        "raw_target_cosine_valid_mean": average(values["raw_target_cosine"][valid]) if valid.any() else None,
        "recall_at_1": average(values["recall_at_1"]), "recall_at_3": average(values["recall_at_3"]),
        "mean_reciprocal_rank": average(values["reciprocal_rank"]),
        "mean_target_rank": average(values["target_rank"]),
        "mean_shifted_context_rank": average(values["shifted_context_rank"]),
        "mean_standardized_norm": average(values["standardized_norm"]),
        "mean_raw_norm": average(values["raw_norm"]),
    }
