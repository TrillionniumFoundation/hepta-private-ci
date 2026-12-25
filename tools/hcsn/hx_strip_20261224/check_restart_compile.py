"""Verify price saturation, compressed readout, causality, soft transition and original outputs."""

import argparse
import json
from pathlib import Path
from math import tanh
import numpy as np
import torch
import restart_boundary_model as m
import restart_select as run
from restart_boundary_model import wire, model


def geometric():
    state, _, b, r0, L, *_ = wire.constants()
    lim = wire.WIDTH * (1 - b / 2)
    H = 0.24 * 1.0375 + 0.25 * 1.0746
    edge = tanh(4 * (0.5 - 4 * 0.05) - 0.518)
    assert H < 0.518 and 0.007 + 0.013 * edge - m.DIST > lim and 0.007 - 0.013 * edge < 0
    hi = (0.020 - 0.5 * wire.WIDTH) / (1 - b)
    assert abs(r0 / L - 0.5) < 1e-14 and abs((hi - r0) / L - 0.9) < 1.0e-14
    assert 0.020 < wire.PROB * state.discount * state.intercept
    ends = [state.contract(t) for t in (0.0, hi)]
    assert max(o.weight for o in ends) < min(o.cap for o in ends)
    x = torch.linspace(-8.0, 8.0, 23041, dtype=torch.double, requires_grad=True)
    out = m.read(*m.messages(x))
    delta = torch.autograd.grad(out.sum(), x)[0]
    assert out.min() >= 0 and out.max() < 1.0 + 2.0e-12 and delta.min() > -2.0e-12
    assert delta.abs().max() > 1 and abs(out[:8000]).max() < 1.0e-12
    assert (out[-8000:] - 1).abs().max() < 1e-12
    print("branch", edge, float(delta.max()), H)


def soft(net):
    f = m.BoundaryLM(net)
    t = torch.double
    a = torch.tensor(np.eye(65)[m.encode("To be, or not")], dtype=t, requires_grad=True)
    z, c = f(a)
    p = model.symbolic(net, m.encode("To be, or not"))
    hard = float((z.softmax(-1).detach() - torch.tensor(p)).abs().max())
    assert hard < 1.0e-10
    zero = torch.autograd.grad(z.sum(), a)[0].abs().max()
    assert zero < 1e-10
    with torch.no_grad():
        left, state = f(a[:, :4])
        right, other = f(a[:, 4:], state)
        assert torch.equal(z, torch.cat([left, right], dim=1))
        assert torch.equal(other.drive, c.drive)
        alt = a.clone()
        alt[:, 5:] = 0.38
        assert torch.equal(f(alt)[0][:, :5], z[:, :5])
    # Mixtures of two training characters, strictly inside a price transition.
    x = torch.zeros((1, 5, 65), dtype=t)
    x[0, :, 1] = torch.tensor([0.438, 0.443, 0.473, 0.491, 0.452], dtype=t)
    x[0, :, 18] = 1.0 - x[0, :, 1]
    x.requires_grad_()
    objective = torch.linspace(-1.0, 1.0, 65, dtype=t)

    def value(u):
        return (f(u)[0][0, -1].softmax(0) * objective).sum()

    g, r, head = torch.autograd.grad(value(x), (x, f.gains, f.values))
    v = torch.zeros_like(x)
    v[0, :, 1] = 1.0
    v[0, :, 18] = -1.0
    eps = 1.0e-5
    with torch.no_grad():

        def fd(vec):
            return (value(x + eps * vec) - value(x - eps * vec)) / (2 * eps)

        exact = (g * v).sum()
        measured = fd(v)
        single = v.clone()
        single[:, 1:] = 0.0
        early = fd(single)
        assert abs(early - (single * g).sum()) < 1.0e-7
        assert abs(measured - exact) < 1.0e-6
        gains = f.gains.clone()
        for j in range(2):
            f.gains[j] = gains[j] + eps
            plus = value(x)
            f.gains[j] = gains[j] - eps
            minus = value(x)
            f.gains[j] = gains[j]
            assert abs((plus - minus) / (2 * eps) - r[j]) < 1.0e-7
        f.gains.zero_()
        no_fb = value(x)
        f.gains.copy_(gains)
        gap = abs(value(x) - no_fb)
    assert float(r.abs().min()) > 1.0e-6 and float(head.abs().max()) > 1.0e-6
    assert abs(float(early)) > 1.0e-7 and gap > 1.0e-6
    print(
        "vertex",
        hard,
        float(zero),
        "soft",
        float(exact),
        float(measured),
        float(early),
        r.tolist(),
        float(head.abs().max()),
        float(gap),
    )


def recorded(net):
    data = json.loads(Path("restart_compile.json").read_text())
    rows = json.loads(Path("restart_select.json").read_text())
    ref = json.loads(Path("decouple.json").read_text())
    assert data["raw"] == ref["setup"]["sha"]
    assert data["local"] < 2.0e-14
    assert data["cells"] == [65, 1021, 3684, 3555]
    assert data["coeff"] == [1360, 7992, 14929, 9792]
    assert [z["size"] for z in data["coverage"]] == [892160, 110592, 110592]
    assert all(z["log"] < 1.0e-12 and z["changes"] == 0 for z in data["coverage"])
    for z, width in zip(data["cases"], (64, 32, 16, 8), strict=True):
        assert z["width"] == width and len(bytes.fromhex(z["sha"])) == 32
        size = model.HEADER.size + 65 * (2 if width == 8 else width // 8)
        for h, (n, k) in enumerate(zip(data["cells"], data["coeff"], strict=True), 1):
            size += n * (h + 1 + (width == 8)) + k * (1 + width // 8)
        assert size == z["bytes"] and min(z["load"]) > 0
        for case, previous in zip(z["tests"], ref["results"][1:], strict=True):
            assert case["t"] == previous["t"] and case["n"] == 108 * 1024
            assert case["log"] <= 2 * sum(z["error"]) + 1.0e-10
            assert abs(case["bits"] - case["delta"] - previous["base"]["bits"]) < 1.0e-11
            if width == 64:
                assert case["pred"] == previous["base"]["pred"]
    assert rows["sha"] == m.HASH == data["cases"][-1]["sha"]
    assert data["cases"][-1]["bytes"] == 112326 <= model.data.SIZE
    for j, r in enumerate(rows["results"]):
        assert r["steps"] == (256 if j < 4 else 1024) and r["cells"] == 8325
        assert r["noise"] == [0.0, 0.05, 0.12, 0.25][j % 4]
        assert r["pairs"] == r["cells"] * r["steps"] * r["rows"]
        assert 0 < r["inactive"] < r["pairs"] and 0 < r["peak"] < 0.518
        if r["noise"] <= 0.05:
            assert r["interior"] < 1.0e-11 and r["changes"] == 0
        if not r["noise"]:
            s = data["cases"][-1]["tests"][j // 4]
            assert r["pred"] == s["pred"] and r["right"] == s["right"]
            assert r["pairs"] == 920678400 and r["log"] < 1e-10
            assert abs(r["bits"] - s["bits"]) < 1.0e-10
    assert len(rows["results"]) == 8
    raw = m.DEFAULT.read_bytes()
    for z in (raw[:-1], raw + b"!", b"????" + raw[4:], raw[:6] + b"\xff\xff" + raw[8:]):
        try:
            model.unpack(z)
        except (ValueError, IndexError):
            pass
        else:
            raise AssertionError("accepted broken image")
    for n in (1, 2, 3, 4):
        x = m.encode("king"[:n])
        assert abs(model.symbolic(net, x).sum(1) - 1.0).max() < 1.0e-13


def native(net):
    f = run.library()
    x = np.random.default_rng(57).uniform(-0.1, 1.1, (2, 9, 65))
    p, meta = run.dense(f, net, x)
    with torch.no_grad():
        q = m.BoundaryLM(net)(torch.from_numpy(x))[0].numpy().reshape(p.shape)
    err = float(abs(p - q).max())
    print("C++ vs exact analytic logits", err, meta["peak"])
    assert err < 0.001


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--native", action="store_true")
    p.add_argument("--root")
    args = p.parse_args()
    torch.set_num_threads(1)
    network = m.load()
    geometric()
    soft(network)
    recorded(network)
    if args.native:
        native(network)
    if args.root:
        ref = json.loads(Path("restart_compile.json").read_text())
        doc = model.run(Path(args.root))
        assert max(a["log"] for a in doc["coverage"]) < 1.0e-10
        for a, b in zip(ref["cases"], doc["cases"], strict=True):
            assert a["sha"] == b["sha"]
            for z, u in zip(a["tests"], b["tests"], strict=True):
                assert z["pred"] == u["pred"]
