"""Test the cold C1 contact on its thresholds, tiny drives and actual boundary wire."""

from pathlib import Path
from hashlib import sha256
import json, math
import torch
from cold_contact import onset, clock, mean, encode, read, net_drive
from quotes import GAMMA, Q0
from stochastic_clock import MU, SIGMA, PERIOD
from abandonment import rate


def contact(tau, rng):
    z = torch.linspace(-2.0, 2.0, 65537, requires_grad=True)
    h = onset(z, tau)
    dh = torch.autograd.grad(h.sum(), z)[0]
    ref = rate(z)
    dr = torch.autograd.grad(ref.sum(), z)[0]
    mask = (z <= 0) | (z >= tau)
    assert torch.equal(h[mask], ref[mask]) and torch.equal(dh[mask], dr[mask])
    assert torch.all(h <= ref + 1.0e-14) and dh.min() >= 0
    grid = ref.detach() - h.detach()
    zero = torch.tensor([0.0, tau, 1.0], requires_grad=True)
    levels = onset(zero, tau)
    slopes = torch.autograd.grad(levels.sum(), zero)[0]
    assert float(slopes[0]) == 0 and float(slopes[2]) == 0.5
    eps = torch.pow(10.0, -torch.arange(2.0, 19.0, 2.0))
    old = mean(rate(eps)) / (PERIOD * eps)
    current = mean(onset(eps, tau)) / (PERIOD * eps)
    assert (
        abs(float(old[-1]) - 2 * SIGMA / math.sqrt(2 * math.pi) / PERIOD) < 1.0e-12
        and current[-1] < 1.0e-14
    )
    raw = torch.cat(
        [
            torch.zeros(9),
            torch.tensor([-2.0, 0.0, tau, -1.0, 1.0, 0.0, -0.1, 0.0, 0.0]),
            eps,
            torch.randn(48, generator=rng),
        ]
    )
    x = raw.detach().requires_grad_()
    y = clock(x, tau)[0]
    w = torch.randn(y.shape, generator=rng)
    g = torch.autograd.grad((y * w).sum(), x)[0]
    assert g.isfinite().all() and (g[x <= 0] == 0).all()
    v = torch.randn(x.shape, generator=rng).clamp(-1.0, 1.0)

    def f(s):
        return float((clock(raw + s * v, tau)[0] * w).sum())

    fd = [
        abs((f(t) - f(-t)) / (2 * t) - float(g @ v))
        for t in [1.0e-4, 1.0e-5, 1.0e-6, 1.0e-7]
    ]
    assert fd[-1] < 2.0e-4
    history = None
    frames = []
    for b in x.split(5):
        result, history = clock(b, tau, history)
        frames.append(result)
    seq = torch.cat(frames)
    back = torch.autograd.grad((seq * w).sum(), x)[0]
    assert torch.allclose(seq, y, atol=1.0e-12, rtol=0.0) and torch.allclose(
        back, g, atol=1.0e-11, rtol=0.0
    )
    c2 = 36.0 * math.sqrt(2.0) / tau
    B = 6.0 / tau + 75.0 / 16
    k = SIGMA / math.sqrt(2.0 * math.pi)
    limit = 2 * k * c2 + 2 * (MU + k) * (c2 + B)

    def cumulative(q):
        return mean(onset(q, tau).sum())

    worst = 0.0
    for n in [1, 3, 16, 64]:
        for j in [1.0, tau, 0.01, 1.0e-5, 1.0e-12]:
            q = j * (0.1 + torch.rand(n, generator=rng))
            d = torch.autograd.functional.hessian(cumulative, q, vectorize=True)
            peak = float(torch.linalg.eigvalsh(d).abs().max())
            assert math.isfinite(peak) and peak <= limit
            worst = max(worst, peak)
    return dict(
        tau=tau,
        max_change=float(grid.max()),
        tangent=slopes.tolist(),
        eps=eps.tolist(),
        cold_old=old.tolist(),
        cold_new=current.tolist(),
        derivative_errors=fd,
        chunk_error=float((back - g).abs().max()),
        hessian=worst,
        bound=limit,
    )


def wire(rng):
    u = torch.linspace(-1.5, 1.0, 96).reshape(3, 32).requires_grad_()
    q = (torch.rand(u.shape, generator=rng) * 0.016 + 0.082).requires_grad_()
    H = net_drive(u, q)
    c = clock(H)[0]
    p, _ = encode(u, q)
    z = read(p)
    w = torch.randn(z.shape, generator=rng)
    du, dq = torch.autograd.grad((c * w).sum(), (u, q))
    gu, gq = torch.autograd.grad((z * w).sum(), (u, q))
    errors = [
        float((a.detach() - b.detach()).abs().max())
        for a, b in ((c, z), (du, gu), (dq, gq))
    ]
    assert max(errors) < 1.0e-7
    v = torch.randn(u.shape, generator=rng)
    s = torch.randn(u.shape, generator=rng) * 0.01

    def score(e):
        with torch.no_grad():
            return float((clock(net_drive(u + v * e, q + s * e))[0] * w).sum())

    fd = abs((score(1.0e-6) - score(-1.0e-6)) / 2.0e-6 - float((gu * v + gq * s).sum()))
    assert fd < 1.0e-5
    contact = torch.tensor(0.0, requires_grad=True)
    z = onset(net_drive(contact, contact.new_tensor(Q0)))
    slope = float(torch.autograd.grad(z, contact)[0])
    assert abs(slope - 0.5) < 1.0e-11
    endpoints = net_drive(-GAMMA * torch.tensor([0.1, 0.26]), torch.tensor(Q0))
    return dict(
        quote_error=errors,
        fd=fd,
        threshold_slope=slope,
        rest=int((H <= 0).sum()),
        active=int((H > 0).sum()),
        old_range=endpoints.tolist(),
    )


def run():
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    rng = torch.Generator().manual_seed(187111)
    src = {
        p: sha256(Path(p).read_bytes()).hexdigest()
        for p in (
            "CONTACT_PLAN.md",
            "cold_contact.py",
            "contact_check.py",
            "abandonment.py",
            "../quotes.py",
            "quote_inverse.py",
            "stochastic_clock.py",
        )
    }
    return dict(
        source=src,
        wire=wire(rng),
        contact=[contact(t, rng) for t in [0.125, 0.25, 0.5, 1.0]],
    )


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":"), allow_nan=False))
