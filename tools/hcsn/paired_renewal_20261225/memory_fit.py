"""Write two equilibrium rates into one pair and verify stable-branch sensitivities."""

import json
import math

from scipy.optimize import brentq
import torch

from paired import CENTER, SCALE
from quotes import B0, DQ, Q0, boundary, fields, velocity
from switching import dynamics


def drive(target, rate):
    q = torch.tensor(rate)
    b = boundary(q)

    def difference(x):
        a, p, _ = fields(q, torch.tensor(x), b)
        return float(p - a) - math.sqrt(target)

    x = brentq(difference, 0.0, 0.5, xtol=2e-14)
    return (CENTER + math.log(B0 / b.item()) - x) / SCALE


def fit(low, high):
    if not 0 < low < 0.5 < high < 1:
        raise ValueError("two interior rates across the midpoint required")

    def want(v, k):
        return drive(v, Q0 + DQ * math.tanh(k * (2 * v - 1)))

    def residual(k):
        return want(low, k) - want(high, k)

    endpoints = [residual(0.0), residual(64.0)]
    if endpoints[0] * endpoints[1] > 0:
        return dict(target=[low, high], status="no_bracket", residuals=endpoints)
    k = brentq(residual, 0.0, 64.0, xtol=2e-13)
    u = 0.5 * (want(low, k) + want(high, k))
    m = torch.tensor([2 * low - 1, 2 * high - 1], requires_grad=True)
    x = torch.full_like(m, u, requires_grad=True)
    rate = velocity(x, Q0 + DQ * torch.tanh(k * m))
    dm, du = torch.autograd.grad(rate.sum(), [m, x])
    mult = 0.5 + dm
    keep = bool((mult.abs() < 1).all())
    return dict(
        target=[low, high],
        gain=k,
        drive=u,
        multiplier=mult.tolist(),
        implicit=(du / (1 - mult)).tolist(),
        status="attracting" if keep else "rejected",
        equation_error=float((rate.detach() - torch.tensor([low, high])).abs().max()),
    )


def verify(records):
    k = torch.tensor([r["gain"] for r in records]).repeat_interleave(2)
    u = (
        torch.tensor([r["drive"] for r in records])
        .repeat_interleave(2)
        .requires_grad_()
    )
    s = torch.tensor([-0.3, 0.3]).repeat(len(records)).expand(16, -1)
    path = dynamics(torch.cat([s, u.expand(192, -1)]), k, torch.zeros_like(k))
    final = path[-1, 0]
    bp = torch.autograd.grad(final.sum(), u)[0]
    for j, r in enumerate(records):
        ix = slice(2 * j, 2 * j + 2)
        output = path[-1, 1, ix].detach()
        stationary = torch.tensor(r["implicit"])
        m = 2 * torch.tensor(r["target"]) - 1

        # Equilibrium finite differences holding the branch fixed.
        def solve(delta):
            def root(z):
                q = Q0 + DQ * torch.tanh(torch.tensor(r["gain"] * z))
                return (
                    float(velocity(torch.tensor(r["drive"] + delta), q)) - 0.5 - 0.5 * z
                )

            return torch.tensor(
                [brentq(root, x - 0.015, x + 0.015, xtol=1.0e-13) for x in m.tolist()]
            )

        fd = (solve(1e-5) - solve(-1e-5)) / 2e-5
        r.update(
            held=output.tolist(),
            time_bp=bp[ix].tolist(),
            fd=fd.tolist(),
            hold_error=float((output - torch.tensor(r["target"])).abs().max()),
            bp_error=float((bp[ix] - stationary).abs().max()),
            fd_error=float((fd - stationary).abs().max()),
        )
        if r["hold_error"] > 1e-9 or r["bp_error"] > 1e-6 or r["fd_error"] > 1e-5:
            raise ValueError(r)


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    records = [
        fit(a, b) for a, b in [(0.38, 0.62), (0.36, 0.64), (0.34, 0.66), (0.2, 0.8)]
    ]
    verify([r for r in records if r["status"] == "attracting"])
    print(json.dumps(records, indent=2, allow_nan=False))
