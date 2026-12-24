"""Deployment and adjoint tests for corrected small control tables."""

import argparse
import json
from pathlib import Path

import numpy as np
import torch

from roll_cell import compact
from roll_native import native, COMPACT, parameters
from roll_har import output, load, info
from check_roll_paired import read, packet


def reference(d, mode):
    n = COMPACT[mode]
    _, ctrl, q, c = parameters(mode)
    tab = ctrl.double()
    b = d[:, 0] * 0.0
    u = v = b + q
    path = []
    for x in d.unbind(1):
        y = (-0.085 * x.tanh() - 0.015 * b) * (5 * n) + n // 2
        j = (y + 0.5).long()
        t = (y - j).unsqueeze(-1)
        m = tab[j + 1]
        f, h = (
            m + 0.5 * (0.5 - t) ** 2 * (tab[j] - m) + 0.5 * (0.5 + t) ** 2 * (tab[j + 2] - m)
        ).unbind(-1)
        a = 1 - u - v
        b = 0.35 * b + 0.65 * (a * h - c).tanh()
        u, v = v, a * f
        path.append(b)
    return torch.stack(path, 1), torch.stack([b, u, v])


def vjp(mode):
    n = COMPACT[mode]
    assert np.array_equal(compact(n, np.float32)[:, :2], parameters(mode)[1].numpy())
    rng = torch.Generator().manual_seed(1387)
    z = torch.randn((3, 113, 6), generator=rng)
    z[1] *= 5
    d = z.requires_grad_()
    w = torch.randn(z.shape, generator=rng)
    g = torch.randn((3, 3, 6), generator=rng)

    def derivative(x, forward):
        y, h = forward(x)
        v = torch.autograd.grad((y, h), x, (w.to(x), g.to(x)))[0]
        return [a.detach().double() for a in (y, h, v)]

    def stream(x):
        a, s = native(x[:, :61], mode=mode)
        b, h = native(x[:, 61:], state=s, mode=mode)
        return torch.cat([a, b], 1), h

    ref = derivative(d.double(), lambda x: reference(x, mode))
    actual = derivative(d, lambda x: native(x, mode=mode))
    split = derivative(d, stream)
    assert all(torch.equal(a, b) for a, b in zip(actual, split))
    errors = [float((a - b).abs().max()) for a, b in zip(actual, ref)]
    assert max(errors[:2]) < 5e-7 and errors[-1] < 4e-5
    return errors


@torch.no_grad()
def deployment():
    x, y = load()[2]
    models = [
        r for r in read("roll_paired_10")["rows"] if "packet" in r and r["key"].endswith("_roll")
    ]
    results = {}
    for row in models:
        model = packet("roll", row)
        ref = output(model, x)
        assert info(ref, y)["guesses"] == row["guesses"]
        metrics = {}
        for mode in COMPACT:
            # Change the shape of the table only. Keep the trained gain.
            model.arm = mode
            a = output(model, x)
            assert torch.isfinite(a).all()
            metrics[mode] = dict(
                peak=float((a - ref).abs().max()),
                changes=int((a.argmax(1) != ref.argmax(1)).sum()),
                **info(a, y)
            )
        results[row["key"]] = metrics
    return results


def check(doc):
    assert set(doc) == {"bp_roll", "write_roll"}
    prior = {r["key"]: r for r in read("roll_paired_10")["rows"] if "packet" in r}
    labels = read("roll_subjects")["truth"]
    for key, rows in doc.items():
        assert set(rows) == set(COMPACT)
        for mode, v in rows.items():
            z = v["guesses"]
            assert len(z) == len(labels) and set(z) <= set("012345")
            assert sum(x == y for x, y in zip(z, labels)) == v["right"]
            assert sum(x != y for x, y in zip(z, prior[key]["guesses"])) == v["changes"]
            assert 0 <= v["peak"] < np.inf
            print(key, mode, v["right"], v["changes"], v["peak"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--native", action="store_true")
    p.add_argument("--data", action="store_true")
    p.add_argument("--save", type=Path)
    args = p.parse_args()
    if args.native:
        for m in COMPACT:
            print(m, vjp(m))
    if args.data:
        out = deployment()
        if args.save:
            args.save.write_text(json.dumps(out, allow_nan=False) + "\n")
        else:
            old = read("roll_compact")
            for key in out:
                for mode, row in out[key].items():
                    assert row["guesses"] == old[key][mode]["guesses"]
    else:
        out = read("roll_compact")
    check(out)
