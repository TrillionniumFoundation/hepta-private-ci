"""Finite-age Brownian firing. Independent matrix, path, saturation and edge tests."""

from pathlib import Path
import json
import hashlib
import numpy as np
from scipy.special import ndtr, erf
from scipy.linalg import solve_triangular

A = 0.35
SIG = 0.45


def terms(t, mu):
    r = np.sqrt(t)
    w = mu * r / SIG
    p = ndtr(w)
    v = SIG * np.exp(-0.5 * w * w) / np.sqrt(2 * np.pi)
    if mu == 0:
        return 2 * r * v, v / r
    return mu * t * p + r * v + SIG**2 / (2 * mu) * erf(w / np.sqrt(2)), mu * p + v / r


def history(x, warm, width):
    left = np.pad(x, ((0, 0), (width, 0)))
    h = np.lib.stride_tricks.sliding_window_view(left, width, axis=1)[:, :-1, ::-1]
    return warm + np.concatenate(
        [np.zeros_like(h[:, :, :1]), np.cumsum(h[:, :, :-1], axis=2)], axis=2
    )


def compute(x, w, warm, mu, jac=False):
    b, t = x.shape
    width = len(w)
    s = history(x, warm, width)
    past, p = terms(s, mu)
    current, q = terms(s + x[:, :, None], mu)
    c = ((current - past) * w).sum(2) / A
    if not jac:
        return c
    J = np.zeros((b, t, t))
    i = np.arange(t)
    J[:, i, i] = (q * w).sum(2) / A
    bands = np.cumsum(((q - p) * w)[:, :, ::-1], axis=2)[:, :, ::-1] / A
    for k in range(1, min(width, t)):
        J[:, i[k:], i[:-k]] = bands[:, k:, k]
    return c, J


def decode(y, w, warm, mu):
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
            inc = rate(mid) < y[:, i]
            lo = np.where(inc, mid, lo)
            hi = np.where(inc, hi, mid)
        v = x[:, i] = np.where(under, 0.0, np.where(over, 1.0, (lo + hi) / 2))
        raw = y[:, i] - rate(v)
        residual[:, i] = np.where(
            under, np.maximum(0, raw), np.where(over, np.minimum(0, raw), raw)
        )
        saved[:, 1:] = saved[:, :-1] + v[:, None]
    return x, residual


def invnorm(matrix):
    I = np.eye(matrix.shape[-1])
    iv = np.array([solve_triangular(q, I, lower=True) for q in matrix])
    assert iv.min() >= -1.0e-10
    return float(iv.sum(1).max()), float(iv.sum(2).max())


def design(T):
    rng = np.random.default_rng(49822)
    seq = np.arange(T)
    return np.stack(
        [
            np.zeros(T),
            np.ones(T),
            seq % 2,
            (seq % 7 == 1) * 0.9,
            rng.random(T),
            1.0e-5 * rng.random(T),
            0.5 + np.sin(0.2 * seq) * 0.5,
            rng.choice([0.0, 1.0, 1.0e-5, 0.2], size=T),
        ]
    )


def trial(x, kind, width, warm, mu):
    rng = np.random.default_rng(8103)
    w = {
        "uniform": np.ones(width),
        "decaying": 0.75 ** np.arange(width),
        "last": np.eye(1, width, width - 1)[0],
    }[kind]
    w = w / w.sum()
    b, t = x.shape
    c, J = compute(x, w, warm, mu, True)
    m = float(terms(warm + width, mu)[1])
    M = float(terms(warm, mu)[1])
    assert 0 < m <= M and np.isfinite(J).all()
    diag = J.diagonal(axis1=1, axis2=2)
    assert diag.min() >= m / A - 1.0e-10
    test = rng.normal(size=x.shape)
    real = (J @ test[:, :, None])[:, :, 0]
    numerical = compute(x + 1.0e-18j * test, w, warm, mu).imag * 1.0e18
    diff = float(np.abs(real - numerical).max())
    assert diff < 2.0e-8
    X = 0.15 + 0.7 * rng.random((2, t))
    _, D = compute(X, w, warm, mu, True)
    step = 2.0e-5
    check = (
        compute(X + step * test[:2], w, warm, mu)
        - compute(X - step * test[:2], w, warm, mu)
    ) / (2 * step)
    central = float(np.abs(check - (D @ test[:2, :, None])[:, :, 0]).max())
    assert central < 1.0e-6
    col = float(J.sum(1).min())
    row = float(J.sum(2).min())
    iv1, ivmax = invnorm(J)
    extra = {}
    if kind != "last":
        assert col >= m / A - 1.0e-10 and iv1 <= A / m + 1.0e-9
        infinity = A / m * (M / m + (width - 1) * (1 - m / M) * (M / m) ** 2)
        assert ivmax <= infinity + 1.0e-9
        extra.update(one=A / m, infinity=infinity)
    if mu >= 0.0:
        delta = warm / max(width - 1, 1)
        scale = x + delta
        weighted = J @ scale[:, :, None]
        ratio = float((weighted[:, :, 0] / (diag * scale)).min())
        assert ratio >= 0.5 - 1.0e-10
        bound = 2 * A * (1 + delta) / (delta * m)
        extra.update(scaled_min=ratio, log_limit=bound)
        assert ivmax <= bound + 1.0e-9
        infinity = min(extra.get("infinity", float("inf")), bound)
    xm = np.roll(x, 1, axis=0)
    cm = np.roll(c, 1, axis=0)

    def norms(z):
        return np.linalg.norm(z, 1, axis=1), np.abs(z).max(axis=1)

    def slopes(e, f):
        a, b = norms(e)
        u, v = norms(f)
        assert np.all(b <= infinity * v + 1.0e-8)
        if kind != "last":
            assert np.all(a <= A / m * u + 1.0e-8)
        return [float((a / u).max()), float((b / v).max())]

    secants = slopes(x - xm, c - cm)
    noise = rng.uniform(-1.0e-6, 1.0e-6, x.shape)
    z, res = decode(np.vstack((c, c + noise)), w, warm, mu)
    exact = float(np.abs(z[:b] - x).max())
    assert exact < 1.0e-8 and np.abs(res).max() < 1.0e-9
    noisy = slopes(z[b:] - x, np.abs(noise) + np.abs(res[b:]))
    return dict(
        kind=kind,
        W=width,
        warm=warm,
        mu=mu,
        minimum=m,
        maximum=M,
        derivative=diff,
        central=central,
        col_min=col,
        row_min=row,
        inverse=[iv1, ivmax],
        secants=secants,
        noisy=noisy,
        inversion=exact,
        residual=float(np.abs(res).max()),
        saturated=int(np.isin(z[b:], [0.0, 1.0]).sum()),
        **extra,
    )


def edges():
    x = np.full((1, 16), 1.0)
    w = np.array([0.0, 1.0])
    _, J = compute(x, w, 0.1, -0.8, True)
    ratio = float(-J[0, 2, 1] / J[0, 2, 2])
    iv = solve_triangular(J[0], np.eye(16), lower=True)
    gain = float(iv[-1, 1] / iv[1, 1])
    assert ratio > 9 and abs(gain / ratio**14 - 1) < 1.0e-10
    cold = []
    for warm in [0.1, 1.0e-3, 1.0e-6, 1.0e-9, 1.0e-12]:
        _, J = compute(np.array([[1.0, 0.0, 1.0]]), w, warm, 0.8, True)
        iv = solve_triangular(J[0], np.eye(3), lower=True)
        cold.append([warm, float(J[0, :, 1].sum()), float(iv[2, 1])])
    assert cold[-1][-1] > 1.0e4
    return dict(negative_ratio=ratio, gain14=gain, cold=cold)


def run():
    x = design(64)
    rows = [
        trial(x, kind, width, s, mu)
        for width in (1, 3, 8, 32)
        for s in (0.1, 1.0e-5)
        for mu in (0.8, 0.0, -0.1)
        for kind in ("uniform", "decaying", "last")
        if kind != "last" or mu >= 0.0
    ]
    return dict(
        source={
            p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
            for p in ("cohort_check.py", "COHORT_PLAN.md")
        },
        shape=list(x.shape),
        rows=rows,
        edge=edges(),
    )


if __name__ == "__main__":
    print(json.dumps(run(), allow_nan=False, separators=(",", ":")))
