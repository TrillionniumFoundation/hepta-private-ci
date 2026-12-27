"""Restricted b/A/R field: one changing physical coordinate, seven frozen.

Table generation is separate. Runtime conditioning does no pricing, quadrature,
linear solve or coefficient regeneration. Complex NumPy values are local
derivative probes; the lazy Torch runtime admits real float64 only.
"""
import hashlib
import json
from pathlib import Path

import numpy as np


def _guard(value, bounds, name):
    value = np.asarray(value)
    if value.dtype not in (np.dtype("float64"), np.dtype("complex128")) or not value.size:
        raise ValueError(name + " requires nonempty binary64 values")
    if not np.all(np.isfinite(value)) or np.any(value.real < bounds[0]) or np.any(value.real > bounds[1]):
        raise ValueError(name + " outside frozen profile")
    return value


def prepare_numpy(path, expected_sha256=None):
    """Read/validate the static table once, before recurrent evaluation."""
    raw = Path(path).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError("table identity mismatch")
    doc = json.loads(raw)
    if doc["schema"] != "hcsn-liquidity-field-table-v1" or doc["coefficient_shape"] != [7, 64]:
        raise ValueError("unsupported table schema")
    matrix = np.asarray(doc["chebyshev_coefficients"], dtype=np.float64)
    if matrix.shape != (7, 64) or not np.all(np.isfinite(matrix)):
        raise ValueError("finite 7 by 64 table required")
    matrix.setflags(write=False)
    return {"matrix": matrix, "sha256": digest, "document": doc,
            "mid": doc["liquidity_mid"], "half": doc["liquidity_half"],
            "liquidity_bounds": tuple(doc["liquidity_bounds"]),
            "margin_bounds": tuple(doc["margin_bounds"]), "scale": doc["state_scale"]}


def _chebyshev_numpy(t):
    terms = [np.ones_like(t), t]
    for _ in range(2, 7):
        terms.append(2*t*terms[-1]-terms[-2])
    return np.stack(terms, -1)


def condition_numpy(static, liquidity):
    """One ell-dependent preparation; b retains its ell derivative."""
    liquidity = _guard(liquidity, static["liquidity_bounds"], "liquidity")
    t = (liquidity-static["mid"])/static["half"]
    coefficients = _chebyshev_numpy(t) @ static["matrix"]
    if not np.all(np.isfinite(coefficients)):
        raise ValueError("nonfinite conditioned table")
    return {"b": coefficients[..., 0], "rho": coefficients[..., 1],
            "P": coefficients[..., 2:33], "Q": coefficients[..., 33:64],
            "margin_bounds": static["margin_bounds"], "scale": static["scale"]}


def channels_numpy(conditioned, margin):
    """Input margin x; output [...,3] b/A/R with shared C1 contact rho."""
    margin = _guard(margin, conditioned["margin_bounds"], "margin")
    positive = np.where(margin.real > 0, margin, 0)
    u = positive/conditioned["scale"]
    powers = np.cumprod(np.concatenate((np.ones_like(u)[..., None],
        np.broadcast_to(u[..., None], u.shape+(30,))), -1), -1)
    call = positive*positive*np.sum(conditioned["P"]*powers, -1)
    rho = conditioned["rho"]
    risk_positive = 1-rho-rho*positive+positive*positive*np.sum(conditioned["Q"]*powers, -1)
    risk = np.where(margin.real > 0, risk_positive, 1-rho*np.exp(margin))
    result = np.stack(np.broadcast_arrays(conditioned["b"], call, risk), -1)
    if not np.all(np.isfinite(result)):
        raise ValueError("nonfinite field output")
    return result


def evaluate_numpy(static, liquidity, coordinate, *, absolute=False):
    conditioned = condition_numpy(static, liquidity)
    margin = np.asarray(coordinate)-conditioned["b"] if absolute else coordinate
    return channels_numpy(conditioned, margin)


def prepare_torch(static_numpy, device, dtype=None):
    """One device upload; lazy import. Table constants never require grad."""
    import torch
    dtype = torch.float64 if dtype is None else dtype
    if dtype != torch.float64:
        raise ValueError("only float64 field is admitted")
    return {k: v for k, v in static_numpy.items() if k not in ("matrix", "document")} | {
        "matrix": torch.tensor(static_numpy["matrix"].copy(), dtype=dtype, device=device)}


def _torch_guard(value, static, bounds, name):
    import torch
    if value.dtype != torch.float64 or value.device != static["matrix"].device or not value.numel():
        raise ValueError(name + " requires nonempty float64 on the table device")
    if not bool((torch.isfinite(value) & (value >= bounds[0]) & (value <= bounds[1])).all()):
        raise ValueError(name + " outside frozen profile")


def condition_torch(static, liquidity):
    """Evaluate degree6 coefficients once per current ell; retain autograd."""
    import torch
    _torch_guard(liquidity, static, static["liquidity_bounds"], "liquidity")
    t = (liquidity-static["mid"])/static["half"]
    terms = [torch.ones_like(t), t]
    for _ in range(2, 7):
        terms.append(2*t*terms[-1]-terms[-2])
    coefficients = torch.stack(terms, -1) @ static["matrix"]
    if not bool(torch.isfinite(coefficients).all()):
        raise ValueError("nonfinite conditioned table")
    return {"b": coefficients[..., 0], "rho": coefficients[..., 1],
            "P": coefficients[..., 2:33], "Q": coefficients[..., 33:64],
            "margin_bounds": static["margin_bounds"], "scale": static["scale"],
            "matrix": static["matrix"]}


def channels_torch(conditioned, margin):
    import torch
    _torch_guard(margin, conditioned, conditioned["margin_bounds"], "margin")
    positive = torch.where(margin > 0, margin, torch.zeros_like(margin))
    u = positive/conditioned["scale"]
    powers = torch.cumprod(torch.cat((torch.ones_like(u).unsqueeze(-1),
        u.unsqueeze(-1).expand(u.shape+(30,))), -1), -1)
    call = positive.square()*(conditioned["P"]*powers).sum(-1)
    rho = conditioned["rho"]
    risk_positive = 1-rho-rho*positive+positive.square()*(conditioned["Q"]*powers).sum(-1)
    risk = torch.where(margin > 0, risk_positive, 1-rho*torch.exp(margin))
    result = torch.stack(torch.broadcast_tensors(conditioned["b"], call, risk), -1)
    if not bool(torch.isfinite(result).all()):
        raise ValueError("nonfinite field output")
    return result


def evaluate_torch(static, liquidity, coordinate, *, absolute=False):
    conditioned = condition_torch(static, liquidity)
    margin = coordinate-conditioned["b"] if absolute else coordinate
    return channels_torch(conditioned, margin)
