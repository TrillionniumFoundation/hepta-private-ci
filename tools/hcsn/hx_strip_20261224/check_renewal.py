"""Check the finite stochastic adjoint and time-uniform constants."""

from hashlib import sha256
from pathlib import Path
from math import e
import argparse
import json
import numpy as np
import torch
import renewal_exact as ex
from renewal_exact import B, A, U, W, K, c, g, sim


def bounds():
    # Row-wise bounds for F_s, its Lipschitz constant and the input derivative.
    rho = 0.7625
    Dx = max(9 * K / (256 * B), 81 / (64 * e))
    assert A > 0 and 4 * U > W and 12 * U > 7 * W and Dx < 0.466
    Lc = K / (4 * B) + 9 * A / B + (16 * U - 8 * W + 4 * W) / B
    assert (9 * Lc + 27 * 9) / 64 < 6
    assert max(0.25 + g * (Dx + c * 0.75) + c, g * 0.75 + 0.5) <= rho
    assert max(g * g * (6 + c * 1.5) + 2 * g * c * 0.75, g * g * 1.5 + 2 * g * 0.75) < 1
    assert max(g * (6 + c * 1.5) + c * 0.75, g * 1.5 + 0.75) < 2.35
    assert Dx + c * 0.75 < 0.75
    eta = (1 + c) / 2
    assert (0.25 + g * Dx) * eta + g * 0.75 * (eta + 1) + (0.5 + c) * (eta + 1) + 0.125 < 2
    assert Dx * eta + 0.75 * (eta + 1) < 1.5
    d = 1 / (1 - rho)
    v = d / (1 - rho * rho)
    weak = (1 + c * c) * v / 8
    grad = 1.5 * v * d + 1.5 * v + eta * d * (2.35 * d + 0.75 * v)
    print("time independent", weak, grad)
    assert weak < 1.302 and grad < 122.22


def jets():
    x = torch.linspace(-6.0, 6.0, 601, dtype=torch.double, requires_grad=True)
    z, p = ex.prices(x)
    Z, P = [torch.autograd.grad(v.sum(), x, retain_graph=True)[0] for v in (z, p)]
    with torch.no_grad():
        for a, b in zip((z, p, Z, P), sim.fields(x.detach()), strict=True):
            assert abs(a - b).max() < 1.0e-13
    assert Z.abs().max() < 0.466 and P.abs().max() <= 0.75
    b, a, _ = sim.references()[:3]
    assert b[:2] == (2, 0.0) and a[:2] == (2, 0.28)


def exact(doc, full):
    assert abs(doc["leading"] - ex.asymptotic()) < 1.0e-14
    assert len(doc["cases"]) == 8 and len(doc["series"]) == 26
    ref = doc["cases"]
    for q in ref:
        tag = np.array(q["tag"])
        assert len(tag) == q["t"] + 1 and abs(tag - q["true"]).max() < 1.0e-10
        assert q["extrapolated"] < 1.0e-6
        assert abs(tag - q["frozen"]).max() > 1.0e-3
        if q["t"] <= 5 or full:
            built = ex.finite(q["n"], q["t"], q["kind"])
            assert built["paths"] == q["paths"] and abs(built["value"] - q["value"]) < 1.0e-12
            for k in ("true", "continuous", "tag", "frozen"):
                np.testing.assert_allclose(built[k], q[k], atol=1.0e-10)
    for q in doc["series"]:
        n = q["n"]
        if n <= 16384 or full:
            a = ex.two(n, q["margin"])
            np.testing.assert_allclose(q["population"], a["population"], atol=1.0e-9)
        factor = n if q["margin"] else n**0.5
        assert abs(q["scaled"] - factor * (q["population"][-1] - q["continuous"][-1])) < 1.0e-13
    assert abs(doc["series"][-2]["scaled"] - doc["leading"]) < 1.0e-6
    assert abs(doc["series"][-1]["scaled"] + 0.002135777) < 1.0e-8


def draws(data, doc):
    assert data["device"] == "cpu" and data["seed"] == sim.SEED
    assert data["samples"] == 16384 and data["seconds"] > 0
    assert len(data["results"]) == 72
    series = {(r["n"], r["margin"]): r for r in doc["series"]}
    check = []
    refs = {(t, m): (u, z) for t, m, u, z in sim.references()}
    keys = set()
    for q in data["results"]:
        n, t, m = q["n"], q["t"], q["margin"]
        assert n in sim.SIZES and (t, m) in refs and (n, t, m) not in keys
        keys.add((n, t, m))
        v, d = refs[t, m]
        assert abs(q["final"] - v) < 1.0e-13
        np.testing.assert_allclose(d, q["limit"], atol=1.0e-12)
        avg, se = np.array(q["avg"]), np.array(q["se"])
        assert np.isfinite(avg).all() and se.min() > 0
        if t == 2:
            check.extend((avg - series[n, m]["population"]) / se)
        if m == 0.0:
            assert 0.015 < (avg[-1] - d[-1]) * n**0.5 < 0.06
    print("two steps max z", max(map(abs, check)))
    assert max(map(abs, check)) < 5


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--full", action="store_true")
    args = p.parse_args()
    torch.set_num_threads(1)
    assert (
        sha256(Path("renewal_job.py").read_bytes()).hexdigest()
        == "341d36a5c619418735a6e9714f9902c9becddd4741ae65773f56b20560e7426d"
    )
    bounds()
    jets()
    doc = json.loads(Path("renewal_exact.json").read_text())
    exact(doc, args.full)
    draws(json.loads(Path("renewal_cpu.json").read_text()), doc)
