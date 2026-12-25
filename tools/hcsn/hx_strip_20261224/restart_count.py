"""A wider cost law retains a strictly informative physical restart rate."""

import argparse
import json
from pathlib import Path
import numpy as np
import torch
import restart_wire as w
from restart import scalar, participation
from restart_box import Contract, Q, WIDTH, SPAN, CENTER


def reserve(a, width):
    b = w.constants()[2]
    edge = width * (1 - b / 2)
    u = a.clamp(min=0.0, max=edge)
    y = 2 * u / (1 + torch.sqrt(1 - (2 * b / width) * u))
    return torch.where(a >= edge, (a - width / 2) / (1 - b), y.square() / (2 * width))


def observations(d, width):
    """Return optimal threshold, eventual expected count and conditional extension probability."""
    t, o, b, *_ = w.constants()
    a = w.incentive(d)
    r = reserve(a, width)
    B = t.base + t.slope * r
    ell = ((a + b * r) / width).clamp(0.0, 1.0)
    mean = 1 / (1 - w.PROB * ell)
    return B, mean, ell


def inverse_count(n, width):
    if not bool(((n > 1) & (n < 1 / (1 - w.PROB))).all()):
        raise ValueError("inactive or saturated count")
    b = w.constants()[2]
    ell = (1 - n.reciprocal()) / w.PROB
    y = width * ell * (1 - 0.5 * b * ell)
    u = (y - w.A0) / w.SPAN
    if not bool((u.abs() < 1).all()):
        raise ValueError("unreachable count")
    return torch.atanh(u)


def study(width):
    t, op, b, *_ = w.constants()
    grid = torch.linspace(-4.0, 4.0, 4097, dtype=torch.double, requires_grad=True)
    B, N, ell = observations(grid, width)
    delta = torch.autograd.grad(B.sum(), grid, retain_graph=True)[0]
    freq = torch.autograd.grad(N.sum(), grid)[0]
    a = w.A0 + w.SPAN * np.tanh(grid.detach().numpy())
    q = scalar(a, b, width)
    p = participation(a + b * q, width)
    assert np.max(abs(t.base + t.slope * q - B.detach().numpy())) < 2e-15
    expected_freq = (
        (w.PROB / (1 - w.PROB * p) ** 2)
        * w.SPAN
        * (1 - np.tanh(grid.detach().numpy()) ** 2)
        / (width * (1 - b * p))
    )
    expected_freq[p >= 1] = 0.0
    assert np.max(abs(expected_freq - freq.numpy())) < 1e-13
    # Contract guards are valid on a larger interval than needed, checked in restart_box.
    t.contract(float(max(q)))
    mid = len(q) // 2
    mask = ell < 1
    diff = (inverse_count(N[mask], width) - grid[mask]).detach().numpy()
    positions = [0, 1024, 1792, 2048, 2560, 3072, 4096]
    sample = [[float(v[k].detach()) for v in (grid, B, N, ell, delta, freq)] for k in positions]
    result = dict(
        width=width,
        threshold=width * (1 - b / 2),
        saturated=int((~mask).sum()),
        n=len(grid),
        recovery=float(abs(diff).max()),
        mid=float(delta[mid]),
        minimum=float(freq.min()),
        sample=sample,
    )
    assert result["recovery"] < 5e-12
    return result


def sequence(n):
    # Global count-parameter gradient check on a common fixed batch.
    torch.manual_seed(23720)
    d = torch.randn(n, dtype=torch.double, generator=torch.Generator().manual_seed(937)).clamp(
        -2, 2
    )
    p = torch.tensor(0.9, dtype=torch.double, requires_grad=True)
    width = 0.028

    def loss(v):
        B, N, _ = observations(d * v, width)
        target = 1.3 + 0.2 * d
        return (N - target).square().mean()

    value = loss(p)
    grad = float(torch.autograd.grad(value, p)[0])
    diff = (float(loss(0.900001)) - float(loss(0.899999))) / 2e-6
    return dict(loss=float(value.detach()), grad=grad, fd=diff)


def mean_cost(total):
    rng = np.random.default_rng(8053)
    rows = []
    for a in (-2.0, -0.5, 0.0, 0.8, 2.0):
        B, N, ell = observations(torch.tensor(a, dtype=torch.double), 0.028)
        p = w.PROB * float(ell)
        val = []
        for size in [16, 256, 4096]:
            # Independent geometric counts via the negative-binomial sum.
            x = 1 + rng.negative_binomial(size, 1 - p, size=total) / size
            z = torch.tensor(x, dtype=torch.double)
            pred = (1 - z.reciprocal()) / w.PROB
            legal = (pred > 0) & (pred < 1)
            h = 0.028 * pred * (1 - 0.5 * w.constants()[2] * pred)
            m = (h - w.A0) / w.SPAN
            legal &= m.abs() < 1
            err = (torch.atanh(m[legal]) - a).abs().numpy()
            val.append(
                dict(
                    size=size,
                    rejected=int((~legal).sum()),
                    samples=total,
                    mean=float(x.mean()),
                    exact=float(N),
                    median_ok=float(np.median(err)) if len(err) else None,
                )
            )
        rows.append(dict(drive=a, results=val))
    return rows


def run():
    t = Contract()
    assert (WIDTH * (1 - t.k / 2) - CENTER).h < 0
    assert (Q(".028") * (1 - t.k / 2) - (CENTER + SPAN)).l > 0
    small, wide = study(0.012), study(0.028)
    assert small["saturated"] > 0 and wide["saturated"] == 0 and wide["minimum"] > 0
    v = sequence(384)
    assert abs(v["grad"] - v["fd"]) < 1e-9
    print(small, wide, v)
    return dict(old=small, new=wide, gradient=v, sampling=mean_cost(10000))


if __name__ == "__main__":
    torch.set_num_threads(1)
    a = argparse.ArgumentParser()
    a.add_argument("--save", action="store_true")
    doc = run()
    path = Path("restart_count.json")
    if a.parse_args().save:
        path.write_text(json.dumps(doc, allow_nan=False, indent=2) + "\n")
    else:
        old = json.loads(path.read_text())
        for k in ("old", "new"):
            assert np.allclose(old[k]["sample"], doc[k]["sample"], rtol=1e-12, atol=1e-12)
        for a in old["sampling"]:
            for r in a["results"]:
                p = 1 - 1 / r["exact"]
                se = np.sqrt(p / (1 - p) ** 2 / (r["size"] * r["samples"]))
                assert abs(r["mean"] - r["exact"]) < 6 * se
