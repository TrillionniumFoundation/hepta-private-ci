"""Identify a contract from two scalar probes, with no training examples or BP."""

from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

from mpmath import iv
import numpy as np
import torch

import chart_device as device
from contracts import (
    RANGES,
    coefficients,
    constants,
    contract_grid,
    differences,
    nominal,
    physical,
    terms,
)
from contract_bounds import bracket


def transform():
    # Evaluate the two response rows as exact rationals over the stored knots.
    assert bracket()
    bank, anc = contract_grid()
    table = bank[:-3].reshape(769, 193, 5).numpy()
    start = np.array([-anc, *bank[-3:].numpy()])
    rows = []
    for i in [8, 43]:
        vals = []
        for k in range(4):
            v = (
                sum(
                    a * b * F(float(table[i - 1 + l, 95 + m, k + 1]))
                    for l, a in enumerate([1, 6, 1])
                    for m, b in enumerate([1, 6, 1])
                )
                / 64
            )
            vals.append(v - F(float(start[k])))
        rows.append(vals)
    v, a, b, t = rows[0]
    u, c, d, r = rows[1]
    det = a * d - b * c
    m = (d * t - b * r) / det
    n = (a * r - c * t) / det
    assert F(77, 1000) < m < F(78, 1000) and F(15, 1000) < n < F(16, 1000)
    assert n - m * F(1, 100) > F(14, 1000)
    assert max(abs(d) + abs(b), abs(a) + abs(c)) < 2544 * abs(det)
    assert 0.844 < nominal()[1] < 0.845
    # Analytic beta derivative, checked on every closed subinterval.
    z = iv.mpf
    h = z(".22")
    e = iv.exp(h)
    f, g, j = [z(float(a)) + z(["-1e-12", "1e-12"]) for a in constants()[3:]]
    for q in range(823, 854):
        x = z([q, q + 1]) / 1000
        s = f - x * g
        y = -f / h + (e / h - x) * g + x * j / 2
        w = s / (s - y)
        dw = (s * (-g + j / 2) + g * y) / (s - y) ** 2
        den = 1 - x + w * ((e - 1) / h - 1)
        top = w * e / h - x
        db = ((dw * e / h - 1) * den - top * (-1 + dw * ((e - 1) / h - 1))) / (den * den)
        assert 20 < db < 100 and z("-4.6") < top / den < z("-2.6")
    return (
        np.array([v, u], dtype=float),
        np.array([[d / det, -b / det], [-c / det, a / det]], dtype=float),
        np.array([m, n], dtype=float),
    )


def recover(obs, params):
    if obs.shape[-1] != 2 or not np.isfinite(obs).all() or np.abs(obs).max() >= 0.08775:
        raise ValueError("invalid boundary pair")
    anchor, inv, (a, b) = params
    p, q = ((np.arctanh(obs / 0.08775) - anchor) @ inv.T).T
    k0, _, b0, _ = terms(*nominal())
    r0 = nominal()[1]

    def solve(r):
        delta = terms(0.0, r)[2] - b0
        k = p + k0 - a * delta
        return k, k * (r - r0) + b * delta - q

    lo, hi = [np.full_like(p, v) for v in RANGES[1]]
    ok = (solve(lo)[1] <= 1e-11) & (solve(hi)[1] >= -1e-11) & (solve(hi)[0] > 0)
    for _ in range(55):
        mid = (lo + hi) * 0.5
        left = solve(mid)[1] < 0
        lo, hi = np.where(left, mid, lo), np.where(left, hi, mid)
    r = (lo + hi) * 0.5
    k, err = solve(r)
    c, sa, sq, *_ = constants()
    lam = (
        c.eta * c.p.delta / ((c.eta - 1) * k) - np.expm1(c.p.q * c.p.m) - c.eta * (sa - r * sq)
    ) / (1 - c.p.tax)
    ok &= (lam >= 0.001 - 1e-10) & (lam <= 0.1 + 1e-10) & (abs(err) < 1e-10)
    est = np.stack([lam, r], -1)
    est[~ok] = np.nan
    return est, ok


def encode(d, coeff, dtype):
    curve, anc = device.contract_grid()
    return (
        device.Adaptive.apply(
            torch.tensor(d, dtype=dtype), curve.to(dtype), anc, torch.as_tensor(coeff, dtype=dtype)
        )
        .double()
        .numpy()
    )


def measure(obs, true, transform, drives, expect):
    z, ok = recover(obs, transform)
    out = dict(recovered=int(ok.sum()), n=len(obs))
    if not ok.any():
        return out
    err = np.abs(z[ok] - true[ok])
    out["worst"] = err.max(0).tolist()
    out["p95"] = np.quantile(err, 0.95, axis=0).tolist()
    out["median"] = np.median(err, axis=0).tolist()
    real = physical(*true[ok].T)
    pred = physical(*z[ok].T)
    out["physical"] = np.max(
        np.abs([real.coupon - pred.coupon, real.alpha - pred.alpha]), axis=1
    ).tolist()
    coeff = np.stack(differences(*z[ok].T), -1)
    replay = encode(drives[:, :, ok], coeff, torch.float64)
    out["trajectory_max"] = float(abs(replay - expect[:, :, ok]).max())
    return out


@torch.no_grad()
def run():
    assert (
        sha256(Path(device.__file__).read_bytes()).hexdigest()
        == "b83dbe1265c2ad41a7f5ec05fe4458e45e331c0f48f2c366c55f2c52a4a48115"
    )
    torch.set_num_threads(1)
    params = transform()
    rng = np.random.default_rng(5728)
    r = json.loads(Path("chart_t4.json").read_text())
    logits = np.array([x["edit"]["logits"] for x in r["results"] if x["mode"] == "learn"]).reshape(
        240, 2
    )
    a, b = np.array(RANGES).T
    loc = (np.array(nominal()) - a) / (b - a)
    learned = a + (b - a) / (1 + np.exp(-logits - np.log(loc / (1 - loc))))
    controls = np.concatenate(
        (rng.uniform(a, b, (1024, 2)), np.array([[p, q] for p in RANGES[0] for q in RANGES[1]]))
    )
    results = {}
    for name, true in [("learned", learned), ("controls", controls)]:
        coeff = np.stack(differences(*true.T), -1)
        if name == "learned":
            np.testing.assert_allclose(
                coeff, coefficients(torch.tensor(logits)).numpy(), atol=1e-12
            )
        d = np.zeros((2, 8, len(true)))
        d[:, 0, :] = np.arctanh((np.array([8.0, 43.0])[:, None] / 256 - 0.1) / 0.07)
        sig = encode(d, coeff, torch.float64)[:, 0].T
        sig32 = encode(d, coeff, torch.float32)[:, 0].T
        drives = rng.normal(size=(16, 8, len(true)))
        reference = encode(drives, coeff, torch.float64)
        variants = {"double": sig, "float": sig32}
        for bits in [16, 20, 24, 30]:
            scale = (2 ** (bits - 1) - 1) / 0.135
            variants["q" + str(bits)] = np.rint(sig * scale) / scale
        panel = {k: measure(v, true, params, drives, reference) for k, v in variants.items()}
        assert panel["double"]["recovered"] == len(true) and max(panel["double"]["worst"]) < 1e-9
        results[name] = panel
    return dict(transform=[x.tolist() for x in params], results=results)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
