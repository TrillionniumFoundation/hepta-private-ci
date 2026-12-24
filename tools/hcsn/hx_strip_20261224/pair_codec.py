"""Two calibrated boundaries per cell. Clip the decoded scalar root to the contract box."""

import json
from pathlib import Path
import numpy as np
from scipy.special import expit, logit
import torch

from contracts import constants, differences, terms, nominal, RANGES
from identify import transform, encode

SCALES = np.array([0.18, 0.032])


def limit(dp, dq):
    if dp > 0.003 or dq > 0.001:
        raise ValueError("outside the perturbation theorem")
    dr = (dq + 0.022 * dp) / 0.48
    dk = dp + 7.8 * dr
    assert 0.359 - dk > 0.338
    return np.array([1.63 * dk + 0.45 * dr, dr])


def decode(pq, ab):
    p, q = pq.T
    a, b = ab
    k0, _, beta0, _ = terms(*nominal())
    r0 = nominal()[1]

    def residual(r):
        db = terms(0.0, r)[2] - beta0
        k = p + k0 - a * db
        return k, k * (r - r0) + b * db - q

    lo, hi = [np.full_like(p, v) for v in RANGES[1]]
    if not (residual(hi)[0] > 0).all():
        raise ValueError("invalid message")
    edge = (residual(lo)[1] > 0) | (residual(hi)[1] < 0)
    for _ in range(55):
        r = (lo + hi) / 2
        low = residual(r)[1] < 0
        lo, hi = np.where(low, r, lo), np.where(low, hi, r)
    r = (lo + hi) / 2
    k, _ = residual(r)
    c, sa, sq, *_ = constants()
    lam = (
        c.eta * c.p.delta / ((c.eta - 1) * k) - np.expm1(c.p.q * c.p.m) - c.eta * (sa - r * sq)
    ) / (1 - c.p.tax)
    clipped = np.clip(lam, *RANGES[0])
    return np.stack([clipped, r], 1), int((edge | (clipped != lam)).sum())


@torch.no_grad()
def run():
    torch.set_num_threads(1)
    anchor, inverse, ab = transform()
    assert 0.433 < terms(*nominal())[0] < 0.434 and -3.375 < terms(*nominal())[2] < -3.374
    lo, hi = np.array(RANGES).T
    loc = (np.array(nominal()) - lo) / (hi - lo)
    records = json.loads(Path("chart_t4.json").read_text())["results"]
    logits = np.array([r["edit"]["logits"] for r in records if r["mode"] == "learn"]).reshape(
        240, 2
    )
    learned = lo + (hi - lo) * expit(logits + logit(loc))
    rng = np.random.default_rng(5728)
    controls = np.concatenate(
        (rng.uniform(lo, hi, (1024, 2)), np.array([[a, b] for a in RANGES[0] for b in RANGES[1]]))
    )
    mesh = np.stack(
        np.meshgrid(np.linspace(*RANGES[0], 37), np.linspace(*RANGES[1], 37)), -1
    ).reshape(-1, 2)
    result = {}
    for name, true in [("learned", learned), ("controls", controls), ("mesh", mesh)]:
        d = np.zeros((2, 8, len(true)))
        d[:, 0, :] = np.arctanh((np.array([8.0, 43.0])[:, None] / 256 - 0.1) / 0.07)
        coeff = np.stack(differences(*true.T), -1)
        ideal = coeff[:, :2] + coeff[:, 2:] * ab
        drives = rng.normal(size=(16, 8, len(true)))
        reference = encode(drives, coeff, torch.float64)
        result[name] = {}
        for dtype in (torch.float64, torch.float32):
            sig = encode(d, coeff, dtype)[:, 0].T
            pq = (np.arctanh(sig / 0.08775) - anchor) @ inverse.T
            if not np.isfinite(pq).all() or not (abs(pq) < SCALES).all():
                raise ArithmeticError("source saturation")
            measured = np.max(abs(pq - ideal), axis=0)
            rows = []
            for bits in [8, 10, 12, 16, 20, 24]:
                peak = 2 ** (bits - 1) - 1
                word = np.rint(pq * peak / SCALES).astype(np.int32)
                assert abs(word).max() <= peak
                estimated, nclip = decode(word * (SCALES / peak), ab)
                error = abs(estimated - true)
                bound = limit(*(SCALES / (2 * peak) + measured))
                assert np.all(error <= bound + 1e-13)
                code = np.stack(differences(*estimated.T), -1)
                out = encode(drives, code, torch.float64)
                rows.append(
                    dict(
                        bits=bits,
                        clipped=nclip,
                        max_error=error.max(0).tolist(),
                        p95=np.quantile(error, 0.95, axis=0).tolist(),
                        max_wire=float(np.abs(out - reference).max()),
                        bound=bound.tolist(),
                        ideal_bound=limit(*(SCALES / (2 * peak))).tolist(),
                    )
                )
            result[name][str(dtype)] = dict(n=len(true), source=measured.tolist(), rows=rows)
    return result


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
