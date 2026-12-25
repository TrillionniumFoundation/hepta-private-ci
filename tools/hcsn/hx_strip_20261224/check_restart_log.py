"""Compare the internal log coordinate with direct, high precision absolute prices."""

import argparse
from pathlib import Path
import json
import math
import mpmath as mp
import torch
import restart_log as l
from restart_log import w
import numpy as np


def price_reference():
    # Rebuild absolute prices independently at 320 digits, then subtract endpoints.
    with mp.workdps(320):
        state = w.constants()[0]
        b = mp.mpf(float(w.constants()[2]))
        base = mp.mpf(float(state.base))
        slope = mp.mpf(float(state.slope))
        W = mp.mpf(".012")

        def price(v):
            a = mp.mpf(".011") + mp.mpf(".010") * v
            if a < W * (1 - b / 2):
                y = W * (1 - mp.sqrt(1 - 2 * b * a / W)) / b
                r = y * y / (2 * W)
            else:
                r = (a - W / 2) / (1 - b)
            return base + slope * r

        bottom, rest, top = map(price, [-1, 0, 1])
        points = [
            -256,
            -128,
            -64,
            -32,
            -18,
            -12,
            -8,
            -1,
            -0.25,
            -0.05,
            0,
            0.1,
            0.25,
            0.75,
            1,
            2,
            4,
            8,
            16,
            32,
            64,
            128,
            256,
        ]
        errors = []
        for a in points:
            B = price(mp.tanh(mp.mpf(a)))
            if B < rest:
                exact = (rest - bottom) / (top - rest) * mp.log((B - bottom) / (rest - bottom))
            else:
                exact = -mp.log((top - B) / (top - rest))
            rec = float(l.coordinate(torch.tensor(a, dtype=torch.double)))
            errors.append(abs(rec - float(exact)))
        assert max(errors) < 1e-11
    return dict(dps=320, inputs=points, errors=errors)


def check():
    b, m, L, rlo, y0, h, edge = l.constants()
    special = torch.tensor(
        [-256, -18, -1, math.atanh((edge - w.A0) / w.SPAN), -0.1, 0, 1, 18, 256], dtype=torch.double
    )
    d = torch.cat((torch.linspace(-300, 300, 18001, dtype=torch.double), special)).requires_grad_()
    q = l.coordinate(d)
    r = l.recover(q)
    z = l.physical_z(q)
    g = torch.autograd.grad(r.sum(), d, retain_graph=True)[0]
    slope = torch.autograd.grad(q.sum(), d, retain_graph=True)[0]
    f = torch.autograd.grad(z.sum(), d)[0]
    assert abs(r - d).max() < 1e-11 and (g - 1).abs().max() < 1e-10 and slope.min() > 0
    assert f.min() > -1e-12 and f.max() < 1 + 1e-10
    v = torch.linspace(-4, 4, 4096, dtype=torch.double)
    ref = w.boundary(v)
    p = l.from_boundary(ref)
    coord = l.coordinate(v)
    check_price = abs(w.denormalize(l.physical_z(coord)) - ref).max().item()
    check_q = abs(coord - p).max().item()
    assert check_price < 1e-14 and check_q < 1e-8
    for q in [torch.tensor([float("nan")]), torch.tensor([1e6])]:
        try:
            l.quantize(q, torch.float16)
        except ValueError:
            continue
        raise AssertionError("overflow")
    for k in (32, 128, 576):
        try:
            l.quantize(torch.tensor(1.0 + k), k)
        except ValueError:
            continue
        raise AssertionError("range")
    return dict(
        roundtrip=(r - d).abs().max().item(),
        jacobian=abs(g - 1).max().item(),
        slopes=[slope.min().item(), slope.max().item()],
        price=check_price,
        coordinate=check_q,
    )


def gradients():
    torch.manual_seed(302263)
    x = torch.randn(4, 13, 3, dtype=torch.double)
    a = torch.randn(3, 5, dtype=torch.double)
    w0 = (x.requires_grad_(), a.requires_grad_())
    z = x @ a
    q = l.transmit(z)
    r = l.inverse(q)
    m = torch.randn_like(z)
    v = torch.autograd.grad((m * r).sum(), w0, retain_graph=True)
    u = torch.autograd.grad((m * z).sum(), w0, retain_graph=True)
    diff = [float(abs(p - t).max()) for p, t in zip(v, u)]
    active = torch.autograd.grad((l.physical_z(q) * m).sum(), w0)
    y = w.recurrence(x @ a, fn=w.aligned(z[:, 0]))[0]
    ref = torch.autograd.grad((w.normalize(y) * m).sum(), w0)
    parity = [float(abs(p - t).max()) for p, t in zip(active, ref)]
    assert max(diff + parity) < 1e-8
    future = x.detach().clone()
    future[:, 7:] += 100
    assert torch.equal(q[:, :7], l.transmit(future @ a.detach())[:, :7])
    return dict(roundtrip=diff, physical=parity)


def measure(count):
    torch.manual_seed(97381)
    x = torch.rand(count, 8, dtype=torch.double) * 2 - 1
    bounds = (1, 3, 6, 8, 10, 12, 18, 32, 64, 128, 256)
    seq = torch.cat([x * d for d in bounds], 1)
    q = l.transmit(seq)
    rows = []
    for d, j, k in zip(bounds, seq.split(8, 1), q.split(8, 1)):
        results = {}
        for mode in ("exact", torch.bfloat16, torch.float16, torch.float32, 576, 2 * d + 2):
            u = k if mode == "exact" else l.decompress(l.quantize(k, mode), mode)
            trial = l.inverse(u)
            relative = (trial - j).abs()
            extra = abs(u - k).max().item()
            assert relative.max() <= (1 / l.constants()[5] + 0.518) * extra + 1e-9
            results[str(mode)] = dict(
                maximum=float(relative.max()),
                rms=float(relative.square().mean().sqrt()),
                code=extra,
                signal=float(abs(l.physical_z(u) - l.physical_z(k)).max()),
            )
        print(d, [a["maximum"] for a in results.values()], flush=True)
        rows.append(dict(d=d, count=j.numel(), results=results))
    return rows


if __name__ == "__main__":
    torch.set_num_threads(1)
    a = argparse.ArgumentParser()
    a.add_argument("--save", action="store_true")
    a.add_argument("--full", action="store_true")
    args = a.parse_args()
    f = Path("restart_log.json")
    doc = dict(verify=check(), price=price_reference(), gradients=gradients())
    print(doc["verify"], doc["gradients"], flush=True)
    doc["rows"] = measure(4096 if args.save or args.full else 48)
    if args.save:
        f.write_text(json.dumps(doc, allow_nan=False, indent=2) + "\n")
    else:
        old = json.loads(f.read_text())
        assert max(old["price"]["errors"]) < 1e-11
        for r, v in zip(old["rows"], doc["rows"], strict=True):
            assert (
                r["d"] == v["d"] and r["count"] == 32768 and r["results"]["exact"]["maximum"] < 1e-9
            )
            assert r["results"]["576"]["maximum"] <= 0.023
            if args.full:
                for k in v["results"]:
                    assert abs(r["results"][k]["maximum"] - v["results"][k]["maximum"]) < 1e-9
