"""Explicit ridge fitting and forward accounting for frozen-refiner control v2."""
import hashlib
import numpy as np
import torch
from torch import nn

RIDGE, TARGET_SCALE = .001, 1000.


def array_hash(value):
    return hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()


class Affine(nn.Module):
    def __init__(self, mean, scale, weight, intercept, device):
        super().__init__()
        self.register_buffer("mean", torch.as_tensor(mean, dtype=torch.float32, device=device))
        self.register_buffer("scale", torch.as_tensor(scale, dtype=torch.float32, device=device))
        self.linear = nn.Linear(len(mean), len(intercept)).to(device)
        with torch.no_grad():
            self.linear.weight.copy_(torch.as_tensor(weight.T, dtype=torch.float32, device=device))
            self.linear.bias.copy_(torch.as_tensor(intercept, dtype=torch.float32, device=device))
        self.eval()
        for parameter in self.parameters():
            parameter.requires_grad_(False)

    def forward(self, features):
        return self.linear((features - self.mean) / self.scale)


class Meter:
    def __init__(self):
        self.forward, self.calls = 0, 0
        self.seen = set()

    def add(self, model):
        for layer in model.modules():
            if isinstance(layer, nn.Linear) and id(layer) not in self.seen:
                self.seen.add(id(layer))
                layer.register_forward_hook(self.hook)

    def hook(self, layer, inputs, output):
        self.forward += output.numel() // layer.out_features * layer.in_features * layer.out_features
        self.calls += 1

    def snap(self):
        return {"forward_dense_macs": self.forward, "linear_calls": self.calls}


def centered_ridge(x, y, guard):
    """Float64 centered ridge with explicit Cholesky and triangular operations."""
    x, y = np.asarray(x, dtype="float64"), np.asarray(y, dtype="float64")
    if y.ndim == 1:
        y = y[:, None]
    if x.ndim != 2 or y.ndim != 2 or len(x) != len(y) or len(x) == 0:
        raise ValueError("ridge shape mismatch")
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("ridge inputs must be finite")
    n, d = x.shape
    o = y.shape[1]
    mean, scale, intercept = x.mean(0), np.maximum(x.std(0), 1e-6), y.mean(0)
    z, centered = (x - mean) / scale, y - intercept
    gram, rhs = z.T @ z / n + RIDGE * np.eye(d), z.T @ centered / n
    lower = np.zeros((d, d), dtype="float64")
    cholesky_mac = 0
    for i in range(d):
        guard()
        for j in range(i + 1):
            value = gram[i, j] - np.dot(lower[i, :j], lower[j, :j])
            cholesky_mac += j
            if i == j and value <= 0:
                raise ArithmeticError("ridge Gram is not positive definite")
            lower[i, j] = np.sqrt(value) if i == j else value / lower[j, j]
    intermediate, weight = np.zeros_like(rhs), np.zeros_like(rhs)
    solve_mac = 0
    for i in range(d):
        intermediate[i] = (rhs[i] - lower[i, :i] @ intermediate[:i]) / lower[i, i]
        solve_mac += i * o
    for i in reversed(range(d)):
        weight[i] = (intermediate[i] - lower[i + 1:, i] @ weight[i + 1:]) / lower[i, i]
        solve_mac += (d - i - 1) * o
    assert cholesky_mac == d * (d - 1) * (d + 1) // 6
    assert solve_mac == d * (d - 1) * o
    prediction, residual = z @ weight + intercept, gram @ weight - rhs
    if not np.isfinite(weight).all() or np.max(np.abs(residual)) > 1e-8:
        raise ArithmeticError("ridge solve residual or finite check failed")
    stats = {"n": n, "feature_dim": d, "output_dim": o, "lambda": RIDGE,
             "target_scale": TARGET_SCALE, "solver": "explicit_float64_cholesky_cpu",
             "gram_mac": n * d * d, "cross_product_mac": n * d * o,
             "cholesky_inner_product_mac": cholesky_mac, "triangular_solve_mac": solve_mac,
             "fit_diagnostic_mac": n * d * o, "solve_verification_mac": d * d * o,
             "cholesky_scalar_divisions": d * (d - 1) // 2, "cholesky_scalar_square_roots": d,
             "triangular_scalar_divisions": 2 * d * o, "max_solver_residual": float(np.abs(residual).max()),
             "train_rmse_scaled": np.sqrt(((prediction - y) ** 2).mean(0)).tolist(),
             "inference_mac": d * o, "parameters": d * o + o,
             "normalization_scope": "training-only buffers; 2*d pointwise operations per query excluded from dense MAC"}
    stats["explicit_dense_contractions"] = sum(stats[k] for k in
        ("gram_mac", "cross_product_mac", "cholesky_inner_product_mac",
         "triangular_solve_mac", "fit_diagnostic_mac", "solve_verification_mac"))
    return (mean, scale, weight, intercept), stats


def fit_affine(x_tensor, y_tensor, device, guard):
    """Train no generator parameters; deploy the fixed solution in float32."""
    x, y = x_tensor.cpu().numpy(), y_tensor.cpu().numpy()
    coefficients, stats = centered_ridge(x, y, guard)
    stats.update(feature_sha256=array_hash(x), target_sha256=array_hash(y))
    return Affine(*coefficients, device), stats
