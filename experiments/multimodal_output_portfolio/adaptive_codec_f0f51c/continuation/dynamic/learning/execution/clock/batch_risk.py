"""Separate signal variance and between-phase variance without simulating initial phases."""

import itertools

import numpy as np

from phase_law import segment

FEE = 1 / 16384


def T(x):
    return x * (1 - x)


def setup(u, b, z, w, counts):
    prob = counts / counts.sum()
    mass = np.bincount(z, weights=w, minlength=4)
    wc = w / mass[z]
    mean = u @ prob
    mu = np.bincount(z, weights=wc * mean, minlength=4)
    G = mass @ T(mu) - FEE * w @ (b @ prob)
    return prob, mass, wc, mean, mu, G


def summarize(g, v, r):
    gap = (1 - 2 * g) * v + v**2 + r
    return {
        "inner_variance": float(v),
        "outer_variance": float(r),
        "gap": float(gap),
        "mean": float(T(g) - gap),
    }


def iid(u, b, z, w, counts):
    p, _m, wc, mean, mu, g = setup(u, b, z, w, counts)
    x = u - mean[:, None]
    d = b - (b @ p)[:, None]
    s = w[:, None] * ((1 - 2 * mu[z, None]) * x - FEE * d - wc[:, None] * x**2)
    outer = ((s - (s @ p)[:, None]) ** 2 @ p).sum()
    v = w * wc * (x**2 @ p)
    extra = sum(2 * (v[z == a].sum() ** 2 - (v[z == a] ** 2).sum()) for a in range(4))
    return summarize(g, v.sum(), outer + extra)


def enumerate_law(u, b, z, w, counts, ids, freq):
    p, m, wc, _mean, mu, g = setup(u, b, z, w, counts)
    size = len(ids)
    h = np.empty(size)
    v = np.empty(size)
    fees = np.empty(size)
    first = np.empty((size, 4))
    rows = np.arange(len(w))
    for lo in range(0, size, 128):
        sel = slice(lo, lo + 128)
        a = ids[sel]
        y = u[rows, a]
        fees[sel] = b[rows, a] @ w
        for c in range(4):
            which = z == c
            first[sel, c] = y[:, which] @ wc[which]
        h[sel] = T(first[sel]) @ m - FEE * fees[sel]
        v[sel] = (first[sel] - mu) ** 2 @ m
    weight = freq / freq.sum()
    V = v @ weight
    avg = h @ weight
    np.testing.assert_allclose(weight @ first, mu, rtol=0, atol=2e-13)
    np.testing.assert_allclose(fees @ weight, w @ (b @ p), rtol=0, atol=2e-13)
    if abs(g - V - avg) > 2e-13:
        raise ArithmeticError("inner identity")
    result = summarize(g, V, ((h - avg) ** 2) @ weight)
    if abs(result["mean"] - T(h) @ weight) > 2e-13:
        raise ArithmeticError("outer identity")
    return result


def compare(u, b, z, w, counts):
    d, f = segment(len(w), counts.tolist())
    clock = enumerate_law(u, b, z, w, counts, d, f)
    joint = iid(u, b, z, w, counts)
    g = setup(u, b, z, w, counts)[-1]
    return {
        "n": len(w),
        "counts": counts.tolist(),
        "vectors": len(d),
        "G": float(g),
        "ideal": float(T(g)),
        "clock": clock,
        "iid": joint,
    }


def checks():
    rng = np.random.default_rng(609342)
    result = 0
    for n, k in itertools.product(range(1, 8), range(5)):
        counts = np.array([(9, 4, 0), (8, 0, 3), (2, 2, 1), (4, 7, 8), (2, 0, 0)][k])
        u = rng.uniform(-0.02, 0.245, (n, 3))
        b = rng.uniform(0, 2, (n, 3))
        z = rng.integers(0, 4, n)
        w = rng.dirichlet(np.ones(n))
        ids = np.array(list(itertools.product(range(3), repeat=n)))
        f = np.prod(counts[ids], axis=1)
        ref = enumerate_law(u, b, z, w, counts, ids, f)
        actual = iid(u, b, z, w, counts)
        result = max(result, max(abs(ref[x] - actual[x]) for x in ref))
    if result > 1e-14:
        raise ArithmeticError("iid mismatch")
    return result


if __name__ == "__main__":
    print(checks())
