"""Closed killed-semigroup moments for survival, indexed equity and the debt strip."""

import json
from math import sqrt

import numpy as np
from scipy.special import ndtr
from numpy.polynomial.legendre import leggauss

from strip import Strip


class Killed:
    def __init__(self):
        self.c = Strip()
        self.var = self.c.s2
        self.mu = self.c.p.r - self.c.p.delta - self.var / 2

    def hit(self, u, x, z, mu=None, *, moment=False):
        """E[exp(-z tau) 1{tau<=u}] and, optionally, its first time moment."""
        if mu is None:
            mu = self.mu
        a = mu / self.var
        root = sqrt(a * a + 2 * z / self.var)
        w = np.sqrt(self.var * np.maximum(u, 1e-40))
        hi = np.exp((root - a) * x) * ndtr(-x / w - root * w)
        lo = np.exp((-root - a) * x) * ndtr(-x / w + root * w)
        if moment:
            return hi + lo, x * (lo - hi) / (self.var * root)
        return hi + lo

    def infinity(self, x, z, mu):
        return np.exp(-x * (mu + sqrt(mu * mu + 2 * z * self.var)) / self.var)

    def moments(self, u, x):
        """Active mass, E[E(X_u)/B ; tau>u], E[L_w(X_u)/L_w(0) ; tau>u]."""
        u, x = np.asarray(u, dtype=float), np.asarray(x, dtype=float)
        if not np.isfinite(u).all() or not np.isfinite(x).all() or (u < 0).any() or (x <= 0).any():
            raise ValueError("nonnegative clock and positive release distance required")
        c = self.c
        r, q, m, delta = c.p.r, c.p.q, c.p.m, c.p.delta
        f = self.hit(u, x, 0.0)
        df = self.hit(u + m, x, 0.0) - f
        g, j = self.hit(u, x, q, moment=True)
        gm, jm = self.hit(u + m, x, q, moment=True)
        dg = gm - g
        loss = (c.c0 * df + np.exp(q * u) * (c.c1 * dg + c.c2 * (jm - j - u * dg))) / c.loss0
        tail = self.infinity(x, r, self.mu) - self.hit(u, x, r)
        tail_m = self.infinity(x, r, self.mu) - self.hit(u + m, x, r)

        def carry(k, difference):
            return (np.exp(-k * u) * difference + np.exp(k * m) * tail_m - tail) / k

        muplus = self.mu + self.var
        alive_asset = np.exp(-delta * u) * (1 - self.hit(u, x, 0.0, muplus))
        asset = np.exp(x) * (
            alive_asset - self.infinity(x, delta, muplus) + self.hit(u, x, delta, muplus)
        )
        fixed = (np.exp(-r * u) * (1 - f) - tail) / r
        value = np.exp(r * u) * (
            asset + (-c.cost * fixed - c.D * carry(r, df) + c.Q * carry(r - q, dg)) / c.B
        )
        return np.stack([1 - f, value, loss], -1)


def green(curve, y):
    """Independent unbounded-domain evaluation by the original initial-value integral."""
    t, w = leggauss(48)
    a = (t + 1) * 0.5 * y[..., None]
    d = y[..., None] - a
    f, g, _ = curve.hits(a)
    cash = curve.p.delta * curve.B * np.exp(a) - curve.cost - curve.D * f + curve.Q * g
    equity = (
        -y
        * ((np.exp(curve.eta * d) - np.exp(-curve.gamma * d)) * cash @ w)
        / (curve.s2 * (curve.eta + curve.gamma))
    )
    f, g, j = curve.hits(y)
    return np.stack(
        [
            np.ones_like(y),
            equity / curve.B,
            (curve.c0 * f + curve.c1 * g + curve.c2 * j) / curve.loss0,
        ],
        -1,
    )


def spatial(op, u, x):
    """Integrate the reflected Gaussian transition density in standardized space."""
    s = sqrt(op.var * u)
    mid = x + op.mu * u
    lo = max(-12.0, -mid / s)
    z, w = leggauss(192)
    z = (lo + 12.0) / 2 + z * (12.0 - lo) / 2
    y = mid + s * z
    density = np.exp(-0.5 * z * z) * (-np.expm1(-2 * x * y / s**2)) / sqrt(2 * np.pi)
    return ((12.0 - lo) * 0.5 * w * density) @ green(op.c, y)


def check():
    op = Killed()
    tests = [
        (u, x)
        for u in [0.0001, 0.03, 0.1, 0.2, 0.6, 1.35, 2.5, 4.0]
        for x in [0.055, 0.092, 0.2, 0.26, 0.345]
    ]
    residuals = [abs(op.moments(u, x) - spatial(op, u, x)) for u, x in tests]
    x = np.linspace(0.05, 0.35, 151)
    score = op.c.values(x)
    contact = np.stack([np.ones_like(x), score[:, 0] / (1 - score[:, 0]), score[:, 1]], 1)
    init = abs(op.moments(0.0, x) - contact).max()
    worst = np.max(residuals, axis=0)
    if max(*worst, init) > 2e-10:
        raise ArithmeticError((worst, init))
    return dict(
        spatial_cases=len(tests), max_spatial=worst.tolist(), initial_cases=len(x), max_initial=init
    )


if __name__ == "__main__":
    print(json.dumps(check(), indent=2, allow_nan=False))
