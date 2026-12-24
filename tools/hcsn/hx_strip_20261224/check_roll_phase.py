"""Repeated-trigger verification, sensitivity to initial writes, and inverse stress."""

import argparse
import json
from pathlib import Path

import numpy as np
import torch

from roll_phase import run, initial, critical, array_step


def derivative(burst):
    torch.manual_seed(164)
    x = torch.randn(1, 13, 2, dtype=torch.double) * 0.3
    gain, ad, offset = (9.0, 16.0, 0.25) if burst else (9.0, 0.0, 0.0)
    if burst:
        x[:, :2] += 7
    else:
        x[:, :4] += 5
        x[:, 8:12] -= 5
    k = torch.tensor([gain, ad, offset], dtype=torch.double, requires_grad=True)
    x.requires_grad_()
    start = initial(x[:, 0], burst)

    def evaluate(d, p):
        y, s, t = run(d, start, gain=p[0], adapt=p[1], offset=p[2])
        return torch.cat([y.flatten(), s.flatten(), t.flatten()])

    objective = torch.randn_like(evaluate(x, k))
    direction = torch.randn_like(x)
    vector = torch.randn_like(k)
    a, b = torch.autograd.grad(evaluate(x, k) @ objective, (x, k))
    slope = (a * direction).sum() + b @ vector
    eps = 1e-5
    vals = [
        evaluate(x.detach() + j * eps * direction, k.detach() + j * eps * vector) @ objective
        for j in (-2, -1, 1, 2)
    ]
    diff = (vals[0] - 8 * vals[1] + 8 * vals[2] - vals[3]) / (12 * eps)
    assert float((slope - diff).abs()) < 3e-7
    u, s, t = run(x.detach(), start, gain=gain, adapt=ad, offset=offset)
    d, st, v = run(u, start, gain=gain, adapt=ad, offset=offset, inverse=True)
    assert torch.equal(st, s) and torch.equal(t, v)
    z = tuple(start.numpy())
    error = []
    for i, drive in enumerate(x.detach().unbind(1)):
        m, z = array_step(drive.numpy(), z, gain, ad, offset)
        error.append(float(abs(u[:, i].numpy() - m).max()))
    assert max(error) < 1e-11
    return dict(
        burst=burst,
        derivative=float(slope),
        difference=float((slope - diff).abs()),
        inverse=float((d - x.detach()).abs().max()),
        array=max(error),
    )


def repeat():
    rng = torch.Generator().manual_seed(818)
    base = torch.rand((14, 128, 4), generator=rng, dtype=torch.double) * 0.004 - 0.002
    base[:, 0:2] += 8
    base[:, 64:66] += 8
    start = initial(base[:, 0], True)
    kwargs = dict(gain=9.0, adapt=16.0, offset=0.25)
    m, s, t = run(base, start, **kwargs)
    for i in (0, 64):
        assert t[:, i + 1 : i + 9, :, 0].min() > 0.10 and t[:, i + 3 : i + 7, :, 1].min() > 0.1
        assert t[:, i + 12 : i + 64, :, 0].max() < -0.1
    u, a, _ = run(base[:, :17], start, **kwargs)
    v, b, _ = run(base[:, 17:], a, **kwargs)
    assert torch.equal(s, b) and torch.equal(torch.cat((u, v), 1), m)
    rec, _, _ = run(m, start, **kwargs, inverse=True)
    assert float((rec - base).abs().max()) < 1e-7
    # The closed-form inverse needs finite unsaturated messages.
    for y in (torch.ones_like(m), torch.full_like(m, float("nan"))):
        try:
            run(y, start, inverse=True)
        except ValueError:
            continue
        raise AssertionError("invalid observation")
    return dict(
        peak=float(t[..., 0].max()),
        j=float(t[..., 1].max()),
        inverse=float((rec - base).abs().max()),
    )


def probes():
    vals = []
    for gain in (0.15, critical(), 9.0):
        d = torch.zeros(1, 100, 1, dtype=torch.double, requires_grad=True)
        z = run(d, gain=gain)[0]
        assert not z.count_nonzero() and not run(d.detach().float(), gain=gain)[0].count_nonzero()
        row = torch.autograd.grad(z[0, -1, 0], d)[0].flatten()
        vals.append([gain, float(row[0]), float(row.abs().sum())])
    assert abs(vals[0][1]) < 1e-25 and abs(vals[1][1]) > 0.1 and abs(vals[2][1]) > 1e25
    records = []
    for length in (8, 32, 128, 512):
        d = torch.full((1, length, 1), 0.05, dtype=torch.double)
        d[:, :4] += 7
        d.requires_grad_()
        y = run(d)[0]
        row = torch.autograd.grad(y[0, -1, 0], d)[0].flatten()
        assert row.abs().sum() < 6.2
        records.append([length, float(row[0]), float(row.abs().sum())])
    return dict(unwritten=vals, held=records)


def valid():
    g = torch.Generator().manual_seed(5147)
    x = torch.rand(2, 36, 1, dtype=torch.double, generator=g) * 0.5 - 0.25
    for t in (0, 8, 23, 28):
        x[:, t : t + 4] += 7 if t in (0, 23) else -7
    x.requires_grad_()

    def path(t):
        return run(t)[0]

    matrix = torch.autograd.functional.jacobian(path, x, vectorize=True).reshape(x.numel(), -1)
    gain = float(torch.linalg.matrix_norm(matrix, ord=torch.inf))
    assert gain < 6.2
    msg = path(x)
    back, _, _ = run(msg, inverse=True)
    err = float((back - x).detach().abs().max())
    assert err < 1e-6
    saturations = int((run(x.detach().float())[0].abs() == 1).sum())
    return dict(gain=gain, inverse=err, fp32_saturated=saturations)


def measure():
    return dict(
        bp=[derivative(False), derivative(True)], repeat=repeat(), probes=probes(), protocol=valid()
    )


def compare(x, y):
    if x is None or y is None:
        assert x is y
        return
    if isinstance(x, (str, int)):
        assert x == y
        return
    if isinstance(x, dict):
        assert x.keys() == y.keys()
        for k in x:
            compare(x[k], y[k])
    elif isinstance(x, list):
        assert len(x) == len(y)
        for k, v in zip(x, y):
            compare(k, v)
    else:
        assert np.isclose(x, y, atol=2e-7, rtol=2e-6), (x, y)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--save", type=Path)
    args = p.parse_args()
    result = measure()
    print(result)
    if args.save:
        args.save.write_text(json.dumps(result, allow_nan=False) + "\n")
    else:
        compare(result, json.loads(Path("roll_phase_numeric.json").read_text()))
