"""Exact finite walk at an independent exponential clock, including all resets.

States: interior 1..N-1, UPPER recovery, LOWER recovery. Both reset rows
are probability distributions on the interior. Rates are strictly positive.
"""

import torch
from dual_hit import rates, recover, law, solve2


def green_factors(theta, b, n, lam):
    mu, s = theta.unbind(-1)
    k, g = rates(mu, s, b, n, lam).unbind(-1)
    i = torch.arange(1, n, dtype=s.dtype, device=s.device)
    x = g[..., None]
    z = k[..., None]
    den = (n * x).sinh()
    u = ((n - i) * z).exp() * (i * x).sinh() / den
    v = (-i * z).exp() * ((n - i) * x).sinh() / den
    t = 0.5 * (n * s / (2 * b)).square() / k.cosh()
    return torch.stack([u, v], -1), ((2 * i - n) * z).exp() * den / (
        t[..., None] * x.sinh()
    )


def left_sum(x):
    return x.cumsum(-1)


def right_after(x):
    return torch.cat(
        [x[..., 1:].flip(-1).cumsum(-1).flip(-1), torch.zeros_like(x[..., :1])], -1
    )


def green(x, H, c):
    up, down = H.unbind(-1)
    return c * (down * left_sum(x * up) + up * right_after(x * down))


def restart(a, R):
    return (a[..., None] * R).sum(-2)


def effective(state, R, rho, events):
    return state[..., :-2] + restart((state[..., -2:] + events) * rho, R)


def forward(state, theta, b, gamma, R, lam=0.8):
    """Return terminal law, both expected exit counts, and effective first exits."""
    n = state.size(-1) - 1
    H, c = green_factors(theta, b, n, lam)
    rho = gamma / (gamma + lam)
    active = effective(state, R, rho, 0.0)
    rhs = (active[..., None] * H).sum(-2)
    K = rho[..., None] * (R @ H)
    identity = torch.eye(2, device=K.device, dtype=K.dtype)
    counts = solve2(identity - K.mT, rhs)
    exposure = active + restart(counts * rho, R)
    ending = lam * green(exposure, H, c)
    rest = (state[..., -2:] + counts) * (1 - rho)
    final = torch.cat([ending, rest], -1)
    return final, counts, counts / exposure.sum(-1, keepdim=True)


def decode(state, h, b, gamma, R, lam=0.8, attach=False):
    """Recover the generating law from just the two normalized renewal messages."""
    rho = gamma / (gamma + lam)
    A = effective(state, R, rho, 0.0)
    scale = A.sum(-1, keepdim=True) / (1 - (rho * h).sum(-1, keepdim=True))
    counts = h * scale
    w = (A + restart(counts * rho, R)) / scale
    z, ok, res = recover(h, w, attach=attach)
    theta = law(z, b, state.size(-1) - 1, lam)
    ok = ok & torch.isfinite(theta).all(-1) & (scale[..., 0] > 0)
    return theta, counts, ok, res


def dense(state, theta, b, gamma, R, lam=0.8):
    """Independent full row generator and dense exponential-time resolvent."""
    n = state.size(-1) - 1
    mu, s = theta.unbind(-1)
    dx = 2 * b / n
    r = 0.5 * ((s / dx).square() + mu / dx)
    l = 0.5 * ((s / dx).square() - mu / dx)
    I = torch.eye(n + 1, device=s.device, dtype=s.dtype)
    walk = I[:-2]
    # Row jumps at the interior endpoints enter upper/lower recovery.
    right = torch.cat([walk[1:], I[-2:-1]], 0) - walk
    left = torch.cat([I[-1:], walk[:-1]], 0) - walk
    top = r[..., None, None] * right + l[..., None, None] * left
    end = gamma[..., None] * (torch.nn.functional.pad(R, (0, 2)) - I[-2:])
    left1, right1 = torch.broadcast_tensors(top[..., :1, :], end[..., :1, :])
    Q = torch.cat([top + 0 * right1, end + 0 * left1], -2)
    x = torch.linalg.solve(lam * I - Q.mT, state.unsqueeze(-1)).squeeze(-1)
    counts = torch.stack([x[..., n - 2] * r, x[..., 0] * l], -1)
    return lam * x, counts
