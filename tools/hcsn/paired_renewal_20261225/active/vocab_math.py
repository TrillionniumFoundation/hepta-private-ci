"""Read-in separation and a sufficient scale interval against all output words."""

import math
import numpy as np
import torch
from scipy.optimize import minimize
from torch.nn import functional as F

from abandonment import velocity, transmit, quotes_to_coordinates
from quotes import Q0

POS = 4
MARGIN = 0.25


def activate(u, method, physical=False):
    if method in ("bp", "gelu"):
        return F.gelu(u)
    shift = {"option": 0.0, "option2": 2.0, "option3": 3.0}[method]
    v = u.double() - shift
    f = velocity(v, torch.full_like(v, Q0))
    ref = velocity(v.new_tensor([4.0 - shift]), v.new_tensor([Q0]))
    scale = F.gelu(v.new_tensor([4.0]))[0] / ref[0]
    if physical:
        shape = f.shape
        twins = f.reshape(-1, 1, 1).expand(-1, 1, 2)
        msg, _ = transmit(twins)
        # Opposite phase signs cancel for equal cold-start velocities.
        z = (quotes_to_coordinates(msg) + 0.5).mean(-1).view(shape)
        assert float((z - f).abs().max()) < 1e-10
        f = z
    return (scale * f).to(dtype=u.dtype)


def separate(x):
    """Minimum length including bias. The dual gap is measured after rescaling."""
    data = x.double().numpy()
    a = np.column_stack((data, np.ones(len(data))))
    a[POS:] *= -1
    q = a @ a.T
    result = minimize(
        lambda z: (z @ (q @ z) / 2 - 4 * z.sum(), q @ z - 4),
        np.zeros(len(a)),
        jac=True,
        bounds=[(0, None)] * len(a),
        method="L-BFGS-B",
        options={"ftol": 1e-15, "gtol": 1e-11, "maxiter": 2000},
    )
    dual = result.x
    candidate = a.T @ dual
    lower = float(4 * dual.sum() - candidate @ candidate / 2)
    mn = float((a @ candidate).min())
    if mn <= 0:
        raise ArithmeticError("nonpositive separation")
    candidate *= (4 + 2e-5) / mn
    h = torch.from_numpy(candidate).float()
    gap = float(candidate @ candidate / 2 - lower)
    signs = (x @ h[:-1] + h[-1]).clone()
    signs[POS:] *= -1
    if float(signs.min()) < 4 or not -1e-7 < gap < 2e-4 * (1 + abs(lower)):
        raise ArithmeticError("could not certify separator", float(signs.min()), gap)
    return h, dict(
        dual=lower,
        gap=gap,
        training_separation=float(signs.min()),
        steps=int(result.nit),
    )


def center(v):
    return v - v.mean(-1, keepdims=True)


def bound(
    weights, gamma, beta, y, z, h, *, direction=None, epsilon=1e-5, margin=MARGIN
):
    """For each competitor lower bound the scaled margin by intercept+slope*scale."""
    w = weights.double()
    gamma, beta = gamma.double(), beta.double()
    z, h = center(z.double()), h.double()
    root = math.sqrt(z.shape[1])
    norm = (z.square().mean(1) + epsilon).sqrt()
    if not bool((h > 0).all()):
        raise ValueError("positive response required")
    d = center(w[y] * gamma) if direction is None else center(direction.double())
    d = d / d.norm()

    def advantage(t):
        a = t @ w.T
        return a[..., y, None] - a

    shift = advantage(beta) - margin
    base = advantage(z * gamma)
    plane = (z @ d) / root
    intercept = (
        base
        + torch.where(shift[None, :] >= 0, plane[:, None], norm[:, None])
        * shift[None, :]
    )
    slope = h[:, None] * (advantage(d * gamma) + shift / root)
    intercept[:, y], slope[:, y] = 1.0, 0.0
    pos, neg = slope > 0, slope < 0
    lower = torch.where(pos, -intercept / slope, -torch.inf)
    upper = torch.where(neg, -intercept / slope, torch.inf)
    left = max(0.0, float(lower.max()))
    right = float(upper.min())
    i, j = divmod(int(lower.argmax()), w.size(0))
    k, l = divmod(int(upper.argmin()), w.size(0))
    blocked = int(((slope == 0) & (intercept < 0)).sum())
    value = left + 2e-5 * (1 + left)
    if value > right:
        value = (left + right) / 2
    feasible = bool(
        not blocked and 0 <= left <= value <= right and math.isfinite(value)
    )
    report = dict(
        competitors=int((w.size(0) - 1) * len(z)),
        left=left,
        right=right if math.isfinite(right) else None,
        lower_at=[i, j],
        upper_at=[k, l] if math.isfinite(right) else None,
        zero_blocks=blocked,
        feasible=feasible,
    )
    if not feasible:
        return None, report
    cert = float((intercept + slope * value).min())
    if cert < -1e-10:
        raise ArithmeticError("ray certificate")
    report.update(scale=value, bound=cert)
    return (value * d).float(), report
