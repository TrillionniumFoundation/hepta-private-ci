"""Check full input-to-boundary BP, exact group permutations and the 4,096-frame deployment."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import numpy as np
import torch
from torch.func import functional_call
from av_boundary import AVBoundaryMemory
import roll_switch as sw


def archived():
    views = sw.read("roll_view_stats")["views"]
    for key, width in (("audio", 36), ("motion", 32)):
        x = views[key]
        assert np.isfinite(x["scale"]) and x["scale"] > 0
        for field in ("mean", "sd"):
            a = np.asarray(x[field])
            assert a.shape == (width,) and np.isfinite(a).all()
        assert (a > 0).all()

    r = sw.read("av_boundary")
    assert 0 <= r["max_score_error"] < 2e-12
    expected = sw.read("byte_guard")["field"][0]["rows"]["4096"]["digest"]
    direct = sw.read("roll_field_delay")
    for dtype in ("float64", "float32"):
        x = r["rows"][dtype]
        assert x["digest"] == expected and x["changed"] == [0, 0]
        for i, power in enumerate(("1", "64")):
            assert x["correct"][i] == [
                sum(direct[power][d]["strong_4096"]) for d in sw.DIRECTIONS
            ]


def synthetic():
    net = AVBoundaryMemory()
    r = torch.Generator().manual_seed(882916)

    def x(*s):
        return torch.randn(*s, dtype=torch.double, generator=r)

    a, v = x(2, 6, 8, 36), x(2, 6, 8, 32)
    old, new = x(2, 6, 8) * 1e-6, x(2, 6, 8) * 1e-6
    n = x(2, 11, 6, 8) * 1e-6
    l, h = torch.randperm(6, generator=r), torch.randperm(6, generator=r)
    for p in (1, 4, 16, 64):
        for direction in sw.DIRECTIONS:
            s, t = (l, h) if direction == "V_to_A" else (h, l)
            z = net.route(a, v, direction, p)
            u = net.route(a[:, l], v[:, h], direction, p)
            torch.testing.assert_close(u, z[:, s][:, :, t], rtol=1e-10, atol=1e-11)
            m, state, j = net(a, v, old, new, n, direction=direction, power=p, chunk=1)
            y, _, idx = net(
                a[:, l],
                v[:, h],
                old[:, t],
                new[:, t],
                n[:, :, s],
                direction=direction,
                power=p,
                chunk=3,
            )
            torch.testing.assert_close(m[:, s], y, rtol=1e-8, atol=1e-10)
            torch.testing.assert_close(j[:, s], idx, rtol=1e-8, atol=1e-10)
    # Independent perturbations of all trainable weights, both inputs and both values.
    fixed = (net.weight.detach(), a, v, old, new)
    directions = [x(*d.shape) * scale for d, scale in zip(fixed, (0.01, 1, 1, 1e-6, 1e-6))]
    cot = x(2, 6, 8)
    for power in (1, 64):

        def loss(coeff):
            w, u, v, r, s = [d + c * j for d, j, c in zip(fixed, directions, coeff)]
            m, _, hits = functional_call(
                net, {"weight": w}, (u, v, r, s, n), {"power": power, "chunk": 2}
            )
            return ((m.exp() + 0.1 * hits) * cot).sum()

        coeff = torch.zeros(5, requires_grad=True, dtype=torch.double)
        grad = torch.autograd.grad(loss(coeff), coeff)[0]
        assert torch.isfinite(grad).all() and (grad.abs() > 1e-8).all()
        assert torch.autograd.gradcheck(loss, (coeff,), eps=2e-6, atol=5e-7, rtol=4e-5)
        print("joint analytic gradients", power, grad.tolist())
    # Saturation in deployment and its effect on backprop over longer delays.
    old = old.sign()
    new = new.sign()
    for length in (0, 8, 64, 512):
        noise = x(2, 8 + length, 6, 8) * 0.01
        y, _, _ = net(a, v, old, new, noise, power=1)
        g = torch.autograd.grad((y * cot).sum(), net.weight)[0]
        assert torch.isfinite(g).all()
        print("delayed weight maximum", length, float(g.abs().max()))
    try:
        net.route(a, v[..., 1:], power=1)
        raise AssertionError("bad shape")
    except ValueError:
        pass
    for power in (1, 64):
        m, state, j = net.float()(a.float(), v.float(), old, new, n, power=power)
        assert torch.isfinite(m).all() and torch.isfinite(j).all() and torch.isfinite(state).all()


@torch.no_grad()
def deployment():
    from retrieval import inputs
    from holdout import arrays
    from roll_address import identities
    from roll_view_stats import export
    from roll_fisher import deployed

    net = AVBoundaryMemory()
    files = Path(os.environ["AV_CACHE"])
    assert export() == sw.read("roll_view_stats")
    x, g, _, _ = inputs()
    group, _, t = sw.seed_data()
    mask = group > 1
    ref = arrays()["complete"]
    raw = []
    with np.load(files / "panel.npz", allow_pickle=False) as first, np.load(
        files / "followup.npz", allow_pickle=False
    ) as rest:
        for key in ("audio", "motion"):
            v = torch.cat([torch.from_numpy(first[key]), torch.from_numpy(rest[key])[ref]])
            raw.append(v.unflatten(0, (-1, 6)))
    norm = net.prepare(*raw)
    assert all(torch.equal(z, y) for z, y in zip(norm, x))
    u, v = [
        z[g > 0][torch.arange(len(idx))[:, None], idx][mask]
        for z, idx in zip(norm, identities(len(group)))
    ]
    t = t[:, mask]
    score = deployed(sw.read("roll_field"), [u.numpy(), v.numpy()])
    assert sha256(score.tobytes()).hexdigest() == sw.read("roll_field")["scores"]
    err = float(abs(net.matrix(u, v).numpy() - score).max())
    assert err < 2e-12
    ref = sw.read("roll_field_delay")
    old, new = sw.payload(len(u))
    target = t @ new
    frames = 8 + 4096
    noise = np.random.default_rng(3648).uniform(-0.2, 0.2, (frames, 2, len(u), 6, 8))
    record = {}
    for dtype in ("float64", "float32"):
        model = net.to(getattr(torch, dtype))
        rows = []
        for power in (1, 64):
            directions = []
            for k, d in enumerate(sw.DIRECTIONS):
                a, b = [torch.from_numpy(s[k]) for s in (old, new)]
                obs = torch.from_numpy(noise[:, k].transpose(1, 0, 2, 3))
                m, z, j = model(u, v, a, b, obs, direction=d, power=power)
                assert m.abs().max() <= 1 and j.min() >= 0 and j.max() <= 0.25
                signs = m.numpy() > 0
                directions.append(signs)
                ok = (signs == (target[k] > 0)).all(-1).sum(-1)
                if dtype == "float64":
                    assert ok.tolist() == ref[str(power)][d]["strong_4096"]
                print(dtype, power, d, ok.sum(), float(m.abs().min()), flush=True)
            rows.append(directions)
        bits = np.array(rows)
        stamp = sha256(bits.tobytes()).hexdigest()
        if dtype == "float64":
            assert stamp == sw.read("byte_guard")["field"][0]["rows"]["4096"]["digest"]
            baseline = bits
        changes = (bits != baseline).any(-1).sum((1, 2, 3))
        ok = (bits == (target > 0)).all(-1).sum((2, 3))
        record[dtype] = dict(digest=stamp, changed=changes.tolist(), correct=ok.tolist())
    return dict(max_score_error=err, rows=record)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", action="store_true")
    p.add_argument("--save", type=Path)
    a = p.parse_args()
    torch.set_num_threads(1)
    archived()
    synthetic()
    if a.data:
        r = deployment()
        print(r)
        if a.save:
            a.save.write_text(json.dumps(r, allow_nan=False) + "\n")
        else:
            assert r == sw.read("av_boundary")
