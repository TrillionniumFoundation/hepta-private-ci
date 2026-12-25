"""Bistable firing rates, fold tests, slow sweeps and finite-depth gradient growth."""

import json

import mpmath as mp
import torch

from pricing import oracle
from quotes import Q0, DQ, boundary, receive, velocity
from paired import RHO


def fixed_point_original():
    # Independent of the PyTorch finite-interval integral and of any lookup table.
    mp.mp.dps = 65
    zero = mp.mpf(0)
    dq = mp.mpf(".009")
    profile = list(map(mp.mpf, ".08 .02 .6 .27 .09 1 .23".split()))
    b0 = oracle(profile + [mp.mpf(".01"), 1, zero])[0]

    def rate(q, u):
        pars = profile + [q - profile[0], 1]
        b = oracle(pars + [zero])[0]
        x = mp.mpf(".121") - mp.mpf(".086") * u + mp.log(b0 / b)
        if x <= zero:
            return mp.mpf(1)
        _, e, _, g, _ = oracle(pars + [x])
        return max(zero, g * (2 - g) - e / b) ** 2

    q0 = mp.mpf(".09")
    u0 = mp.findroot(lambda u: rate(q0, u) - 0.5, zero)
    vq = mp.diff(lambda q: rate(q, u0), q0)
    vu = mp.diff(lambda u: rate(q0, u), u0)
    critical = 1 / (2 * dq * vq)

    def f(m, u):
        return rate(q0 + dq * mp.tanh(4 * m), u) - mp.mpf(".5") * (1 + m)

    def fm(m, u):
        return mp.diff(lambda t: f(t, u), m)

    roots = []
    for guess in [-0.32, 0.0, 0.32]:
        m = mp.findroot(lambda t: f(t, u0), guess)
        roots.append(
            dict(
                m=float(m),
                rate=float((1 + m) / 2),
                derivative=float(1 + fm(m, u0)),
                residual=float(abs(f(m, u0))),
            )
        )
    folds = []
    for sign in [-1, 1]:
        m, u = mp.findroot((f, fm), (sign * 0.16, -sign * 0.05))
        fmm = mp.diff(lambda t: f(t, u), m, 2)
        fu = mp.diff(lambda t: f(m, t), u)
        folds.append(
            dict(
                m=float(m),
                u=float(u),
                fmm=float(fmm),
                fu=float(fu),
                residual=float(max(abs(f(m, u)), abs(fm(m, u)))),
            )
        )
    if not (
        0 < roots[0]["derivative"] < 1 < roots[1]["derivative"]
        and 0 < roots[2]["derivative"] < 1
        and all(abs(row["fmm"] * row["fu"]) > 0.1 for row in folds)
        and max(r["residual"] for r in roots + folds) < 1e-45
    ):
        raise ValueError("stationary points")
    return dict(
        center_drive=float(u0),
        critical=float(critical),
        vq=float(vq),
        vu=float(vu),
        roots=roots,
        folds=folds,
    )


def dynamics(inputs, gain, start):
    m = start
    phase = torch.zeros_like(m)
    h = torch.zeros_like(m)
    history = []
    for u in inputs:
        v = velocity(u, Q0 + DQ * torch.tanh(gain * m))
        h = 0.5 * h + (RHO / torch.pi) * torch.sin(torch.pi * v) * torch.cos(
            2 * torch.pi * (phase + 0.5 * v)
        )
        phase = (phase + v).remainder(1.0)
        m = 0.5 * m + v - 0.5
        p = boundary(Q0 + DQ * (m + h))
        n = boundary(Q0 + DQ * (m - h))
        history.append(torch.stack([m, v, p, n]))
    return torch.stack(history)


def finite_horizon(study):
    signals = []
    for k in [1.0, study["critical"], 4.0]:
        u = torch.tensor(study["center_drive"], requires_grad=True)
        a = 0.5 + DQ * k * study["vq"]
        path = dynamics(u.expand(64), k, u.new_zeros(()))
        for n in [8, 32, 64]:
            analytic = sum(a**j for j in range(n)) * study["vu"]
            grad = torch.autograd.grad(path[n - 1, 0], u, retain_graph=True)[0].item()
            rel = abs(grad - analytic) / (1 + abs(analytic))
            if rel > 1e-5:
                raise ValueError((k, n, grad, analytic))
            signals.append(
                dict(
                    gain=k,
                    frames=n,
                    multiplier=a,
                    bp=grad,
                    geometric=analytic,
                    relative=rel,
                )
            )
    return signals


@torch.no_grad()
def sweep(study):
    x = torch.linspace(-0.2, 0.2, 161)
    drives = torch.stack([x, x.flip(0)], -1)
    trials = []
    for repeat in (1, 8, 32):
        u = drives.repeat_interleave(repeat, 0)
        out = dynamics(u, 4.0, torch.zeros(2))
        curve = out[repeat - 1 :: repeat]
        a, b = curve[:, 0, 0], curve[:, 0, 1]
        up = int(torch.nonzero(a > 0)[0, 0])
        down = int(torch.nonzero(b < 0)[0, 0])
        area = torch.trapezoid((a - b.flip(0)).abs(), x)
        trials.append(
            dict(
                hold=repeat,
                up=float(x[up]),
                down=float(x.flip(0)[down]),
                loop_area=float(area),
                mean_pressure=curve[:, 0, :].tolist(),
            )
        )
    if not trials[-1]["down"] < 0 < trials[-1]["up"]:
        raise ValueError("no hysteresis")
    trigger = torch.tensor([-0.3, 0.3]).expand(16, 2)
    steady = torch.full((192, 2), study["center_drive"])
    out = dynamics(torch.cat([trigger, steady], 0), 4.0, torch.zeros(2))
    reference = torch.tensor([study["roots"][i]["rate"] for i in (0, 2)])
    if float((out[-1, 1] - reference).abs().max()) > 1.0e-11:
        raise ValueError("failed retention")
    if not torch.isfinite(receive(out[:, 2:])).all():
        raise ValueError("invalid boundaries")
    return dict(
        grid=x.tolist(),
        sweeps=trials,
        held_rates=out[-1, 1].tolist(),
        last_16_quotes=out[-16:, 2:].tolist(),
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    study = fixed_point_original()
    print(
        json.dumps(
            dict(study=study, bp=finite_horizon(study), switch=sweep(study)),
            allow_nan=False,
            separators=(",", ":"),
        )
    )
