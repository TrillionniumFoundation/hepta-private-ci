"""Verify the differentiable scalar, every small case, and held-out moving-boundary statistics."""

import argparse
import json
from pathlib import Path
from hashlib import sha256
import numpy as np
import torch
import renewal_control as ctrl
import renewal_panel as panel
import renewal_correction as mod
import renewal_predict as pred
from renewal_package import build


def kernels():
    x = torch.tensor([-0.01, -0.002, 0.0, 0.002, 0.01], dtype=torch.float64, requires_grad=True)
    v = torch.full_like(x, 1.0e-5, requires_grad=True)
    K = mod.kernel(x, v)
    dx, dv = torch.autograd.grad(K.sum(), (x, v))
    z = x.detach() / v.detach().sqrt()
    pdf = (-(z**2) / 2).exp() / mod.ROOT
    cdf = 0.5 * torch.erfc(-z * mod.INV)
    assert torch.allclose(dv, cdf / 2, atol=1.0e-13, rtol=0.0)
    assert torch.allclose(dx, x * cdf + v.sqrt() * pdf - x.clamp_min(0.0), atol=1.0e-13, rtol=0.0)
    assert abs(K + K.flip(0) - 0.5 * v).max() < 1.0e-16


def replay():
    saved = json.loads(Path("renewal_panel.json").read_text())
    now = panel.run()
    for key in ("grid", "small"):
        wins = 0
        for a, b in zip(saved[key], now[key], strict=True):
            for k in ("t", "n", "kind"):
                assert a[k] == b[k]
            for k in ("truth", "corrected", "plain", "grad", "x"):
                np.testing.assert_allclose(a[k], b[k], rtol=0, atol=5.0e-10)
            for m in panel.ROUTES:
                np.testing.assert_allclose(a["slopes"][m], b["slopes"][m], atol=2.0e-8, rtol=0)
            err = lambda m: abs(np.subtract(a["grad"], a["slopes"][m])).sum()
            wins += int(err("value") < err("plain"))
        assert wins == (62 if key == "grid" else 8)
    for a in saved["grid"]:
        n = a["n"]
        assert abs(a["corrected"] - a["truth"]) * n**1.5 < 2.0e-4
        assert np.linalg.norm(np.subtract(a["slopes"]["value"], a["grad"]), 1) * n < 0.011


def difference():
    rng = np.random.default_rng(251)
    n = torch.tensor([2.0, 4.0, 16.0, 64.0, 256.0, 4096.0], dtype=torch.double)
    x = torch.tensor(rng.normal(0.5, 0.3, (len(n), 12)), dtype=torch.double)
    x[:, 0] = 0.5
    x[:2, 1] = 0.65
    x[:2, 2] = 0.6130859375
    # Include both shifted contacts of the regularized secant.
    x[2:4, 1] = 0.65 + torch.tensor([1.0, -1.0], dtype=torch.double) / (1024 * n[2:4])
    x.requires_grad_()
    D = torch.tensor(rng.uniform(-1.0, 1.0, x.shape), dtype=x.dtype)
    errors = []
    for kind in ("b", "mixed"):
        val = mod.full(x, n, kind)
        true = (D * torch.autograd.grad(val.sum(), x)[0]).sum(1)

        @torch.no_grad()
        def slope(e):
            return (mod.full(x + e * D, n, kind) - mod.full(x - e * D, n, kind)) / (2 * e)

        h = 4.0e-7
        err = float((true - (2 * slope(h / 2) - slope(h))).abs().max())
        errors.append(err)
        assert err < 2.0e-6, err
    print("joint input finite difference", errors)
    for nbad in [1, -2, 0.0, float("nan"), torch.ones(7)]:
        try:
            mod.full(x, nbad)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid N")


def long_panel(full):
    assert (
        sha256(build().encode()).hexdigest()
        == "21ab038dea73d46fa0d3224f305dd657fc795c1eb5fb2be2fda1814c1c6122cb"
    )
    raw = Path("fluct_cpu.json").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "82e0a61d51f5f92ef6c101fac1e5a36cfc534c1c85b8b01f95c79473638a1dc6"
    )
    doc = json.loads(raw)
    assert (doc["seed"], doc["samples"], doc["pilot"], doc["device"]) == (
        ctrl.SEED,
        49152,
        4096,
        "cpu",
    )
    saved = json.loads(Path("renewal_predict.json").read_text())
    times = ctrl.LENGTHS if full else ctrl.LENGTHS[:3]
    prediction = pred.run(times=times)
    keys = set()
    for j, (a, b) in enumerate(zip(saved, doc["results"], strict=True)):
        key = tuple(a[k] for k in ("t", "n", "scale"))
        for k in ("t", "n", "scale", "spread", "final"):
            assert abs(a[k] - b[k]) < 1.0e-13
        assert key not in keys
        keys.add(key)
        if key[0] in times:
            for k in a:
                np.testing.assert_allclose(a[k], prediction[j][k], atol=1.0e-9, rtol=0.0)
    assert keys == {(t, n, z) for t in ctrl.LENGTHS for n in ctrl.NSET for z in ctrl.SHIFTS}
    a = np.array([r["metrics"] for r in doc["results"]])
    old = np.array([r["plain"] for r in saved])
    new = np.array([r["corrected"] for r in saved])
    base, z, mean, se = a.transpose(2, 0, 1)
    assert np.isfinite(a).all() and min(z.min(), se.min()) > 0
    assert np.max(abs((base - mean) / z)) < 4
    assert np.median(z / se, 0).min() > 1.7
    wins = (abs(new - mean) < abs(old - mean)).sum(0)
    print("wins", wins, "MAE", abs(old - mean).mean(0), abs(new - mean).mean(0))
    assert wins.tolist() == [252, 220, 251]
    assert ((abs(new - mean) > 2 * se).sum(0) == [140, 10, 180]).all()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--full", action="store_true")
    a = p.parse_args()
    torch.set_num_threads(1)
    kernels()
    difference()
    replay()
    long_panel(a.full)
