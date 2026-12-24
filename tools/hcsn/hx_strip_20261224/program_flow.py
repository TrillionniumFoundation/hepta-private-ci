"""Directly write affine layers and readout from supervised moments, preserving the source."""

from copy import deepcopy
import math
from dataclasses import dataclass

import torch
from torch import Tensor
from torch.nn.functional import one_hot

from hepta_flow import HeptaContinuousSpiking


@dataclass(frozen=True)
class Projection:
    rank: int
    retained: float
    whiten_error: float


@dataclass(frozen=True)
class Fit:
    projections: tuple[Projection, ...]
    residual: float
    write_error: float


def _axes(x, y, width, ridge, gen, *, importance=0.0, whitening=1.0):
    n, t, d = x.shape
    k = min(width, d)
    flat = x.flatten(0, 1)
    v = flat.T @ flat / len(flat)
    if whitening != 1.0:
        v.mul_(whitening)
        v.diagonal().add_(1 - whitening)
    v.diagonal().add_(ridge)
    L = torch.linalg.cholesky(v)
    cross = (x.flatten(1).T @ y / n).reshape(t, d, -1).transpose(0, 1).reshape(d, -1)
    target = torch.linalg.solve_triangular(L, cross, upper=False)
    energy = target.square().sum()
    if not energy.isfinite() or not energy > 0:
        raise ValueError("no supervised direction at this layer")
    _, u = torch.linalg.eigh(target @ target.T)
    q = u.flip(1)[:, :k]
    q = q * torch.sign(q[q.abs().argmax(0), torch.arange(k, device=q.device)])
    basis = torch.linalg.solve_triangular(L.T, q, upper=True)
    error = (basis.T @ v @ basis - torch.eye(k, device=x.device, dtype=x.dtype)).abs().max()
    if importance:
        energies = (q.T @ target).square().sum(1)
        weights = 1 - importance + importance * k * energies / energies.sum()
        basis = basis * weights.sqrt()
    frame = torch.linalg.qr(
        torch.randn(width, k, dtype=torch.double, generator=gen), mode="reduced"
    ).Q.T
    W = basis @ frame.to(x.device) * (width / k) ** 0.5
    return W, Projection(k, float((q.T @ target).square().sum() / energy), float(error))


def _head(block, x, y, ridge):
    a = x.flatten(1).double()
    scale, center = torch.std_mean(a, 0, correction=0)
    scale = scale.clamp_min(1e-3)
    H = (a - center) / scale
    freq = y.mean(0)
    gram = H.T @ H / len(H)
    gram.diagonal().add_(ridge)
    rhs = H.T @ (y - freq) / len(H)
    coef = torch.cholesky_solve(rhs, torch.linalg.cholesky(gram))
    residual = (gram @ coef - rhs).norm() / rhs.norm().clamp_min(1e-12)
    out = coef / scale[:, None]
    block.weight.copy_(out.T)
    block.bias.copy_(freq - center @ out)
    diff = (block(x.flatten(1)).double() - freq - H @ coef).abs().max()
    return float(residual), float(diff)


def _labels(model, x, y):
    if x.ndim != 3 or not x.numel() or x.shape[1:] != (8, model.blocks[0].in_features):
        raise ValueError("expected nonempty [batch, 8, features]")
    if x.dtype != model.head.weight.dtype or x.device != model.head.weight.device:
        raise ValueError("features and model must match")
    if not x.isfinite().all():
        raise ValueError("nonfinite input")
    k = model.head.out_features
    if (
        y.dtype != torch.long
        or y.shape != (len(x),)
        or y.device != x.device
        or y.min() < 0
        or y.max() >= k
    ):
        raise ValueError("integer labels expected in the model's class range")
    return one_hot(y, k).double()


@torch.no_grad()
def propose(
    model: HeptaContinuousSpiking,
    x: Tensor,
    y: Tensor,
    *,
    seed: int = 11,
    gain: float = 0.20,
    ridge: float = 0.005,
    chunk: int = 256,
    readout_only: bool = False,
    layers: tuple[int, ...] | None = None,
    importance: float = 0.0,
    whitening: float = 1.0,
) -> tuple[HeptaContinuousSpiking, Fit]:
    """Fit in a separate module. Keep contracts unchanged. No held-out input is used."""
    if not all(math.isfinite(v) and v > 0 for v in [gain, ridge]) or chunk < 1:
        raise ValueError("positive finite gain, ridge and chunk required")
    if not (0 <= importance <= 1 and 0 <= whitening <= 1):
        raise ValueError("importance and whitening must be between 0 and 1")
    if layers is not None and (
        readout_only
        or not isinstance(layers, tuple)
        or not all(type(i) is int and 0 <= i < len(model.blocks) for i in layers)
        or tuple(sorted(set(layers))) != layers
    ):
        raise ValueError("expected increasing, distinct layer indices or readout_only")
    chosen = () if readout_only else range(len(model.blocks)) if layers is None else layers
    label = _labels(model, x, y)
    target = label - label.mean(0)
    candidate = deepcopy(model).eval()
    gen = torch.Generator().manual_seed(seed)
    info = []
    for i, layer in enumerate(candidate.blocks):
        if i in chosen:
            sd, center = torch.std_mean(x.double(), (0, 1), correction=0)
            sd = sd.clamp_min(1e-3)
            X = (x.double() - center) / sd
            W, step = _axes(
                X,
                target,
                layer.out_features,
                ridge,
                gen,
                importance=importance,
                whitening=whitening,
            )
            W = W * (gain / sd[:, None])
            layer.weight.copy_(W.T)
            layer.bias.copy_(-center @ W)
            info.append(step)

        def encode(t):
            d = torch.stack([layer(u.contiguous()) for u in t.unbind(1)], 1)
            return candidate.flow(d, candidate.contract_logit[i]).message

        x = torch.cat([encode(b) for b in x.split(chunk)])
    residual, error = _head(candidate.head, x, label, ridge)
    if not all(math.isfinite(v) for v in (residual, error)) or not all(
        p.isfinite().all() for p in candidate.parameters()
    ):
        raise ArithmeticError("nonfinite candidate")
    return candidate, Fit(tuple(info), residual, error)
