"""Data-dependent CPU ridge head construction; no body updates or gradients."""
import time
import numpy as np
import torch


def prepare_ridge(features, labels):
    begin = time.perf_counter()
    f = features.detach().double().cpu().numpy()
    y = labels.detach().cpu().numpy()
    mean, scale = f.mean(0), np.maximum(f.std(0), 1e-6)
    z = np.column_stack(((f - mean) / scale, np.ones(len(f))))
    targets = np.eye(6)[y]
    gram = z.T @ z / len(z)
    rhs = z.T @ targets / len(z)
    return {"mean": mean, "scale": scale, "gram": gram, "rhs": rhs,
            "preparation_seconds": time.perf_counter() - begin,
            "rows": len(f), "columns": z.shape[1]}


def install_ridge(model, prepared, regularization, ledger):
    begin = time.perf_counter()
    gram = prepared["gram"].copy()
    indices = np.arange(len(gram) - 1)
    gram[indices, indices] += regularization
    # Each candidate uses one actual positive-definite solve, including the
    # unpenalized intercept. Dense solve work is not called free weight editing.
    ledger["linear_solve_attempts"] += 1
    coefficient = np.linalg.solve(gram, prepared["rhs"])
    ledger["linear_solves"] += 1
    weight = coefficient[:-1] / prepared["scale"][:, None]
    bias = coefficient[-1] - prepared["mean"] @ weight
    residual = np.max(np.abs(gram @ coefficient - prepared["rhs"]))
    if not np.isfinite(coefficient).all():
        raise ArithmeticError("nonfinite ridge solution")
    with torch.no_grad():
        model.head.weight.copy_(torch.from_numpy(weight.T).to(model.head.weight))
        model.head.bias.copy_(torch.from_numpy(bias).to(model.head.bias))
    return {"lambda": regularization, "solve_and_install_seconds": time.perf_counter() - begin,
            "normal_equation_residual": float(residual), "linear_solves": 1,
            "gradient_calls": 0, "body_updates": 0}
