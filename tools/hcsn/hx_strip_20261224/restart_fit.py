"""A global residual contraction, deterministic compatible rates and a non-gradient example."""

from fractions import Fraction as Q
from pathlib import Path
import argparse
import json
import numpy as np
import torch
import restart_log as log
from restart_log_box import proof as scalar
from restart_box import hull
from curve_box import K

ALPHA = Q(85, 100) * (1 - Q(57, 100) ** 2)
RHO = Q(57, 100)


def proof():
    rates = scalar()
    m, M, h = Q(983, 1000), Q(2), Q(253, 1000)
    assert Q(rates["integer"]["lower"][0], K) > m
    c, p = hull(128)

    def dev(box):
        return max(abs(Q(v, K) - 1) for v in (box.l, box.h))

    g, k, r = Q(24, 100), Q(25, 100), Q(7, 8)
    lti = max(abs(g - k), abs(g - k * (1 - r) / (1 + r)))
    lip = lti + g * dev(p[1]) + k * dev(c[1])
    assert lip < h
    eta = Q(85, 100)
    neg = 2 * eta * m * M / (M + m) - 1
    pos = eta**2 - 2 * eta / (M + m)
    assert min(neg, pos) > 0
    rho2 = pos * (1 + h * h / neg) / eta**2
    assert rho2 < RHO**2 < Q(1, 2)
    assert ALPHA == eta * (1 - RHO**2)
    lower = m / (1 + h)
    upper = M / (1 - h)
    angle = 1 - 2 * RHO**2
    pl = (angle * lower) ** 2
    assert 1 / (1 - RHO**2) < Q(1218, 1000) ** 2
    return {
        k: float(v)
        for k, v in dict(
            m=m,
            M=M,
            leak=lti,
            lip=lip,
            assumed=h,
            alpha=ALPHA,
            eta=eta,
            neg=neg,
            pos=pos,
            rho2=rho2,
            rho=RHO,
            lower=lower,
            upper=upper,
            angle=angle,
            pl=pl,
            ratio2=1 / (1 - RHO**2),
            noise=ALPHA / (1 - RHO),
        ).items()
    }


def projector(a):
    u, s, v = torch.linalg.svd(a, full_matrices=False)
    if float(s[-1]) <= 1e-10 * float(s[0]):
        raise ValueError("full column rank required")
    return u, (v.T / s) @ u.T


def solve(a, target, steps, initial=None):
    """Only assignment targets and forward residuals are read. Flatten time-major within a sample."""
    q, mat = projector(a.flatten(0, -2))
    coord = q.reshape(*a.shape[:-1], -1)
    value = torch.zeros((q.shape[-1], target.shape[-1]), dtype=torch.double)
    if initial is not None:
        value = q.T @ (a @ initial).flatten(0, -2)
    for _ in range(steps):
        error = log.transmit(coord @ value) - target
        value = value - float(ALPHA) * (q.T @ error.flatten(0, -2))
    return mat @ (q @ value)


def witness():
    # One shared scalar, two frames, one feature. Make the projected residual vanish at zero.
    t = torch.tensor([[1.0], [2.0]], dtype=torch.double)
    r = torch.tensor([[0.2], [-0.1]], dtype=torch.double)
    base = torch.zeros_like(t)
    target = log.transmit(base) - r
    p = torch.tensor(0.0, dtype=torch.double, requires_grad=True)

    def loss(k):
        return 0.5 * (log.transmit(t * k) - target).square().sum()

    fit = solve(t, target, 8)
    f = loss(p)
    grad = float(torch.autograd.grad(f, p)[0])
    shifted = loss(-grad * 0.15)
    assert abs(grad) > 0.001 and shifted < float(f.detach()) and fit.abs().max() < 1e-13
    j = torch.autograd.functional.jacobian(lambda v: log.transmit(v[:, None])[:, 0], base[:, 0])
    assert j[1, 0].abs() > 0.1 and j[0, 1] == 0
    return dict(
        gradient=grad, original=float(f.detach()), candidate=float(shifted), jacobian=j.tolist()
    )


def experiment():
    rng = torch.Generator().manual_seed(35519)
    alpha = float(ALPHA)
    results = []
    for n, d, k in [(4, 4, 2), (17, 6, 3), (97, 8, 2)]:
        x = torch.randn((3, n, d), generator=rng, dtype=torch.double)
        a = x.flatten(0, -2)
        q, v = projector(a)
        h = q.reshape_as(x)
        scale = (3 * n / d) ** 0.5
        for radius in (0.1, 1.0, 15.0, 130.0):
            goal = torch.randn((d, k), generator=rng, dtype=torch.double) * radius * scale
            zero = torch.randn((d, k), generator=rng, dtype=torch.double) * 0.1
            target = log.transmit(h @ goal)
            u = zero
            ratios = []
            for j in range(12):
                residual = log.transmit(h @ u) - target
                next_v = u - alpha * (q.T @ residual.flatten(0, -2))
                factor = float((next_v - goal).norm() / (u - goal).norm())
                if float((u - goal).norm()) > 1e-9:
                    ratios.append(factor)
                u = next_v
            assert max(ratios) < float(RHO) + 1e-6
            z = zero.requires_grad_()
            loss = 0.5 * (log.transmit(h @ z) - target).square().sum()
            grad = torch.autograd.grad(loss, z)[0]
            pl = float(grad.square().sum() / (2 * loss.detach()))
            direction = float(
                (grad * (z.detach() - goal)).sum() / (grad.norm() * (z.detach() - goal).norm())
            )
            assert direction >= 0.3502 - 1e-8
            old = v @ target.flatten(0, -2)
            alternate = v @ log.inverse(target).flatten(0, -2)
            assert (a @ alternate - q @ goal).abs().max() < 1e-8
            with torch.no_grad():
                noise = torch.randn(target.shape, dtype=torch.double, generator=rng) * (
                    0.4 * radius
                )
                noisy = target + noise
                value = u.clone()
                for j in range(24):
                    e = log.transmit(h @ value) - noisy
                    value -= alpha * q.T @ e.flatten(0, -2)
                r = log.transmit(h @ value) - noisy
                normal = (q.T @ r.flatten(0, -2)).norm()
                assert normal < noise.norm() * 1e-5
                assert r.norm() <= 1.218 * noise.norm()
            results.append(
                dict(
                    steps=n,
                    amplitude=radius,
                    ratios=ratios,
                    pl=pl,
                    angle=direction,
                    recovery=float((u - goal).norm() / (zero.detach() - goal).norm()),
                    direct=float((a @ alternate - q @ goal).abs().max()),
                    straight=float((a @ old - q @ goal).abs().max()),
                    error=float(r.norm() / noise.norm()),
                    orthogonal=float(normal / noise.norm()),
                )
            )
            print(n, radius, max(ratios), pl, direction, results[-1]["error"], flush=True)
    return results


if __name__ == "__main__":
    torch.set_num_threads(1)
    ar = argparse.ArgumentParser()
    ar.add_argument("--save", action="store_true")
    ar.add_argument("--full", action="store_true")
    args = ar.parse_args()
    bounds = proof()
    counter = witness()
    print(bounds, counter, flush=True)
    path = Path("restart_fit.json")
    if args.save:
        path.write_text(
            json.dumps(
                dict(bounds=bounds, counter=counter, rows=experiment()), allow_nan=False, indent=2
            )
            + "\n"
        )
    else:
        ref = json.loads(path.read_text())
        assert ref["bounds"] == bounds
        assert np.allclose(ref["counter"]["gradient"], counter["gradient"])
        for v in ref["rows"]:
            assert max(v["ratios"]) < bounds["rho"] and v["pl"] > bounds["pl"]
            assert v["recovery"] < bounds["rho"] ** 12
            assert v["error"] < 1.218 and v["orthogonal"] < 1e-5
        if args.full:
            for u, v in zip(experiment(), ref["rows"], strict=True):
                assert abs(u["recovery"] - v["recovery"]) < 1e-7
