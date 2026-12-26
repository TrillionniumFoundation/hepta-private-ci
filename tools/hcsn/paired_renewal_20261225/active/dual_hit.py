"""Discounted lower and upper first exit observations of a continuous-time grid walk."""

import torch

DISCOUNT = 0.8


def rates(mu, sigma, b, n=32, d=DISCOUNT):
    dx = (2 / n) * b
    ratio = mu * dx / sigma.square()
    k = ratio.atanh()
    g = ((1 + d * (dx / sigma).square()) * k.cosh()).acosh()
    return torch.stack([k, g], -1)


def law(z, b, n=32, d=DISCOUNT):
    k, g = z.unbind(-1)
    nu = d * k.cosh() / (2 * ((g + k) / 2).sinh() * ((g - k) / 2).sinh())
    dx = (2 / n) * b
    return torch.stack([dx * nu * k.tanh(), dx * nu.sqrt()], -1)


def moments(z, w):
    """Return log(E upper, E lower) and analytic Jacobian w.r.t. (k,g)."""
    n = w.shape[-1] + 1
    i = torch.arange(1, n, device=z.device, dtype=z.dtype)
    a = n - i
    k, g = z[..., 0:1], z[..., 1:2]
    den = (n * g).sinh()
    u = (a * k).exp() * (i * g).sinh() / den
    v = (-i * k).exp() * (a * g).sinh() / den
    x = w * u
    y = w * v
    X = x.sum(-1)
    Y = y.sum(-1)
    r = n / (n * g).tanh()
    up = (
        torch.stack([(x * a).sum(-1), (x * (i / (i * g).tanh() - r)).sum(-1)], -1)
        / X[..., None]
    )
    down = (
        torch.stack([-(y * i).sum(-1), (y * (a / (a * g).tanh() - r)).sum(-1)], -1)
        / Y[..., None]
    )
    return torch.stack([X.log(), Y.log()], -1), torch.stack([up, down], -2)


def midpoint(obs, n=32):
    u, v = obs.unbind(-1)
    k = (u.log() - v.log()) / n
    g = (0.5 / (u * v).sqrt()).acosh() * (2 / n)
    return torch.stack([k, g], -1)


def solve2(j, r):
    a, b, c, d = j.flatten(-2).unbind(-1)
    x, y = r.unbind(-1)
    return torch.stack([d * x - b * y, a * y - c * x], -1) / (a * d - b * c)[..., None]


def interior(obs):
    return torch.isfinite(obs).all(-1) & (obs > 0).all(-1) & (obs.sum(-1) < 1)


def recover(obs, w, steps=12, attach=False):
    """Damped log Newton. Invalid observations never count as successful."""
    n = w.size(-1) + 1
    with torch.no_grad():
        valid = interior(obs) & (w >= 0).all(-1) & ((w.sum(-1) - 1).abs() < 1e-10)
        p = torch.where(valid[..., None], obs, 0.25)
        z = midpoint(p, n)
        target = p.log()
        for _ in range(steps):
            value, j = moments(z, w)
            diff = solve2(j, target - value)
            k, g = z.unbind(-1)
            a, b = diff.unbind(-1)
            # Keep both g-k and g+k positive.
            danger = torch.maximum((a - b) / (g - k), (-a - b) / (g + k))
            factor = (0.75 / danger.clamp_min(0.75)).unsqueeze(-1)
            z = z + factor * diff
        value, j = moments(z, w)
        residual = (value - target).abs().amax(-1)
        valid = (
            valid
            & (residual < 1e-10)
            & (z[..., 1] > z[..., 0].abs())
            & torch.isfinite(z).all(-1)
        )
    if attach and torch.is_grad_enabled():
        if not valid.all():
            raise ArithmeticError("singular or unconverged hit inverse")
        for _ in range(2):
            value, j = moments(z, w)
            z = z + solve2(j, obs.log() - value)
    return z, valid, residual


def active(m):
    """Mass in order: interior points first, then the two recovery states."""
    x = m[..., :-2]
    total = x.sum(-1, keepdim=True)
    if not bool(
        torch.isfinite(m).all()
        and (m >= 0).all()
        and ((m.sum(-1) - 1).abs() < 1e-10).all()
        and (total > 0).all()
    ):
        raise ValueError("need a probability and active mass")
    return x / total
