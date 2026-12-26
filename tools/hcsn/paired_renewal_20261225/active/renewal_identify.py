"""Recover motion, censor flat pressure observations, then identify shared affine columns."""

import torch
from renewal_hit import decode, forward
from hit_scale import read, inverse
from contract_table import DENSITY, START, CELLS
from hit_label import table


def trace(price):
    obs = inverse(read(price), "odds")
    b = price.new_tensor(1.0)
    gamma = price.new_tensor([1.6, 1.6])
    state = price.new_zeros((len(price), 12, 33))
    state[..., 15] = 1.0
    R = state[0, :2, :31].clone()
    law = []
    residual = mass = 0.0
    for h in obs.unbind(1):
        param, _, ok, err = decode(state, h, b, gamma, R)
        if not bool(ok.all()):
            raise ArithmeticError((len(law), int((~ok).sum()), float(err.max())))
        residual = max(residual, float(err.max()))
        state = forward(state, param, b, gamma, R)[0]
        total = state.sum(-1, True)
        mass = max(mass, float((total - 1).abs().max()))
        state = state / total
        law.append(param)
    mu, s = torch.stack(law, 1).unbind(-1)
    r = torch.cat([0.5 * (1 + mu / 1.1), (s - 0.35) / 0.45], -1)
    return r, dict(residual=residual, mass=mass, min=float(r.min()), max=float(r.max()))


def invert(r, co):
    # Omit a margin around the zero plateau and the nearly saturated end.
    assert torch.isfinite(r).all() and ((co[1:, 0] - co[:-1, 0]) > 0).all()
    minimum, maximum = 1e-4, 0.968
    keep = (r > minimum) & (r < maximum)
    q = r.clamp(minimum, maximum)
    h = (q / (1 - q)).sqrt()
    i = (torch.searchsorted(co[:, 0].contiguous(), h) - 1).clamp(0, CELLS - 1)
    a, b, c, d = co[i].unbind(-1)
    u = ((h - a) / b).clamp(0, 1)
    for _ in range(4):
        delta = h - (a + u * (b + u * (c + u * d)))
        slope = b + u * (2 * c + 3 * u * d)
        assert (slope > 0).all()
        u = (u + delta / slope).clamp(0, 1)
    derivative = DENSITY * (b + u * (2 * c + 3 * u * d)) * 2 * h * (1 - q).square()
    z = (START + (u + i) / DENSITY) / 0.75
    err = (table(0.75 * z, co) - q).abs()
    meta = dict(
        available=keep.sum((0, 1)).tolist(),
        low=int((r <= minimum).sum()),
        high=int((r >= maximum).sum()),
        outside=int(((r < 0) | (r > 1)).sum()),
        error=float(err[keep].max()),
        gaps=int(((err > 1e-10) & keep).sum()),
    )
    return z, keep, derivative, meta


def design(x):
    a = x.flatten(0, 1)
    return torch.cat([a, a.new_ones((len(a), 1))], -1)


def solve(x, z, mask, slope, weighted):
    a = design(x)
    omega = mask.to(a) * (slope if weighted else 1.0)
    omega = omega.flatten(0, 1).T
    X = omega[..., None] * a
    Y = omega * z.flatten(0, 1).T
    fit = torch.linalg.lstsq(X, Y[..., None], driver="gelsd", rcond=1e-12)
    w = fit.solution[..., 0].T.contiguous()
    assert torch.isfinite(w).all()
    e = (X @ fit.solution).squeeze(-1) - Y
    sig = fit.singular_values
    index = (fit.rank - 1).clamp_min(0)
    last = sig.gather(1, index[:, None]).squeeze(1)
    assert (fit.rank > 0).all()
    return w, dict(
        rank=fit.rank.tolist(),
        condition=(sig[:, 0] / last).tolist(),
        min_singular=last.tolist(),
        residual=float(e.abs().max()),
        rms=float(e.square().mean().sqrt()),
    )


def collision(x, w, co):
    """Two solutions with the same observed affine drives, even including plateaus."""
    a = design(x)
    if len(a) >= a.size(-1):
        raise ValueError("need fewer than 71 rows")
    vec = torch.linalg.svd(a, full_matrices=True).Vh[-1]
    other = w.clone()
    other[:, 0] += vec
    error = float((a @ other - a @ w).abs().max())
    response = float(
        (table(0.75 * (a @ other), co) - table(0.75 * (a @ w), co)).abs().max()
    )
    gap = float((other - w).norm())
    assert error < 1e-10 and response < 1e-10 and gap > 0.99
    return dict(affine=error, rate=response, distance=gap)
