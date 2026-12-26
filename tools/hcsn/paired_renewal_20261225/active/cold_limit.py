"""Loss of error mass before retirement and a sharp-coordinate test near cold start."""

from pathlib import Path
from hashlib import sha256
from math import log, sqrt
import json
import numpy as np
from cohort_check import compute, decode, terms, invnorm, SIG, A


def scaling(mu, width):
    c0 = SIG / np.sqrt(2 * np.pi)
    cw = sqrt(width + 1) * float(terms(width + 1.0, mu)[1])
    low, hi = min(c0, cw), max(c0, cw)
    s = low / (width * c0)
    beta = low / hi * sqrt(s / (1 + s))
    log_eta = width * log(beta / width) - 0.5 * width * (width + 1) * log(2 * width)
    return c0, low, hi, s, beta, log_eta


def inputs(n, rng):
    wave = np.geomspace(1.0e-18, 1.0, n)
    i = np.arange(n)
    return np.stack(
        [
            wave,
            wave[::-1],
            np.zeros(n),
            np.ones(n),
            i % 2,
            (i % 9 == 4) * 1.0,
            np.resize([1.0, 0.0, 0.0, 0.0, 1.0e-12, 1.0e-8, 0.3], n),
            rng.random(n),
            10 ** rng.uniform(-18, 0, n),
            np.r_[1.0, np.zeros(n - 1)],
        ]
    )


def probability(x, w, s0, mu):
    width = len(w)
    y, J = compute(x, w, s0, mu, True)
    d = J.diagonal(axis1=1, axis2=2).copy()
    N = np.eye(x.shape[1])[None] - J / d[:, None, :]
    assert N.min() >= -1.0e-15 and N.sum(1).max() <= 1.0 + 1.0e-12
    mass = np.ones_like(x)
    for _ in range(width):
        mass = (mass[:, None, :] @ N)[:, 0, :]
    gain = float(mass.max())
    _, _, _, _, _, log_eta = scaling(mu, width)
    assert gain < 1.0 and log(1 - gain) >= log_eta - 1.0e-9
    one, mx = invnorm(J)
    m = float(terms(s0 + width, mu)[1])
    M = float(terms(s0, mu)[1])
    assert one <= A / m + 1.0e-8
    warm_limit = A / m * (1 + (width - 1) * (M / m - 1))
    block = (
        A / m * (1 + width * (width - 1) * gain / (1 - gain) + max(width - 1, 0) ** 2)
    )
    assert mx <= min(warm_limit, block) + 1.0e-8
    row = dict(
        s0=s0,
        one=one,
        inf=mx,
        bound=block,
        warm_bound=warm_limit,
        mass=gain,
        log_eta=log_eta,
    )
    if mu >= 0:
        L = max(1, width - 1)
        old = 1.0 / terms(s0 + x, mu)[1]
        raw = float((J @ old[:, :, None]).min() * A)
        C0 = float(1.0 - w @ np.sqrt(np.arange(width)))
        row.update(unadjusted=raw, naive=C0)
        C = C0 - float(w[0]) * (1.0 - 1.0 / sqrt(L))
        r = 1.0 / terms(s0 / L + x, mu)[1]
        normalized = (J @ r[:, :, None])[:, :, 0] * A
        assert normalized.min() >= C - 1.0e-10
        row.update(coefficient=C, row_min=float(normalized.min()))
        if C > 0:
            limit = A / (C * float(terms(s0 / L + 1.0, mu)[1]))
            assert mx <= limit + 1.0e-9
            row.update(limit=limit)
    return row


def root_decode(y, w, warm, mu):
    b, t = y.shape
    width = len(w)
    saved = np.zeros((b, width))
    x = np.zeros_like(y)
    residual = np.zeros_like(y)
    for i in range(t):
        s = warm + saved
        before = terms(s, mu)[0]

        def rate(h):
            return ((terms(s + h[:, None], mu)[0] - before) * w).sum(1) / A

        lo = np.zeros(b)
        hi = np.ones(b)
        under = y[:, i] <= 0
        over = y[:, i] >= rate(hi)
        for j in range(48):
            mid = (lo + hi) / 2
            inc = rate(mid**2) < y[:, i]
            lo = np.where(inc, mid, lo)
            hi = np.where(inc, hi, mid)
        v = x[:, i] = np.where(under, 0.0, np.where(over, 1.0, ((lo + hi) / 2) ** 2))
        raw = y[:, i] - rate(v)
        residual[:, i] = np.where(
            under, np.maximum(0, raw), np.where(over, np.minimum(0, raw), raw)
        )
        saved[:, 1:] = saved[:, :-1] + v[:, None]
    return x, residual


# F is finite at zero. The unused right derivative is mathematically infinite.
@np.errstate(divide="ignore")
def no_warm(x, w, mu, rng):
    y = compute(x, w, 0.0, mu)
    noise = rng.normal(0.0, 1.0e-6, x.shape)
    linear, r0 = decode(y, w, 0.0, mu)
    z, res = root_decode(np.vstack((y, y + noise)), w, 0.0, mu)
    b = len(x)
    exact = float(np.abs(z[:b] - x).max())
    assert exact < 1.0e-9, (len(w), mu, exact, abs(res[:b]).max())
    err = np.abs(z[b:] - x)
    budget = np.abs(noise) + np.abs(res[b:])
    one = float((err.sum(1) / budget.sum(1)).max())
    mx = float((err.max(1) / budget.max(1)).max())
    C = float(1.0 - w @ np.sqrt(np.arange(len(w))))
    assert one <= A / float(terms(float(len(w)), mu)[1]) + 1.0e-8
    if C > 0 and mu >= 0:
        assert mx <= A / (C * float(terms(1.0, mu)[1])) + 1.0e-8
    return dict(
        exact=exact,
        linear=float(np.abs(linear - x).max()),
        linear_res=float(np.abs(r0).max()),
        root_res=float(np.abs(res[:b]).max()),
        noisy=[one, mx],
        sat=int(np.isin(z[b:], [0.0, 1.0]).sum()),
    )


def main():
    rng = np.random.default_rng(1975)
    x = inputs(72, rng)
    records = []
    for width in (1, 2, 3, 4, 8, 16, 32):
        for typ in ("flat", "random"):
            w = np.ones(width) if typ == "flat" else np.sort(rng.random(width))[::-1]
            w = w / w.sum()
            for mu in (0.8, 0.0, -0.1):
                result = [
                    probability(x, w, s0, mu) for s0 in (0.1, 1.0e-5, 1.0e-12, 1.0e-21)
                ]
                actual = no_warm(x, w, mu, rng)
                records.append(
                    dict(
                        width=width,
                        typ=typ,
                        w=w.tolist(),
                        mu=mu,
                        limits=result,
                        cold=actual,
                    )
                )
    return dict(
        source={
            p: sha256(Path(p).read_bytes()).hexdigest()
            for p in ("COLD_PLAN.md", "cold_limit.py", "cohort_check.py")
        },
        shape=list(x.shape),
        rows=records,
    )


if __name__ == "__main__":
    print(json.dumps(main(), separators=(",", ":"), allow_nan=False))
