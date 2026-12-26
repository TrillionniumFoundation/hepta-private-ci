"""Outward integer certificates for the inverse. All phase arguments use units of pi."""

from functools import lru_cache
import math
import json
from pathlib import Path
import hashlib
from itertools import product

import numpy as np
from mpmath import iv
from rate_bounds import I, Jet, barrier, ETA, GAMMA

K = 10**5
SCALE = 6
MAXLEVEL = 11
CHILD = np.array(list(product((0, 1), repeat=3)), dtype=np.int64)


@lru_cache(None)
def trig(n):
    low = []
    high = []
    for i in range(2 * n):
        s = iv.sin(iv.pi * i / n) * K
        u = math.floor(float(s.a)) - 1
        v = math.ceil(float(s.b)) + 1
        assert s > u and s < v
        low.append(u)
        high.append(v)
    return np.array(low, dtype=np.int64), np.array(high, dtype=np.int64)


@lru_cache(None)
def spans(n, width):
    lo, hi = trig(n)
    # Every interior extremum is on the grid since n is even.
    return np.minimum.reduce(
        [np.roll(lo, -i) for i in range(width + 1)]
    ), np.maximum.reduce([np.roll(hi, -i) for i in range(width + 1)])


def enclosure(index, n, width, cosine=False):
    lo, hi = spans(n, width)
    i = (index + (n // 2 if cosine else 0)) % (2 * n)
    return lo[i], hi[i]


def abs_bound(lo, hi):
    return np.maximum(-lo, hi)


def certify(cells, n):
    x, a, b = cells.T
    sl, sh = enclosure(x, n, 1)
    sa = enclosure(a, n, 1)[1]
    sb = enclosure(b, n, 1)[1]
    p = 2 * x
    q = p + 2 * a
    r = q + 2 * b
    g = enclosure(p, n, 2, True)
    j = enclosure(q, n, 4, True)
    k = enclosure(r, n, 6, True)
    diagonal = abs_bound(g[0] + j[0] + k[0], g[1] + j[1] + k[1])
    m = enclosure(x + 2 * a, n, 3)
    h = enclosure(x + 2 * a + 2 * b, n, 5)
    s = abs_bound(m[0] + h[0], m[1] + h[1])
    t = abs_bound(*h)
    # All products are below 10^17. D=1+signed_rho*S/3, |rho|<=1/2.
    lhs = (6 * K - diagonal) * (K + SCALE * np.maximum(0, sl)) * K
    rhs = 2 * sh * (s * (K + SCALE * sa) + t * (K + SCALE * sb))
    # D*w(x) - |B|*w(a) - |C|*w(b) >= 1/4.
    return lhs - rhs >= 3 * K**3 // 2


def global_inverse():
    cells = np.zeros((1, 3), dtype=np.int64)
    history = []
    volume = 0
    for power in range(1, MAXLEVEL + 1):
        n = 2**power
        blocks = []
        for offset in range(0, len(cells), 16384):
            subset = (2 * cells[offset : offset + 16384, None, :] + CHILD).reshape(
                -1, 3
            )
            blocks.append(subset[~certify(subset, n)])
        tests = len(cells) * 8
        cells = np.concatenate(blocks, axis=0)
        volume += (tests - len(cells)) * (2 ** (MAXLEVEL - power)) ** 3
        history.append(dict(n=n, evaluated=tests, unresolved=len(cells)))
        if not len(cells):
            break
    if volume != (2**MAXLEVEL) ** 3 or len(cells):
        raise ArithmeticError(history)
    return dict(
        levels=history,
        coefficient=SCALE,
        weight_max=1 + SCALE,
        lower=0.25,
        velocity_gain=4 * (1 + SCALE),
        pressure_gain=6 * (1 + SCALE),
    )


def outward(x):
    return [math.nextafter(float(x.a), -math.inf), math.nextafter(float(x.b), math.inf)]


def period(w, rho, n, l):
    u, w1, y, z = I(1), I(0), I(0), I(1)
    a = [2 * iv.pi * j / 1000 for j in w]
    for i in range(n):
        prev, s = a[i - 1], a[i - 1] + a[i - 2]
        j, k = iv.cos(a[i] + prev), iv.cos(a[i] + s)
        d = 1 + rho * (iv.cos(a[i]) + j + k) / 3
        if not d > 0:
            raise ArithmeticError("nonpositive diagonal")
        b = -rho * (j - iv.cos(prev) + k - iv.cos(s)) / (3 * d)
        c = -rho * (k - iv.cos(s)) / (3 * d)
        u, w1, y, z = b * u + c * y, b * w1 + c * z, u, w1
    return (u - l) * (z - l) - w1 * y


def certify_witnesses():
    # q=.09 produces equal speeds, with two independent local directions.
    b = barrier(Jet(".09", 1))
    eta, gamma = ETA.x, GAMMA.x
    cash = (1 + I(".73") * I(".09")) / I(".08")
    p = (eta * cash - (eta - 1) * 31 * b.x) / (eta + gamma)
    limit = cash**2 / (cash**2 + p**2)
    assert b.dx > 0 and p > 0 and limit > I(".963")
    positive = [100, 50, 410, 900, 950, 590]
    negative = [724, 231, 3, 850, 118, 361, 4]
    assert all(0 < i < 963 for i in positive + negative)
    # The cosine coefficients repeat after three frames by reflection.
    todo = [(898000, 1000000)]
    done = []
    while todo:
        a, c = todo.pop()
        det = period(positive, I([a, c]) / 1000000, 3, -1)
        if det < 0:
            done.append((a, c, outward(det)[1]))
        else:
            mid = (a + c) // 2
            if mid == a:
                raise ArithmeticError((a, c))
            todo.extend([(a, mid), (mid, c)])
    assert sum(end - start for start, end, _ in done) == 102000
    neg = period(negative, -I(".95"), 7, -1)
    pos = period(positive, I(".9"), 3, -1)
    assert neg < 0 and pos < 0
    return dict(
        b=outward(b.x),
        b_prime=outward(b.dx),
        amount=outward(p),
        limit=outward(limit),
        positive_milli=positive,
        negative_milli=negative,
        det90=outward(pos),
        det95minus=outward(neg),
        positive_range=[0.898, 1],
        intervals=len(done),
        worst=max(m for _, _, m in done),
    )


def replay():
    record = json.loads(Path("phase_cloud.json").read_text())

    def sha(name):
        return hashlib.sha256(Path(name).read_bytes()).hexdigest()

    assert record["source"] == sha("phase_search.py") and record["artifact"][
        "sha256"
    ] == sha("phase_cuda.json")
    result = json.loads(Path("phase_cuda.json").read_text())
    assert (
        result["source"] == record["source"]
        and result["device"] == "cuda"
        and "T4" in result["model"]
    )
    assert (
        result["reduction"] == sum(t * t for t in range(517))
        and record["compute"]
        and record["release"] == "released"
    )
    assert len(result["profiles"]) == 10 and len(result["rho"]) == 12
    error = 0.0
    for i, t in enumerate(result["profiles"], 1):
        assert t["period"] == i and len(t["velocities"]) == 12
        for v, r, ref in zip(
            t["velocities"], result["rho"], t["per_step"], strict=True
        ):
            w = np.asarray(v) * 2 * np.pi
            p = np.eye(2)
            for j, h in enumerate(w):
                a = w[j - 1]
                c = a + w[(j - 2) % i]
                x = np.cos(a + h)
                z = np.cos(c + h)
                den = 3 + r * (np.cos(h) + x + z)
                u = -r * (x + z - np.cos(a) - np.cos(c)) / den
                g = -r * (z - np.cos(c)) / den
                p = np.array([[u, g], [1.0, 0.0]]) @ p
            val = max(abs(np.linalg.eigvals(p))) ** (1.0 / i)
            error = max(error, abs(val - ref))
    assert error < 1e-8
    return dict(
        max_error=error,
        starts=10 * 12 * result["starts"],
        rounds=result["iterations"],
        max_growth=[
            max(t["per_step"][j] for t in result["profiles"]) for j in range(12)
        ],
    )


if __name__ == "__main__":
    print(
        json.dumps(
            dict(
                witness=certify_witnesses(), global_bound=global_inverse(), gpu=replay()
            ),
            allow_nan=False,
            indent=1,
        )
    )
