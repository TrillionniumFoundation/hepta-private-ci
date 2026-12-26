"""Pair-dependent impulse envelopes and integer checks for the HCSN inverse."""

import hashlib
import json
import sys
from pathlib import Path
from fractions import Fraction
from functools import lru_cache

import numpy as np
from mpmath import iv

iv.dps = 60
Q = 10000
K = 1000000
DEN = 1000
ITERATIONS = 280
SPECS = [
    (32, 600),
    (32, -600),
    (64, 650),
    (64, -650),
    (64, 680),
    (64, -680),
    (96, -730),
    (128, 700),
    (128, -735),
    (160, 703),
]


def search(n, milli):
    """Untrusted floating proposal. Slabs reduce intermediate arrays."""
    r = milli / DEN
    x = np.arange(n + 1)
    v, a, b = x[:, None, None], x[None, :, None], x[None, None, :]
    co = np.cos(2 * np.pi * np.arange(n * 3 + 1) / n)
    j, k = co[v + a], co[v + a + b]
    inverse = 1 / (1 + r * (co[v] + j + k) / 3)
    l = abs(r * (j + k - co[a] - co[a + b]) / 3) * inverse
    m = abs(r * (k - co[a + b]) / 3) * inverse
    w = np.ones((n + 1, n + 1))
    slabs = [slice(p, p + 16) for p in range(0, n + 1, 16)]
    for step in range(ITERATIONS):
        envelope = w.max(1)
        new = np.empty_like(w)
        for sl in slabs:
            new[sl] = (inverse[sl] + l[sl] * w[None] + m[sl] * envelope).max(-1)
        if np.max(abs(new - w)) < 0.000005:
            w = new
            break
        w = new
    return np.rint(w * Q).astype(np.int64)


@lru_cache(None)
def cosines(n):
    lo = []
    hi = []
    for i in range(3 * n + 1):
        c = iv.cos(2 * iv.pi * i / n) * K
        u = int(float(c.a)) - 2
        v = int(float(c.b)) + 2
        if not (u < c and c < v and -K - 3 <= u <= v <= K + 3):
            raise ValueError(i)
        lo.append(u)
        hi.append(v)
    return np.array(lo, dtype=np.int64), np.array(hi, dtype=np.int64)


def validate(n, milli, w):
    """Validate for the full real cube at the chosen endpoint and down to zero."""
    if not (
        2 <= n <= 512
        and 0 < abs(milli) < DEN
        and w.dtype == np.int64
        and w.shape == (n + 1, n + 1)
        and w.min() >= 1
        and w.max() <= Q * 10000
    ):
        raise ValueError("range")
    # Even allowing all independent endpoint errors before cancellation.
    if 16 * DEN * (K + 3) * int(w.max()) >= 2**63:
        raise OverflowError("nodal calculation")
    lo, hi = cosines(n)
    best = 2**63
    peak = w.max(1)
    x = np.arange(n + 1)
    a, b = x[None, :, None], x[None, None, :]
    for i in range(0, n + 1, 16):
        v = x[i : i + 16, None, None]
        s = lo if milli > 0 else hi
        d = 3 * DEN * K + milli * (s[v] + s[v + a] + s[v + a + b])
        ml = lo[v + a + b] - hi[a + b]
        mh = hi[v + a + b] - lo[a + b]
        ma = np.maximum(-ml, mh)
        la = np.maximum(-(ml + lo[v + a] - hi[a]), mh + hi[v + a] - lo[a])
        lower = d * w[i : i + 16, :, None] - abs(milli) * (la * w[None] + ma * peak)
        best = min(best, int(lower.min()))
    # Coefficients in each coordinate are sums of at most 3, 4 or 2 cosines.
    # The total number of axis dependencies is 6+8+5=19.
    norm = int(w.max())
    lv = int(np.abs(np.diff(w, axis=0)).max()) * n
    la = int(np.abs(np.diff(w, axis=1)).max()) * n
    gap = Fraction(best, 3 * DEN * K * Q)
    error = Fraction(
        abs(milli) * (19 * 40 * norm + 13 * (9 * lv + 4 * la)), 3 * DEN * 8 * n * n * Q
    )
    lower = min(gap - error, Fraction(int(w.min()), Q))
    if lower <= 0:
        raise ArithmeticError((n, milli, float(gap), float(error)))
    gain = Fraction(norm, Q) / lower
    upper = lambda r: -(-r.numerator // r.denominator)
    return dict(
        n=n,
        milli=milli,
        nodes=(n + 1) ** 3,
        weights=hashlib.sha256(w.astype("<i8").tobytes()).hexdigest(),
        low=int(w.min()),
        high=norm,
        x_slope=lv,
        a_slope=la,
        grid_integer=best,
        gap=str(gap),
        interpolation=str(error),
        lower=str(lower),
        speed=upper(gain),
        pressure=upper(3 * gain / 2),
    )


def main():
    results = []
    for n, r in SPECS:
        w = search(n, r)
        data = validate(n, r, w)
        print(n, r, data["speed"], data["pressure"], flush=True, file=sys.stderr)
        results.append(data)
    bad = []
    for test in [np.full_like(w, Q), -w, w.T, w.astype(np.float64)]:
        try:
            validate(n, r, test)
        except (ArithmeticError, ValueError) as e:
            bad.append(type(e).__name__)
        else:
            raise AssertionError("accepted invalid candidate")
    record = dict(
        q=Q,
        cosine_scale=K,
        denominator=DEN,
        source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        results=results,
        rejected=bad,
    )
    print(json.dumps(record, indent=1))


if __name__ == "__main__":
    main()
