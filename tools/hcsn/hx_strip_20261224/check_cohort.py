"""Independent cumulative incidence replay, temporal refinement and real reverse pass checks."""

import json

import numpy as np
import torch
from torch.func import functional_call

from killed import Killed, check
from cohort import Table, SmoothTable, Direct, evolve
from cohort_fit import Cascade


def cumulative(drives, refine):
    """Discretize the cumulative Volterra equation, without forward survival differences."""
    from math import tanh

    op = Killed()
    dt = 0.1 / refine
    D = 2 * refine
    decay = 0.35 ** (1 / refine)
    clock = [0.0]
    distance = [0.2]
    mass = [1.0]
    counts = [0.0]
    rest = op.moments(0.0, 0.2)
    out = []
    b = 0.0
    for i, d in enumerate(np.repeat(drives, refine), 1):
        t = clock[-1] + dt * (1 + 0.7 * tanh(float(d) + 4 * b))
        values = op.moments(t - np.array(clock), np.array(distance))
        total = np.asarray(mass) @ values
        M = np.asarray(mass) @ (1 - values[:, 0])
        R = M - counts[max(0, i - D - 1)]
        src = 8 * (total[1] - rest[1]) + 6 * (total[2] + R - rest[2])
        b = decay * b + (1 - decay) * 0.135 * tanh(src)
        release = counts[i - D] - counts[i - D - 1] if i > D else 0.0
        out.append([b, R, M, total[0], M - counts[-1], release])
        clock.append(t)
        distance.append(0.2 - b)
        mass.append(release)
        counts.append(M)
    return np.asarray(out)[refine - 1 :: refine]


def check_gradients(smooth=True, h=2e-6):
    torch.manual_seed(319)
    previous = torch.get_default_dtype()
    torch.set_default_dtype(torch.float64)
    try:
        model = Cascade(2, "dual", 3, width=3)
        if smooth:
            model.transport.fields = SmoothTable()
        p = dict(model.named_parameters())
        x = torch.randn(2, 8, 2, requires_grad=True)
        weight = torch.randn(2, 3)
        args = [x] + list(p.values())

        def objective():
            return (functional_call(model, p, (x,)) * weight).mean()

        g = torch.autograd.grad(objective(), args)
        errors = {}
        with torch.no_grad():
            for name, v, exact in zip(["drive"] + list(p), args, g):
                numeric = torch.empty_like(v)
                for i in range(v.numel()):
                    value = v.view(-1)[i].item()
                    v.view(-1)[i] = value + h
                    high = objective()
                    v.view(-1)[i] = value - h
                    low = objective()
                    v.view(-1)[i] = value
                    numeric.view(-1)[i] = (high - low) / (2 * h)
                errors[name] = float(abs(exact - numeric).max())
                if exact.norm() == 0 or not exact.isfinite().all():
                    raise ArithmeticError(name)
        return dict(total=sum(x.numel() for x in args), max_errors=errors, step=h)
    finally:
        torch.set_default_dtype(previous)


def check_law():
    torch.set_num_threads(1)
    rng = np.random.default_rng(8192)
    drives = np.stack([np.zeros(8), np.full(8, 2.0), np.tile([-1.0, 1.0], 4), rng.normal(size=8)])
    batch = torch.from_numpy(drives[:, :, None])
    b, state, tr = evolve(Direct(), batch, diagnose=True)
    levels = [1, 2, 4, 8, 16, 32, 64]
    series = [np.stack([cumulative(row, k) for row in drives]) for k in levels]
    ref = series[0]
    tr = tr[:, :, 0].numpy()
    obs = np.stack(
        [tr[..., 7], tr[..., 1], tr[..., 2].cumsum(1), tr[..., 0], tr[..., 2], tr[..., 3]], -1
    )
    mismatch = float(abs(obs - ref).max())
    errors = []
    for k, v, w in zip(levels, series, series[1:]):
        errors.append(
            dict(
                dt=0.1 / k,
                b=float(abs(v[..., 0] - w[..., 0]).max()),
                cumulative=float(abs(v[..., 2] - w[..., 2]).max()),
                refractory_left=float(abs(v[..., 1] - w[..., 1]).max()),
            )
        )
    if (
        mismatch > 1e-11
        or errors[-1]["b"] > errors[0]["b"] / 10
        or errors[-1]["cumulative"] > errors[0]["cumulative"] / 10
    ):
        raise ArithmeticError((mismatch, errors))
    x = torch.from_numpy(rng.normal(size=(64, 16, 8)))
    x[:4, :, 0] = torch.tensor([-100.0, 100.0, -0.01, 0.01])[:, None]
    exact = end = None
    panels = []
    for f in [Direct(), Table(192, 48), Table(384, 96), Table(), SmoothTable()]:
        raw, last, trace = evolve(f, x, diagnose=True)
        if exact is None:
            exact = raw
            end = trace
        a, s, _ = evolve(f, x[:, :5])
        c, t, _ = evolve(f, x[:, 5:], state=s)
        torch.testing.assert_close(torch.cat([a, c], 1), raw, rtol=0, atol=0)
        for want, got in zip(last, t):
            torch.testing.assert_close(want, got, rtol=0, atol=0)
        changed = x.clone()
        changed[:, 6:] *= -3
        torch.testing.assert_close(evolve(f, changed)[0][:, :6], raw[:, :6], rtol=0, atol=0)
        mass = float((trace[..., 0] + trace[..., 1] - 1).abs().max())
        terms = trace[..., :4]
        if terms.min() < -1e-12 or mass > 1e-11 or last.weight.min() < -1e-12:
            raise ArithmeticError("negative mass or probability leak")
        if not torch.allclose(trace[:, 3:, :, 3], trace[:, 1:-2, :, 2], atol=1e-12, rtol=0):
            raise ArithmeticError("delay alignment")
        panels.append(
            dict(
                kind=type(f).__name__,
                shape=list(f.bank.shape[2:]) if isinstance(f, Table) else None,
                mass_error=mass,
                max_boundary_error=float((raw - exact).abs().max()),
                max_incidence_error=float((trace[..., 2] - end[..., 2]).abs().max()),
                max_refractory_error=float((trace[..., 1] - end[..., 1]).abs().max()),
                min_mass=float(terms.min()),
            )
        )
    if panels[-1]["max_boundary_error"] > 2e-4:
        raise ArithmeticError(panels)
    # Endogenous release distance changes with the boundary. Clamp to separate the feedback.
    y, _, _ = evolve(Direct(), x, "open")
    if (y - exact).abs().max() < 1e-4:
        raise ArithmeticError("feedback disconnected")
    return dict(
        semigroup=check(),
        paired_replay=mismatch,
        trace_points=int(x.numel()),
        mesh=errors,
        table=panels,
        chunk_equal=True,
        causal=True,
        delay_equal=True,
        max_feedback_change=float((y - exact).abs().max()),
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    obs = check_law()
    obs["bilinear"] = [check_gradients(False, h) for h in (2e-6, 1e-7)]
    obs["gradient"] = check_gradients()
    print(json.dumps(obs, indent=2, allow_nan=False))
    if max(obs["gradient"]["max_errors"].values()) > 1e-6:
        raise ArithmeticError("reverse pass")
