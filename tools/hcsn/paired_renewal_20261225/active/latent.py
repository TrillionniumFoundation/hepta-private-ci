"""Terminal-bit likelihood, Rao-Blackwellized initialization and two exact EM updates."""

import itertools
import json
from pathlib import Path
import numpy as np
from scipy.special import ndtr
import torch

TAU = 0.25
DIM = 24
ROOT = np.sqrt(2 * np.pi)
METHODS = ["moment", "full", "suffix", "bp"]


def sample(g, n, L, w):
    X = g.normal(size=(n, L, len(w)))
    d = (2 * g.integers(0, 2, size=(n, L + 1)) - 1).astype(float)
    writes = (X @ w + TAU * g.normal(size=(n, L))) > 0
    final = np.where(writes, np.arange(1, L + 1), 0).max(axis=1)
    return np.ascontiguousarray(X), d, d[np.arange(n), final]


def scan(p, q, d, y):
    match = d == y[:, None]
    prefix = np.empty_like(d)
    prefix[:, 0] = match[:, 0]
    for j in range(p.shape[1]):
        prefix[:, j + 1] = p[:, j] * match[:, j + 1] + q[:, j] * prefix[:, j]
    last = prefix[:, -1]
    if not np.isfinite(last).all() or last.min() <= 1.0e-250 or last.max() > 1 + 1e-12:
        raise ArithmeticError("evidence")
    # Probability of no later writes, exclusive reverse product.
    tail = np.ones_like(q)
    tail[:, :-1] = np.cumprod(q[:, 1:][:, ::-1], axis=1)[:, ::-1]
    return last, prefix, match[:, 1:], tail


def initial(data):
    X, d, y = data
    if X.shape[1] > 24:
        raise ValueError("training context too long for this moment implementation")
    p = np.full(X.shape[:2], 0.5)
    z, prefix, match, tail = scan(p, p, d, y)
    a = 0.5 * (match - prefix[:, :-1]) * tail / z[:, None]
    direction = X.reshape(-1, X.shape[-1]).T @ a.ravel()
    norm = np.linalg.norm(direction)
    if norm < 1.0e-10:
        raise ArithmeticError("unidentified initial direction")
    return direction / norm


def terms(data, w):
    X, d, y = data
    means = X @ w
    t = means / TAU
    z, prefix, match, tail = scan(ndtr(t), ndtr(-t), d, y)
    exposure = prefix[:, 1:] * tail / z[:, None]
    shift = (
        TAU * np.exp(-0.5 * t * t) / ROOT * (match - prefix[:, :-1]) * tail / z[:, None]
    )
    if exposure.min() < 0 or exposure.max() > 1 + 1e-10:
        raise ArithmeticError("suffix probability")
    return z, means, exposure, shift


def metrics(data, w):
    X, d, y = data
    t = (X @ w) / TAU
    p, q = ndtr(t), ndtr(-t)
    z = (d[:, 0] + 1) * 0.5
    for j in range(p.shape[1]):
        z = q[:, j] * z + p[:, j] * ((d[:, 1 + j] + 1) * 0.5)
    # Score the observed sign in the original direction, avoiding 1-near-one.
    hit = (y == d[:, 0]).astype(float)
    for j in range(p.shape[1]):
        hit = q[:, j] * hit + p[:, j] * (y == d[:, 1 + j])
    if hit.min() <= 0:
        raise ArithmeticError("test probability")
    return float(-np.log(hit).mean()), int(((z > 0.5) == (y > 0)).sum())


def objective(data, w):
    return metrics(data, w)[0] * len(data[0]) + 0.5 * len(w) * float(w @ w)


def update(data, w, mode, H=None, check=False):
    a = data[0].reshape(-1, len(w))
    z, m, e, b = terms(data, w)
    if mode == "full":
        if H is None:
            H = a.T @ a + TAU**2 * len(w) * np.eye(len(w))
        e = np.ones_like(e)
    elif mode == "suffix":
        H = a.T @ (e.reshape(-1, 1) * a) + TAU**2 * len(w) * np.eye(len(w))
    else:
        raise ValueError(mode)
    rhs = a.T @ (e * m + b).ravel()
    solution = np.linalg.solve(H, rhs)
    if check:
        step = TAU**2 * np.linalg.solve(H, a.T @ b.ravel() / TAU**2 - len(w) * w)
        if not np.allclose(solution, w + step, atol=1e-11, rtol=0):
            raise ArithmeticError("equivalent update")
    return solution


def torch_loss(source, w):
    X, d, y = source
    t = X @ w / TAU
    p = 0.5 * torch.erfc(-t / np.sqrt(2.0))
    q = 0.5 * torch.erfc(t / np.sqrt(2.0))
    # Use both tails. Direct subtraction loses the probability of rare prefixes.
    a = (d[:, 0] == y).double()
    for j in range(t.shape[1]):
        a = q[:, j] * a + p[:, j] * (d[:, j + 1] == y)
    return -a.log().sum() + 0.5 * w.numel() * w.square().sum()


def audit():
    g = np.random.default_rng(250912)
    w = g.normal(size=DIM)
    w /= np.linalg.norm(w)
    data = sample(g, 128, 5, w)
    x, d, y = data
    v = g.normal(size=DIM)
    v *= 0.3 / np.linalg.norm(v)
    z, m, e, b = terms(data, v)
    p, q = ndtr(m / TAU), ndtr(-m / TAU)
    phi = TAU * np.exp(-0.5 * (m / TAU) ** 2) / ROOT
    sums = np.zeros_like(y)
    active = np.zeros_like(m)
    first = np.zeros_like(m)
    suffix = np.zeros_like(m)
    for case in itertools.product([0, 1], repeat=5):
        s = np.array(case)
        j = np.max(np.arange(1, 6) * s)
        exposed = np.arange(1, 6) >= j
        mass = (d[:, j] == y) * np.where(s, p, q).prod(1)
        offset = np.where(s, phi / p, -phi / q)
        sums += mass
        active += mass[:, None] * exposed
        first += mass[:, None] * offset
        suffix += mass[:, None] * offset * exposed
    wt = torch.tensor(v, requires_grad=True)
    obj = torch_loss(tuple(map(torch.from_numpy, data)), wt)
    (grad,) = torch.autograd.grad(obj, wt)
    errs = dict(
        z=np.max(abs(z - sums)),
        e=np.max(abs(e - active / sums[:, None])),
        shift=np.max(abs(b - first / sums[:, None])),
        suffix=np.max(abs(b - suffix / sums[:, None])),
        objective=abs(float(obj.detach()) - objective(data, v)),
        gradient=np.max(
            abs(grad.numpy() - (-x.reshape(-1, DIM).T @ b.ravel() / TAU**2 + DIM * v))
        ),
    )
    for method in ["full", "suffix"]:
        after = update(data, v, method, check=True)
        if objective(data, after) > objective(data, v):
            raise ArithmeticError(method)
    if max(errs.values()) > 1.0e-9:
        raise ArithmeticError(errs)
    return errs


if __name__ == "__main__":
    report = audit()
    print(report)
    Path("latent_checks.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
