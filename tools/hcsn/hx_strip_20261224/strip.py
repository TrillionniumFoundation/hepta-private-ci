"""He–Xiong equity and a smoothly pasted portfolio of credit losses.

P=1, common coupon C, q=liquidity-adjusted rate. A single firm's *readout*
mixes newly issued and outstanding debt. It does not reprice the equity.
"""

from dataclasses import dataclass

import numpy as np
from scipy.special import ndtr


@dataclass(frozen=True)
class Contract:
    r: float = 0.08
    delta: float = 0.04
    alpha: float = 0.8
    tax: float = 0.27
    coupon: float = 0.0066
    sigma: float = 0.30
    q: float = 0.11
    m: float = 2.0


class Strip:
    """Sufficient monotone profile. Formulae are for a fixed contract."""

    def __init__(self, contract=Contract()):
        p = self.p = contract
        if not (
            all(np.isfinite(list(vars(p).values())))
            and 0 < p.delta < p.r < p.q
            and p.sigma > 0
            and p.m > 0
            and 0 < p.alpha <= 1
            and 0 <= p.tax < 1
            and 0 < p.coupon < p.q
        ):
            raise ValueError("unsupported contract")
        self.s2 = p.sigma**2
        self.a = a = (p.r - p.delta) / self.s2 - 0.5
        self.s = s = p.sigma * np.sqrt(p.m)
        z = np.sqrt(a * a + 2 * p.r / self.s2)
        self.zq = zq = np.sqrt(a * a + 2 * p.q / self.s2)
        self.eta, self.gamma = z - a, z + a
        if min(z - a - 1, zq - z) < 1e-6:
            raise ValueError("contract outside separated-root profile")

        def b(y):
            return (ndtr(y * s) - np.exp((z * z - y * y) * s * s / 2) * ndtr(-z * s)) / (z + y)

        bs = b(zq) + b(-zq)
        self.A = A = (1 - p.coupon / p.q) / p.m
        self.D = D = A * np.exp(-p.q * p.m)
        self.cost = (1 - p.tax) * p.coupon + A - D
        self.B = (self.cost / self.eta + D * (b(a) + b(-a)) + (1 / p.m - A) * bs) / (
            p.delta / (self.eta - 1) + p.alpha / p.m * bs
        )
        self.Q = Q = p.alpha * self.B / p.m - p.coupon / (p.q * p.m)
        self.g0 = (p.delta + p.alpha / p.m) * self.B - (1 - p.tax) * p.coupon - 1 / p.m
        pdf = lambda x: np.exp(-x * x / 2) / np.sqrt(2 * np.pi)
        fx = -2 * pdf(a * s) / s - 2 * a * ndtr(a * s)
        gx = -a + zq * (1 - 2 * ndtr(zq * s)) - 2 * pdf(zq * s) / s
        tx = (2 * ndtr(zq * s) - 1) / (self.s2 * zq)
        self.new_slope = D * fx - Q * gx
        rm = p.q * p.m
        self.book_slope = -D / rm * fx + (A / rm - Q) * gx + Q / p.m * tx
        if not (0 < Q < D and self.g0 < 0 and self.book_slope < 0 < self.new_slope < p.delta * self.B):
            raise ValueError("missing slope bracket or equity monotonicity bound")
        self.weight = w = self.new_slope / (self.new_slope - self.book_slope)
        self.cap = rm * Q / (A - Q + rm * Q)
        self.c0, self.c1, self.c2 = D * (1 - w - w / rm), w * A / rm - Q, w * Q / p.m
        self.loss0 = self.c0 + self.c1
        if not (0 < w < self.cap < 1 and self.loss0 > 0):
            raise ValueError("loss clock outside monotone profile")

    def hits(self, x):
        """F, G, E[T exp(-qT) 1(T<=m)] for x >= 0."""
        a, s, z = self.a, self.s, self.zq
        f = ndtr(-x / s - a * s) + np.exp(-2 * a * x) * ndtr(-x / s + a * s)
        hi = np.exp((-a + z) * x) * ndtr(-x / s - z * s)
        lo = np.exp((-a - z) * x) * ndtr(-x / s + z * s)
        return f, hi + lo, x * (lo - hi) / (self.s2 * z)

    def values(self, x):
        """Normalized equity and strip loss. Green evaluation of A7 on [0,1]."""
        x = np.asarray(x)
        if not np.isfinite(x).all() or np.any(x > 1):
            raise ValueError("expected finite log margin <= 1")
        x = np.maximum(x, 0.0)
        t, weights = np.polynomial.legendre.leggauss(24)
        y = x[..., None] * ((t + 1) / 2)
        d = x[..., None] - y
        f, g, _ = self.hits(y)
        flow = self.g0 + self.p.delta * self.B * np.expm1(y) - self.D * (f - 1) + self.Q * (g - 1)
        kernel = np.exp(-self.gamma * d) * np.expm1((self.eta + self.gamma) * d)
        equity = -x * ((kernel * flow) @ weights) / (self.s2 * (self.eta + self.gamma))
        f, g, tg = self.hits(x)
        loss = self.c0 * f + self.c1 * g + self.c2 * tg
        return np.stack([equity / (self.B + equity), np.where(x == 0, 1.0, loss / self.loss0)], -1)

    def table(self, n=256):
        """Cubic Bezier control points per segment. Exact shared endpoint tangents."""
        from scipy.interpolate import CubicSpline

        values = self.values(np.linspace(0, 1, n + 1))
        u = np.arange(n + 1)
        deriv = CubicSpline(u, values, bc_type=((1, np.zeros(2)), "not-a-knot"))(u, 1)
        ctrl = np.stack(
            (values[:-1], values[:-1] + deriv[:-1] / 3, values[1:] - deriv[1:] / 3, values[1:]), 1
        )
        if (
            not np.isfinite(ctrl).all()
            or np.min(ctrl) < 0
            or np.max(ctrl) > 1
            or np.any(np.diff(ctrl, axis=1) * [1, -1] < 0)
        ):
            raise ArithmeticError("invalid Bezier control polygon")
        return ctrl
