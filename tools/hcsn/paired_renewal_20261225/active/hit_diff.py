"""Implicit differentiation of first exits including active-state dependence."""

from pathlib import Path
from hashlib import sha256
import torch, json
from hit_precision import sample
from dual_hit import moments, rates, law, active, recover, midpoint, solve2
from hit_scale import unit, inverse, quote
from quote_inverse import invert_quotes


def top(a):
    return float(a.detach().abs().max())


def experiment(n):
    mu, s, b, w = sample(n, 128, "dense")
    z = rates(mu, s, b, n).requires_grad_()
    h, j = moments(z, w)
    jac = torch.stack(
        [torch.autograd.grad(q.sum(), z, retain_graph=True)[0] for q in h.unbind(-1)],
        -2,
    )
    assert top(j - jac) < 1e-10
    gen = torch.Generator().manual_seed(71465 + n)

    def noise(x):
        return torch.randn(x.shape, dtype=x.dtype, generator=gen)

    u = noise(z)

    # Vary initial active mass and drivers together.
    def observe(step):
        a = step * 0.2 * u[:, 0] + mu
        d = (s.log() + step * 0.1 * u[:, 1]).exp()
        weights = (w.log() + step * shift).softmax(1)
        known = torch.stack([a, d], -1)
        obs = moments(rates(a, d, b, n), weights)[0]
        q = quote(unit(obs, "odds"))
        y = inverse((invert_quotes(q) / 0.95 + 1) / 2, "odds")
        est, ok, _ = recover(y, weights, attach=True)
        assert ok.all()
        return known, law(est, b, n)

    shift = noise(w)
    t = mu.new_zeros((), requires_grad=True)
    x, y = observe(t)

    def grad(v):
        loss = (v * u).sin().mean()
        a = torch.autograd.grad(loss, t, create_graph=True, retain_graph=True)[0]
        b2 = torch.autograd.grad(a, t, retain_graph=True)[0]
        return [a, b2]

    g2, g3 = grad(y)
    d2, d3 = grad(x)
    with torch.no_grad():
        r = 1e-4
        right, left = [(observe(mu.new_tensor(v))[1] * u).sin().mean() for v in (r, -r)]
        fd = (right - left) / (2 * r)
    # Hold weights fixed. Compare Jacobian inverse with a direct solve for random tangents.
    obs = h.detach().requires_grad_()
    est, ok, _ = recover(obs.exp(), w, attach=True)
    assert ok.all()
    grad_obs = torch.autograd.grad((est * u).sum(), obs)[0]
    check = solve2(j.detach().mT, u)
    center = torch.zeros_like(w)
    center[:, n // 2 - 1] = 1.0
    hc = moments(z.detach(), center)[0].detach()
    assert top(midpoint(hc.exp(), n) - z) < 1e-11
    return dict(
        n=n,
        count=len(s),
        jacobian=top(j - jac),
        condition=float(torch.linalg.cond(j.detach()).max()),
        inverse=top(grad_obs - check),
        parameters=top(x - y),
        direction=float(d2.detach()),
        grad=top(g2 - d2),
        hessian=top(g3 - d3),
        step=r,
        fd=top(fd - g2),
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    q = torch.tensor([[0.0, 0.0, 0.2, 0.8]], dtype=torch.float64)
    try:
        active(q)
    except ValueError:
        pass
    else:
        raise AssertionError("empty active law accepted")
    files = [
        "hit_diff.py",
        "hit_precision.py",
        "hit_scale.py",
        "dual_hit.py",
        "quote_inverse.py",
        "../quotes.py",
        "pair_clock.py",
    ]
    rows = [experiment(n) for n in (32, 64, 128)]
    print(
        json.dumps(
            dict(
                source={p: sha256(Path(p).read_bytes()).hexdigest() for p in files},
                rows=rows,
                empty="rejected",
            ),
            allow_nan=False,
            separators=(",", ":"),
        )
    )
