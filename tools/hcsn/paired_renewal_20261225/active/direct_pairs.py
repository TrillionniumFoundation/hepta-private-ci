"""Closed-form input, local temporal pair and readout weights from labels alone."""

import math
import torch
from torch.nn.functional import one_hot
from quote_inverse import LO, HI, phase, step, option
from shd_reversible import DEPTH, WIDTH, pair, unpair

BOX = 0.999
RIDGE = 0.001


def class_means(x, y):
    a = one_hot(y, num_classes=20).to(x)
    return (a.T @ x) / (a.sum(0)[:, None])


def initial(x, y):
    n, t, d = x.shape
    z = x.reshape(-1, d)
    gram = z.T @ z / len(z)
    gram.diagonal().add_(0.01)
    means = class_means(x.flatten(1), y).reshape(20, t, d) - x.mean(0)
    counts = torch.bincount(y, minlength=20)
    b = (means * counts[:, None, None].sqrt().to(x)).reshape(-1, d)
    between = b.T @ b / (n * t)
    lower = torch.linalg.cholesky(gram)
    inv = torch.linalg.solve_triangular(lower, torch.eye(d, dtype=x.dtype), upper=False)
    eig, vec = torch.linalg.eigh(inv @ between @ inv.T)
    w = inv.T @ vec[:, -WIDTH:].flip(1)
    sign = w[w.abs().argmax(0), torch.arange(WIDTH)].sign()
    w = w * sign
    error = (between @ w - gram @ w * eig[-WIDTH:].flip(0)).abs().max()
    assert error < 1.0e-10
    w = w / (z @ w).square().mean(0).sqrt()
    return w, dict(
        residual=float(error),
        smallest=float(eig[-WIDTH]),
        largest=float(eig[-1]),
        gap=float(eig[-WIDTH] - eig[-WIDTH - 1]),
    )


def box2(H, b):
    # Half of a strictly convex quadratic bivariate objective, with exact face minima.
    free = torch.linalg.solve(H, b.unsqueeze(-1)).squeeze(-1)
    candidates = [free.clamp(-BOX, BOX)]
    for k in (0, 1):
        j = 1 - k
        for side in (-BOX, BOX):
            c = torch.empty_like(b)
            c[:, k] = side
            c[:, j] = ((b[:, j] - side * H[:, j, k]) / H[:, j, j]).clamp(-BOX, BOX)
            candidates.append(c)
    t = torch.stack(candidates, 1)
    obj = (t * (0.5 * t @ H - b[:, None, :])).sum(-1)
    choice = obj.argmin(1)
    out = t[torch.arange(len(b)), choice]
    grad = (H @ out.unsqueeze(-1)).squeeze(-1) - b
    err = (out - (out - grad).clamp(-BOX, BOX)).abs().max()
    assert err < 1.0e-10 and (out.abs() <= BOX).all()
    return out, float(err)


def transfer(state, y, arm):
    u, v = state.unbind(-1)
    diff = u - v
    desired = class_means(diff, y)[y]
    error = desired - diff
    M = u * (1 - u) * v * (1 - v)
    target = (
        (0.5 * DEPTH * error / M.clamp_min(1.0e-25))
        .clamp(-math.tanh(1), math.tanh(1))
        .atanh()
    )
    r = option(u + v) if arm != "no_option" else torch.full_like(u, 0.5)
    f = phase(LO + (HI - LO) * state) if arm != "no_phase" else torch.zeros_like(v)
    Z = torch.stack((f / 2, 2 * (r - 0.5)), dim=-1)
    weights = M.square()
    denom = weights.sum(0)
    assert (denom > 0).all()
    weights /= denom
    mu = (Z * weights[..., None]).sum(0)
    b0 = (target * weights).sum(0)
    X = Z - mu
    W = X * weights[..., None]
    y0 = target - b0
    H = torch.einsum("ndi,ndj->dij", X, W)
    H.diagonal(dim1=1, dim2=2).add_(RIDGE)
    rhs = (W * y0[..., None]).sum(0)
    c, kkt = box2(H, rhs)
    a = b0 - (c * mu).sum(-1)
    coeff = torch.cat([a[:, None], c.atanh()], 1)
    pre = a + (Z * c).sum(-1)
    residual = target - pre
    before = (target.square() * weights).sum(0)
    after = (residual.square() * weights).sum(0) + RIDGE * c.square().sum(1)
    assert (after <= before + 1.0e-11).all()
    changed = 2 * M * pre.tanh() / DEPTH
    next_diff = diff + changed
    return coeff, dict(
        kkt=kkt,
        intercept=float((weights * residual).sum(0).abs().max()),
        boundary=int((c.abs() == BOX).sum()),
        pre=float(before.mean()),
        post=float(after.mean()),
        mse_before=float(error.square().mean()),
        mse_after=float((desired - next_diff).square().mean()),
        clipped=float((target.abs() > 0.99999).double().mean()),
    )


def readout(x, y):
    mu = x.mean(0)
    z = x - mu
    t = one_hot(y, num_classes=20).to(x)
    avg = t.mean(0)
    gram = z.T @ z / len(z)
    gram.diagonal().add_(0.01)
    rhs = z.T @ (t - avg) / len(t)
    weight = torch.cholesky_solve(rhs, torch.linalg.cholesky(gram))
    assert (gram @ weight - rhs).abs().max() < 1e-10
    return weight, avg - mu @ weight


def layers(arm):
    return arm not in ("direct", "raw")


def mode(arm):
    return arm if arm in ("no_phase", "no_option") else "option"


def features(x, w, arm, physical=False):
    if arm == "raw":
        return x.flatten(1)
    z = (x @ w[0]).sigmoid().flatten(1)
    if layers(arm):
        for j in range(DEPTH):
            z = unpair(
                step(pair(z, j), w[1][j], DEPTH, physical=physical, mode=mode(arm)), j
            )
    return 4 * (z - 0.5)


def fit(x, y, arm, seed):
    report = {}
    table = []
    enc = None
    if arm == "raw":
        f = x.flatten(1)
    else:
        enc, report["generalized"] = initial(x, y)
        result = (x @ enc).sigmoid().flatten(1)
        if layers(arm):
            gen = torch.Generator().manual_seed(seed)
            for j in range(DEPTH):
                state = pair(result, j)
                if arm == "random":
                    pars = 0.5 * torch.randn(
                        (8 * WIDTH, 3), generator=gen, dtype=x.dtype
                    )
                else:
                    pars, info = transfer(state, y, arm)
                    report[str(j)] = info
                table.append(pars)
                result = unpair(step(state, pars, DEPTH, mode=mode(arm)), j)
        f = 4 * (result - 0.5)
    head = readout(f, y)
    return (enc, table, head), report


def predict(x, weights, arm, physical=False):
    z = features(x, weights, arm, physical)
    h, b = weights[2]
    return z @ h + b
