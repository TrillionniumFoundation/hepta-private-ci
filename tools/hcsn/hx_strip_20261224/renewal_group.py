"""Three adjacent integer counts with C1 probabilities and exact individual marginals."""

import torch
from renewal_exact import prices, payoff
from renewal_job import BIAS, C as c, GAIN as g


def law(m, p):
    # m can be zero. Counts are integers. p is a differentiable [0,1] scalar per group.
    x = m * p
    j = torch.floor(x + 0.5).long()
    d = x - j
    lo = torch.where(j == 0, 0.0, torch.where(j == m, -d, 0.5 * (0.5 - d).square()))
    hi = torch.where(j == m, 0.0, torch.where(j == 0, d, 0.5 * (0.5 + d).square()))
    return j, lo, hi


def distribution(m, p):
    j, lo, hi = law(m, p)
    k = torch.stack(((j - 1).clamp_min(0), j, torch.minimum(j + 1, m)), -1)
    return k, torch.stack((lo, 1 - lo - hi, hi), -1)


def count(m, p, u, mode="smooth"):
    if mode == "pair":
        x = m * p
        return torch.floor(x + u).long()
    if mode == "independent":
        raise ValueError("use a binomial sampler in the independent arm")
    if mode != "smooth":
        raise ValueError(mode)
    j, lo, hi = law(m, p)
    return j - (u < lo).long() + (u >= 1.0 - hi).long()


def variance(x, m):
    return (
        torch.minimum(torch.minimum(x, m - x), x.new_tensor(0.5))
        .clamp_min(0)
        .mul(1.0 - torch.minimum(torch.minimum(x, m - x), x.new_tensor(0.5)).clamp_min(0))
    )


def advance(b, r, n, v, tape, mode="smooth"):
    s, f = prices(BIAS - v - g * b)
    h = count(r, f, tape[0], mode)
    l = count(n - r, torch.full_like(f, 0.5), tape[1], mode)
    return 0.25 * b + s + c * (h.to(b.dtype) / n), r - h + l


def graph(n, x, kind, save=False):
    if n < 2 or n % 2 or x.dtype != torch.float64 or x.ndim != 1 or not 2 <= x.numel() <= 8:
        raise ValueError("even population, initial value and 1-7 scalar drives required")
    b = x[:1]
    r = torch.full_like(b, n // 2, dtype=torch.long)
    mass = torch.ones_like(b)
    layers = []
    for u in x[1:]:
        s, f = prices(BIAS - u - g * b)
        H, P = distribution(r, f)
        L, Q = distribution(n - r, torch.full_like(f, 0.5))
        weights = P[:, :, None] * Q[:, None, :]
        # Prune zero probability branches. At a deterministic endpoint in p the
        # one-sided derivative in p can be nonzero. Inputs here have finite x
        # and p strictly between 0 and 1.
        ids, h, l = (weights > 0).nonzero(as_tuple=True)
        w = weights[ids, h, l]
        if save:
            layers.append((b, r, mass, P, Q, H, L, ids, h, l, w))
        mass = mass[ids] * w
        b = 0.25 * b[ids] + s[ids] + c * (H[ids, h].double() / n)
        r = r[ids] - H[ids, h] + L[ids, l]
    y = payoff(b, r.double() / n, kind)
    assert abs(float(mass.sum().detach()) - 1.0) < 2e-10
    if save:
        return layers, b, r, y
    return mass @ y


@torch.no_grad()
def adjoint(n, x, kind):
    # Forward differences over H, independent of the AD implementation.
    from renewal_job import fields

    layers, b, r, value = graph(n, x, kind, True)
    size = len(b)
    slope = torch.ones_like(b) if kind == "b" else 2 * b - 0.3 * r.double() / n
    result = []
    for frame, u in zip(reversed(layers), x[1:].flip(0), strict=True):
        b, r, mass, P, Q, H, L, ids, h, l, w = frame
        _, f, sx, fx = fields(BIAS - u - g * b)
        v = torch.zeros((len(b), 3, 3), dtype=x.dtype, device=x.device)
        v[ids, h, l] = value
        # A missing term has zero mass and zero derivative.
        v = (v * Q[:, None, :]).sum(2)
        k = H[:, 1]
        d = r * f - k
        weight = torch.where(k == 0, 0.0, torch.where(k == r, 1.0, 0.5 - d))
        change = weight * (v[:, 1] - v[:, 0]) + (1 - weight) * (v[:, 2] - v[:, 1])
        db = torch.zeros_like(b).index_add_(0, ids, w * slope)
        du = -sx * db - r.double() * fx * change
        result.append(float(du @ mass))
        slope = 0.25 * db + g * du
        value = (v * P).sum(1)
    result.append(float(slope[0]))
    return size, float(value[0]), torch.tensor(result[::-1], dtype=x.dtype)
