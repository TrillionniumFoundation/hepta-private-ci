"""Hermite rounding and independent native, analytic and finite difference comparisons."""

import argparse
import json
from pathlib import Path
import numpy as np
import torch
from time import perf_counter as clock
import restart_native as n
import restart_wire as w
import restart_log as l
import restart_table as grid


def oracle(x, s, rates, mode, simple):
    obs = w.aligned(x[:, 0])
    h, m = s
    g, k, r = rates
    rows = []
    for a in x.unbind(1):
        d = a + h
        if mode == "tanh":
            z = q = d.tanh()
        else:
            z = w.normalize(w.boundary(d))
            q = l.coordinate(d) if mode == "q" else z
        if simple:
            c0, p0 = n.constants()[1][32, 2:]
            c, p = z * c0, z * p0
        else:
            c, p = obs(w.denormalize(z))
        m = r * m + (1 - r) * c
        h = g * p - k * m
        rows.append(q)
    return torch.stack(rows, 1), torch.stack((h, m))


def sample():
    torch.set_num_threads(1)
    start = clock()
    n.binary()
    load = clock() - start
    rng = torch.Generator().manual_seed(30013)

    def rand(*s):
        return torch.randn(*s, dtype=torch.double, generator=rng)

    rows = []
    for kind, simple in (("q", False), ("q", True), ("z", False), ("z", True), ("tanh", True)):
        for length, d, mag in [
            (1, 4, 0.8),
            (8, 7, 0.1),
            (11, 1, 2.0),
            (24, 8, 16.0),
            (5, 21, 125.0),
        ]:
            x = (mag * rand(2, d, length)).transpose(1, 2)
            s = rand(2, 2, d) * 0.05
            r = x.new_tensor([0.24, 0.25, 0.875])
            a, b = rand(*x.shape), rand(*s.shape)

            def fn(z):
                return n.run(z[0], kind, z[1], z[2], simple=simple)

            def target(y, t):
                return (y * a).sum() + (b * t).sum()

            def eval_grad(f):
                z = tuple(v.detach().requires_grad_() for v in (x, s, r))
                v = f(z)
                return [*v, *torch.autograd.grad(target(*v), z)]

            exact = eval_grad(lambda z: oracle(*z, kind, simple))
            test = eval_grad(fn)
            diff = [(u - v).abs().max().item() for u, v in zip(exact, test)]
            assert max(diff[:2]) < 1e-7 and max(diff[2:]) < 2e-5, (kind, length, d, diff)
            path = (rand(*x.shape), rand(*s.shape), 0.05 * rand(*r.shape))
            val = lambda k: float(target(*fn([v + k * t for v, t in zip((x, s, r), path)])))
            analytic = sum(float((u * v).sum()) for u, v in zip(path, test[2:]))
            step = 2e-6
            fd = abs((val(step) - val(-step)) / (2 * step) - analytic) / max(1.0, abs(analytic))
            assert fd < 5e-5, (kind, mag, fd)
            cycle = None
            if kind == "q":
                restored, tail = n.run(test[0].detach(), "read", s, r, simple)
                cycle = float((restored - x).abs().max())
                assert cycle < 1e-10 and (tail - test[1]).abs().max() < 1e-11
            rows.append(
                dict(
                    code=kind,
                    simple=simple,
                    time=length,
                    width=d,
                    mag=mag,
                    diff=diff,
                    fd=fd,
                    cycle=cycle,
                )
            )
    long = []
    for mag in (0.2, 1.0, 32.0, 256.0):
        x = rand(3, 4096, 8) * mag
        y, tail = n.run(x)
        z, check = n.run(y, "read")
        assert abs(z - x).max() < 1e-10
        left, h = n.run(x[:, :1200])
        right, s = n.run(x[:, 1200:], state=h)
        assert torch.equal(y, torch.cat((left, right), 1)) and torch.equal(tail, s)
        long.append(
            dict(mag=mag, delta=float(abs(z - x).max()), carry=float(abs(check - tail).max()))
        )
    x = rand(3, 23, 4)
    seed = rand(2, 3, 4)
    p = rand(*x.shape)
    last = rand(*seed.shape)

    def replay(chunk):
        a = x.clone().requires_grad_()
        h = seed.clone().requires_grad_()
        r = a.new_tensor([0.24, 0.25, 0.875], requires_grad=True)
        pre = h
        results = []
        for piece in a.split(chunk, 1):
            y, pre = n.run(piece, state=pre, rates=r)
            results.append(y)
        loss = (torch.cat(results, 1) * p).sum() + (pre * last).sum()
        return torch.autograd.grad(loss, (a, h, r))

    split = [float((a - b).abs().max()) for a, b in zip(replay(6), replay(23))]
    assert max(split) < 1e-11
    stress = torch.linspace(-300, 300, 20001, dtype=torch.double).view(-1, 1, 1)
    z, t = n.run(stress)
    assert (z - l.coordinate(stress)).abs().max() < 1e-11
    for bad in (
        lambda: n.run(x[:, :0]),
        lambda: n.run(x + float("nan")),
        lambda: n.run(x, "bogus"),
        lambda: n.run(x, state=x),
        lambda: n.run(x, rates=x.new_tensor([1.0, 2.0, 1.0])),
        lambda: n.run(x, "tanh"),
        lambda: n.run(x.clone().requires_grad_(), "read"),
    ):
        try:
            bad()
        except ValueError:
            continue
        raise AssertionError("native guard")
    return dict(rows=rows, compile=load, split=split, long=long)


def verify(data):
    assert len(data["rows"]) == 25 and len(data["long"]) == 4
    diffs = np.max([r["diff"] for r in data["rows"]], 0)
    fd = max(r["fd"] for r in data["rows"])
    assert max(diffs[:2]) < 1e-7 and max(diffs[2:]) < 2e-5 and fd < 5e-5
    assert max(data["split"]) < 1e-11
    print("reference", diffs, "fd", fd, "split", data["split"], "long", data["long"])


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--save", action="store_true")
    a.add_argument("--native", action="store_true")
    opts = a.parse_args()
    doc = grid.run()
    assert json.loads(Path("restart_table.json").read_text()) == doc
    assert max(e["value"] for e in doc["errors"]) < 2.5e-9
    assert max(e["slope"] for e in doc["errors"]) < 5e-7
    dest = Path("restart_native.json")
    if opts.save or opts.native:
        v = sample()
        verify(v)
        if opts.save:
            dest.write_text(json.dumps(v, indent=2, allow_nan=False) + "\n")
    verify(json.loads(dest.read_text()))
