"""Lagged clock transmission with nearly all old cohorts retained."""

import json
import argparse
import torch
import numpy as np
from nominal_flow import Flow, RATES, initial
from nominal_difference import profile

RHO = (0.1, 0.2, 0.25, 0.5, 0.55, 0.6, 0.8, 0.95, 0.99, 1.0)
EPS = 1e-9


def paths(n):
    gen = torch.Generator().manual_seed(1337)
    t = torch.arange(n, dtype=torch.double)
    u = torch.rand(4, n, dtype=torch.double, generator=gen) * 2 - 1
    p = torch.stack(
        (
            t * 0,
            t * 0 + 1,
            t * 0 - 1,
            (t >= n // 3).double() * 2 - 1,
            (-1.0) ** t,
            0.45 * torch.sin(t * 0.324) + 0.55 * torch.cos(t * 0.617),
            *u.unbind(),
        )
    )
    d = torch.sign(torch.randn(p.shape, dtype=p.dtype, generator=gen))
    e = torch.zeros_like(d)
    e[:, 8] = 1.0
    return p, torch.stack((torch.zeros_like(d), e * EPS, d * EPS))


@torch.no_grad()
def measure(g, r, x, errors):
    net = Flow(g, r)
    z, _, tr = net(x)
    obs = net.receive(z + errors)
    b = initial(obs[:, :, 0])
    maximum = torch.zeros_like(b.pressure)
    invalid = torch.zeros_like(maximum, dtype=torch.int64)
    tail = maximum.clone()
    for i, target in enumerate(obs.unbind(-1)):
        u, w, _, _ = net.prepare(b)
        prior = net.field(u[..., 1:], b.position[..., :-1])
        v = 8 * prior[..., 1] + 6 * (prior[..., 2] - prior[..., 0])
        raw = (target - 0.35 * b.pressure) / 0.65
        h = (
            torch.atanh(raw.clamp(-0.999999999, 0.999999999))
            + net.center
            - (v * w[..., 1:]).sum(-1)
        ) / w[..., 0]
        dist = net.inverse_h(u[..., 0], h)
        t = (0.2 - 0.015 * b.pressure - dist) / 0.085
        invalid += ((abs(raw) >= 1) | (abs(t) >= 1) | (~torch.isfinite(t))).long()
        d = torch.atanh(torch.nan_to_num(t).clamp(-0.999999999, 0.999999999))
        b, _ = net.step(b, d)
        err = abs(d - x[:, i])
        maximum = torch.maximum(maximum, err)
        if i >= x.shape[1] * 3 // 4:
            tail = torch.maximum(tail, err)
    return dict(
        retain=r,
        minimum=float(tr[..., 5].min()),
        maximum=maximum.tolist(),
        late=tail.tolist(),
        invalid=invalid.tolist(),
        mass=float((tr[..., 1] + tr[..., 2] - 1).abs().max()),
    )


def verify(d):
    m = np.asarray(d["maximum"])
    bad = np.asarray(d["invalid"])
    valid = bad == 0
    assert m.shape == bad.shape == (3, 10) and d["mass"] < 1e-10
    assert d["minimum"] >= 1 - d["retain"] - 1e-12
    if d["retain"] <= 0.5:
        assert valid.all() and m[0].max() < 1e-10 and m[1:].max() < 0.002
    for k in range(3):
        o = m[k, valid[k]]
        if len(o) == 0:
            continue
        assert np.max(np.asarray(d["late"])[k, valid[k]] - o) <= 1e-12


def checks(g, full):
    x, d = paths(2048 if full else 48)
    result = []
    for r in RHO[:-1]:
        row = measure(g, r, x, d)
        verify(row)
        result.append(row)
        print(
            g,
            r,
            np.max(row["maximum"], axis=1),
            np.sum(np.asarray(row["invalid"]) > 0, axis=1),
            flush=True,
        )
    net = Flow(g, 1.0)
    a = x[:2].clone().zero_()
    a[1, 1] = 1
    y = net(a)[0]
    assert torch.equal(y[0], y[1])
    return dict(growth=g, rows=result, equal=True)


if __name__ == "__main__":
    torch.set_num_threads(1)
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    data = [checks(g, args.save) for g in RATES]
    if args.save:
        with open("nominal_stress.json", "w") as f:
            print(json.dumps(data, separators=(",", ":"), allow_nan=False), file=f)
    else:
        with open("nominal_stress.json") as f:
            saved = json.load(f)
        with open("nominal_difference.json") as f:
            records = json.load(f)
        for i, g in enumerate(RATES):
            assert saved[i]["growth"] == g and saved[i]["equal"]
            assert [v["retain"] for v in saved[i]["rows"]] == list(RHO[:-1])
            for v in saved[i]["rows"]:
                verify(v)
            a = profile(g)
            for x, y in zip(a["cases"], records[i]["cases"]):
                assert x.keys() == y.keys()
                for k in x:
                    if k == "failed":
                        assert x[k] == y[k]
                    else:
                        assert np.allclose(x[k], y[k], atol=1e-6, rtol=1e-6)
