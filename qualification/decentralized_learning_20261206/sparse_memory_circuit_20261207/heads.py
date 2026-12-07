"""Train-only normalization and two query-conditional ridge heads, no gradients."""
import numpy as np

LAMBDAS = (1e-6, .01, 1.)
COUNTS = {"affine_head_fits": 0}


def fit(features_q24, query, target, ridge):
    features = features_q24.astype(np.float64) / (1 << 24)
    result = []
    for sign in (-1, 1):
        mask = query == sign
        x, y = features[mask], target[mask]
        mean = x.mean(axis=0)
        scale = np.maximum(x.std(axis=0), 1e-6)
        normalized = (x - mean) / scale
        design = np.column_stack([normalized, np.ones(len(x))])
        gram = design.T @ design / len(x)
        rhs = design.T @ y / len(x)
        gram[np.arange(4), np.arange(4)] += ridge
        coefficient = np.linalg.solve(gram, rhs)
        if not np.isfinite(coefficient).all():
            raise ArithmeticError("nonfinite head")
        result.append(np.r_[mean, scale, coefficient])
        COUNTS["affine_head_fits"] += 1
    return np.stack(result)


def predict(head, features_q24, query):
    if head.shape != (2, 13) or not np.isfinite(head).all() or np.any(head[:, 4:8] < 1e-6):
        raise ValueError("head shape or scale")
    if features_q24.shape != (len(query), 4) or features_q24.dtype != np.int32:
        raise ValueError("receiver feature schema")
    x = features_q24.astype(np.float64) / (1 << 24)
    output = np.empty(len(query), dtype=np.float64)
    for index, sign in enumerate((-1, 1)):
        mask = query == sign
        mean, scale, weight = head[index, :4], head[index, 4:8], head[index, 8:]
        output[mask] = ((x[mask] - mean) / scale) @ weight[:4] + weight[4]
    if not np.isfinite(output).all():
        raise ArithmeticError("nonfinite prediction")
    return output


def mse(prediction, target):
    return float(np.mean((prediction - target) ** 2))
