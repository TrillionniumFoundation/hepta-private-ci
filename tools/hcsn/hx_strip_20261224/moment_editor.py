"""Add disjoint class batches and write new HCSN projections using only input moments."""

from typing import NamedTuple
import torch
from torch.nn.functional import one_hot


class Moments(NamedTuple):
    gram: torch.Tensor
    rhs: torch.Tensor

    @property
    def n(self):
        return int(self.gram[-1, -1])

    def merge(self, other):
        if self.gram.shape != other.gram.shape or self.rhs.shape != other.rhs.shape:
            raise ValueError("feature or class count mismatch")
        return Moments(self.gram + other.gram, self.rhs + other.rhs)


class Proxy(NamedTuple):
    transform: torch.Tensor
    bias: torch.Tensor
    coef: torch.Tensor
    intercept: torch.Tensor
    residual: float


@torch.no_grad()
def moments(x, y):
    if x.ndim != 3 or x.shape[1] != 8 or x.shape[2] < 1 or len(y) != len(x) or not len(y):
        raise ValueError("nonempty eight-frame features and matching labels required")
    if y.ndim != 1 or y.dtype != torch.long or not x.isfinite().all():
        raise ValueError("bad sample")
    f = torch.cat([x.flatten(1).double(), x.new_ones(len(x), 1, dtype=torch.double)], dim=1)
    return Moments(f.T @ f, f.T @ one_hot(y, 10).double())


def solve_centered(G, H, level=0.005):
    scale = G.diagonal().clamp_min(1e-6).sqrt()
    gram = G / scale[:, None] / scale[None, :]
    gram = (gram + gram.T) * 0.5
    gram.diagonal().add_(level)
    rhs = H / scale[:, None]
    coef = torch.cholesky_solve(rhs, torch.linalg.cholesky(gram))
    error = (gram @ coef - rhs).norm() / rhs.norm().clamp_min(1e-12)
    return coef / scale[:, None], float(error)


@torch.no_grad()
def fit_moments(record, seed, width=34):
    """All learned arrays depend only on merged summaries, the seed and fixed sizes."""
    n = record.n
    if n <= 0:
        raise ValueError("nonpositive sample count")
    G, H = record.gram / n, record.rhs / n
    dev = G.device
    mean = G[:-1, -1]
    freq = H[-1]
    D = mean.numel() // 8
    if width < 1 or width > D:
        raise ValueError("expected positive width up to the descriptor size")
    cov = G[:-1, :-1] - mean[:, None] * mean
    target = H[:-1] - mean[:, None] * freq
    # Center each position for the supervised span. A single pooled intercept
    # is used by the physical input projection and corrected in the final head.
    pooled = cov.reshape(8, D, 8, D).diagonal(dim1=0, dim2=2).mean(-1)
    pooled = (pooled + pooled.T) * 0.5
    s = pooled.diagonal().clamp_min(0.03**2).sqrt()
    V = pooled / s[:, None] / s[None, :]
    V.diagonal().add_(0.005)
    L = torch.linalg.cholesky(V)
    C = target.view(8, D, 10).transpose(0, 1).reshape(D, 80) / s[:, None]
    A = torch.linalg.solve_triangular(L, C, upper=False)
    if not A.isfinite().all() or not A.norm() > 0:
        raise ValueError("empty supervised signal")
    _, Q = torch.linalg.eigh((A @ A.T).cpu())
    Q = Q.flip(1)[:, :width]
    Q = Q * torch.sign(Q[Q.abs().argmax(0), torch.arange(width)])
    rng = torch.Generator().manual_seed(seed + 917)
    rotation = torch.linalg.qr(torch.randn(width, width, generator=rng, dtype=torch.double)).Q
    W = torch.linalg.solve_triangular(L.T, (Q @ rotation).to(dev), upper=True) / s[:, None]
    b = -mean.reshape(8, D).mean(0) @ W
    P = torch.kron(torch.eye(8, device=dev, dtype=G.dtype), W.contiguous())
    coef, error = solve_centered(P.T @ cov @ P, P.T @ target)
    zmean = mean @ P + b.repeat(8)
    return Proxy(W, b, coef, freq - zmean @ coef, error)


@torch.no_grad()
def chart(node, step=1e-4):
    """One static zero response, 16 symmetric probes. No training examples or gradients."""
    probe = torch.eye(8, dtype=torch.double, device=next(node.buffers()).device) * step
    y = node(torch.cat([probe[:1] * 0, probe, -probe], 0).unsqueeze(-1))[:, :, 0]
    J = (y[1:9] - y[9:]).T / (2 * step)
    if J.triu(1).abs().max() > 1e-10 or J.diagonal().abs().min() < 1e-7:
        raise ArithmeticError("singular or noncausal chart")
    return y[0], J


@torch.no_grad()
def apply_proxy(model, p, chart_at_zero=None, gain=1.0):
    """Write into a caller-owned candidate. Use unit gain and no chart for the affine control."""
    if gain <= 0 or not torch.isfinite(torch.tensor(gain)):
        raise ValueError("bad gain")
    width = p.transform.size(1)
    if chart_at_zero is None:
        read = p.coef / gain
        intercept = p.intercept
    else:
        zero, J = chart_at_zero
        read = torch.linalg.solve_triangular(J.T, p.coef.reshape(8, -1), upper=True)
        read = read.reshape(8 * width, -1) / gain
        intercept = p.intercept - zero.repeat_interleave(width) @ read
    model.layer.weight.copy_(gain * p.transform.T)
    model.layer.bias.copy_(gain * p.bias)
    model.head.weight.copy_(read.T)
    model.head.bias.copy_(intercept)
    return model


@torch.no_grad()
def refit_nonlinear(model, x, y):
    """Replay-only control. Access to the original examples is explicit here."""
    z = torch.cat([model.encode(b) for b in x.split(2048)]).double()
    m = z.mean(0)
    centered = z - m
    target = one_hot(y, 10).double()
    freq = target.mean(0)
    coef, error = solve_centered(
        centered.T @ centered / len(y), centered.T @ (target - freq) / len(y)
    )
    model.head.weight.copy_(coef.T)
    model.head.bias.copy_(freq - m @ coef)
    return error
