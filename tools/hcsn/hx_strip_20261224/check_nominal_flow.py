"""Independent scalar renewal, continuous-boundary path inversion, BP and controls."""

import argparse
import json
import numpy as np
import torch
from nominal_flow import Flow, RATES, PERSIST, TICKS, METHODS
from nominal_bounds import calculate


def reference(net, d):
    r = net.retain
    b = 0.0
    starts = []
    j = []
    a = []
    trace = []
    for i, u in enumerate(d):
        t = 0.1 * (1 + 0.5 * b)
        x = 0.2 - 0.085 * np.tanh(u) - 0.015 * b
        w = 1 if not i else 1 - r + (r**3 * j[i - 3] if i >= 3 else 0)
        if i >= TICKS:
            mass, age, y, s = starts.pop(0)
            w += r * mass * s
        starts = [(r * m, age, y, s) for m, age, y, s in starts] + [(w, 0, x, 1.0)]
        m, age, pos, prev = map(np.asarray, zip(*starts))
        live, c, p = net.op.moments(age + t, pos).T
        starts = list(zip(m, age + t, pos, live))
        new = m @ (prev - live)
        j.append(new)
        old = (r * j[i - 1] if i >= 1 else 0) + (r * r * j[i - 2] if i >= 2 else 0)
        act = m @ live
        call = m @ c
        put = m @ p + old + new
        y = 8 * call + 6 * (put - 1)
        b = 0.35 * b + 0.65 * np.tanh(y - net.center)
        trace.append([new, act, old + new, call, put, w, y])
        a.append(0.1 * net.growth * (1 + 0.5 * b))
    return np.array(a), np.array(trace)


def gradients():
    torch.manual_seed(300)
    x = torch.randn(1, 17, 2, dtype=torch.double, requires_grad=True) / 2
    w = torch.randn(2, 2, dtype=torch.double, requires_grad=True)
    p = torch.randn(1, 17, 2, dtype=torch.double)
    a, b = Flow(-0.02), Flow(0.02)

    def forward(x, w):
        z = a.receive(a(x)[0])
        return b.receive(b(z @ w)[0])

    def loss(x, w):
        return (p * forward(x, w)).sum()

    grads = torch.autograd.grad(loss(x, w), (x, w))
    diffs = []
    with torch.no_grad():
        for k, grad in enumerate(grads):
            for i in range(grad.numel()):
                v = torch.zeros_like(grad)
                v.view(-1)[i] = 2e-6
                left, right = [x, w], [x, w]
                left[k] = left[k] - v
                right[k] = right[k] + v
                fd = (loss(*right) - loss(*left)) / 4e-6
                diffs.append(abs(float(fd - grad.flatten()[i])))
    one = x[0, :, 0].detach()

    def signal(t):
        return a.receive(a(t[None])[0])[0]

    h = torch.autograd.functional.jacobian(signal, one)
    assert h.triu(1).abs().max() == 0 and h.diag().min() > 0

    def inverse(t):
        return a.decode(a.transmit(t)[None])[0][0]

    back = torch.autograd.functional.jacobian(inverse, signal(one))
    eye = (back @ h - torch.eye(len(h))).abs().max().item()
    assert max(diffs) < 1e-7 and eye < 1e-9
    return dict(cases=len(diffs), max_fd=max(diffs), diag=h.diag().min().item(), inverse=eye)


@torch.no_grad()
def transfer(g):
    torch.manual_seed(5377)
    d = torch.rand(5, 64, 6, dtype=torch.double) * 2 - 1
    rows = []
    for r in PERSIST:
        net = Flow(g, r)
        z, _, tr = net(d)
        exact, _, original = net(d, direct=True)
        ext, v = reference(net, d[0, :, 0].numpy())
        err = float(np.max(abs(ext - exact[0, :, 0].numpy())))
        probe = float(np.max(abs(v - original[0, :, 0].numpy())))
        assert max(err, probe) < 1e-10
        balance = (tr[..., 1] + tr[..., 2] - 1).abs().max().item()
        assert balance < 1e-11 and tr[..., 0].min() >= -1e-11
        first, s, _ = net(d[:, :23])
        second, _, _ = net(d[:, 23:], s)
        assert torch.equal(torch.cat([first, second], 1), z)
        diff = net.receive(exact) - net.receive(z)
        row = dict(
            retain=r,
            first=float(tr[..., 5].min()),
            mass=balance,
            reference=max(probe, err),
            pressure=diff.abs().max().item(),
            max_flux_diff=(tr[..., 0] - original[..., 0]).abs().max().item(),
        )
        if r <= 0.5:
            y, _ = net.decode(z)
            row["inverse"] = (y - d).abs().max().item()
        rows.append(row)
    return rows


@torch.no_grad()
def long(g, n):
    torch.manual_seed(90)
    x = torch.rand(3, n, 4, dtype=torch.double) * 2 - 1
    net = Flow(g)
    z, _, tr = net(x)
    y, _ = net.decode(z)
    d = 1e-9 * torch.sign(torch.randn_like(z))
    pert, _ = net.decode(z + d)
    v = net.float()
    narrow = v(x.float())[0]
    xx = v.decode(narrow)[0]
    report = dict(
        n=n,
        locations=x.numel(),
        error=(x - y).abs().max().item(),
        narrow=(x - xx.double()).abs().max().item(),
        perturb=(x - pert).abs().max().item(),
        mass=(tr[..., 1] + tr[..., 2] - 1).abs().max().item(),
        min_fresh=float(tr[..., 5].min()),
        delta=float(z.abs().min()),
    )
    assert report["error"] < 1e-10 and report["mass"] < 1e-11 and report["perturb"] < 3e-4
    return report


def control(g):
    t = torch.arange(32, dtype=torch.double)
    x = torch.stack((t * 0, (t == 6).double(), -(t == 6).double(), torch.sin(t / 2)))
    rows = {}
    for name in METHODS:
        net = Flow(g, mode=name)
        z, _, tr = net(x)
        b = net.receive(z)
        contrast = b[1] - b[2]
        assert torch.equal(b[0, :6], b[1, :6])
        rows[name] = dict(
            first=float(contrast[6]),
            peak=float(contrast.abs().max()),
            tail=float(contrast[7:].abs().max()),
            sine=float(b[3].std()),
            mean_flux=float(tr[3, :, 0].mean()),
        )
    assert rows["constant"]["peak"] == 0 and rows["call"]["first"] < 0 < rows["put"]["first"]
    try:
        Flow(0)
    except ValueError:
        pass
    else:
        raise AssertionError("zero-growth wire is unidentifiable")
    return rows


def main(full):
    torch.set_num_threads(1)
    z = gradients()
    print("gradient", z, flush=True)
    with open("nominal_bounds.json") as f:
        bounds = json.load(f)
    rows = []
    for g, b in zip(RATES, bounds):
        a = calculate(g)
        assert a["growth"] == b["growth"]
        for d, s in zip(a["cases"], b["cases"]):
            assert d.keys() == s.keys()
            for k in d:
                if k == "cause":
                    assert d[k] == s[k]
                else:
                    assert abs(d[k] - s[k]) < 1e-5
        ref = transfer(g)
        c = control(g)
        v = long(g, 4096 if full else 24)
        print(g, ref[2], v, c, flush=True)
        rows.append(dict(growth=g, checks=ref, control=c, long=v))
    return dict(paths=rows, grad=z)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    result = main(args.full or args.save)
    if args.save:
        with open("nominal_flow.json", "w") as f:
            print(json.dumps(result, indent=2, allow_nan=False), file=f)
    else:
        with open("nominal_flow.json") as f:
            stored = json.load(f)
        for old, new in zip(stored["paths"], result["paths"]):
            assert old["growth"] == new["growth"]
            assert old["long"]["n"] == 4096 and old["long"]["error"] < 1e-10
            for v, w in zip(old["checks"], new["checks"]):
                for k in v:
                    assert abs(v[k] - w[k]) < 1e-8
            for method, values in old["control"].items():
                for k, value in values.items():
                    assert abs(value - new["control"][method][k]) < 1e-8
