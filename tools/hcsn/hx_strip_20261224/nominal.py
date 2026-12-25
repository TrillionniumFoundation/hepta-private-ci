"""Fixed face per vintage. Only the principal issuance rate follows an exponential trend."""

from dataclasses import replace
from math import sqrt
import numpy as np
from scipy.special import ndtr
from strip import Contract
from killed import Killed


class Nominal(Killed):
    """An operational-clock problem. Debt units and old coupons stay fixed after issue."""

    def __init__(self, growth, contract=Contract(), *, reservation=0.0):
        p = contract
        if not (
            np.isfinite(growth)
            and np.isfinite(reservation)
            and reservation >= 0.0
            and all(np.isfinite(list(vars(p).values())))
            and 0 < p.delta < p.r - growth < p.q
            and 0 < p.delta < p.r < p.q
            and 0 < p.coupon < p.q
            and 0 < p.alpha <= 1
            and 0 <= p.tax < 1
            and p.sigma > 0
            and p.m > 0
            and abs(growth * p.m) <= 0.5
        ):
            raise ValueError("rate profile")
        self.physical = p
        self.growth = b = growth
        # Keep the bond discount q. Only the equity resolvent has discount r-b.
        self.p = replace(p, r=p.r - b)
        self.var = p.sigma**2
        self.mu = self.p.r - p.delta - self.var / 2
        self.a = a = self.mu / self.var
        self.s = s = p.sigma * sqrt(p.m)
        z = sqrt(a * a + 2 * self.p.r / self.var)
        zq = sqrt(a * a + 2 * p.q / self.var)
        self.eta, self.gamma = z - a, z + a
        if min(self.eta - 1, zq - z) < 1e-6:
            raise ValueError("roots")
        m, q = p.m, p.q
        self.retire = np.exp(-b * m)
        self.face = M = 1.0 if b == 0 else -np.expm1(-b * m) / (b * m)
        self.A = A = (1 - p.coupon / q) / m
        self.D = D = A * np.exp(-q * m)
        # Subtract the normalized immediate exercise value before solving the ODE.
        self.reservation = reservation
        self.cost = (
            self.p.r * reservation
            + (1 - p.tax) * p.coupon * M
            + self.retire / m
            - p.coupon / (q * m)
            - D
        )

        def phi(t):
            return (ndtr(t * s) - np.exp((z * z - t * t) * s * s / 2) * ndtr(-z * s)) / (z + t)

        inv = phi(zq) + phi(-zq)
        self.B = (self.cost / self.eta + D * (phi(a) + phi(-a)) + p.coupon / (q * m) * inv) / (
            p.delta / (self.eta - 1) + p.alpha / (m * M) * inv
        )
        self.boundary_response = (self.p.r / self.eta) / (
            p.delta / (self.eta - 1) + p.alpha / (m * M) * inv
        )
        self.Q = Q = (p.alpha * self.B / M - p.coupon / q) / m
        self.g0 = p.delta * self.B - self.cost - D + Q

        def slope(rate):
            root = sqrt(a * a + 2 * rate / self.var)
            pdf = np.exp(-0.5 * (root * s) ** 2) / sqrt(2 * np.pi)
            return -a + root * (1 - 2 * ndtr(root * s)) - 2 * pdf / s

        def jslope(rate):
            root = sqrt(a * a + 2 * rate / self.var)
            return (2 * ndtr(root * s) - 1) / (self.var * root)

        self.new_slope = D * slope(0) - Q * slope(q)
        self.book_slope = self.book(slope, jslope)
        if not (
            0 < Q < D and self.g0 < 0 and self.book_slope < 0 < self.new_slope < p.delta * self.B
        ):
            raise ValueError("slope bracket")
        self.weight = w = self.new_slope / (self.new_slope - self.book_slope)
        self.cap = q * Q / (q * Q + (A - Q) * max(1.0, self.retire) / (m * M))
        self.loss0 = (1 - w) * (D - Q) + w * self.book(lambda _: 1.0, lambda _: 0.0)
        if not (0 < w < self.cap < 1 and self.loss0 > 0):
            raise ValueError("loss clock")

    def book(self, h, j):
        """Apply the actual face-weighted outstanding-loss functional to a hit transform."""
        m, q, b = self.p.m, self.p.q, self.growth
        e = self.retire
        hq = h(q)
        if b == 0:
            ratio = j(q)
            hv = hq
        elif abs(m * b) < 0.01:
            # The divided difference integrates the first clock moment over discount.
            r = sqrt(3 / 5)
            ratio = (
                5 * j(q - b * (1 - r) / 2) + 8 * j(q - b / 2) + 5 * j(q - b * (1 + r) / 2)
            ) / 18
            hv = hq + b * ratio
        else:
            hv = h(q - b)
            ratio = (hv - hq) / b
        asset = self.A * (e * hv - np.exp(-q * m) * h(0)) / (q - b)
        return (asset + self.Q * (e * ratio - m * self.face * hq)) / (m * self.face)

    def cash(self, x):
        p = self.p
        return (
            p.delta * self.B * np.exp(x)
            - self.cost
            - self.D * self.hit(p.m, x, 0)
            + self.Q * self.hit(p.m, x, p.q)
        )

    def moments(self, u, x):
        """Killed survival, excess equity/B and normalized inventory loss at elapsed time u."""
        u, x = np.broadcast_arrays(np.asarray(u, float), np.asarray(x, float))
        if not np.all(np.isfinite(x) & np.isfinite(u) & (u >= 0) & (u <= 10) & (x > 0) & (x <= 2)):
            raise ValueError("positive release distance <=2 and age in [0,10] required")
        p = self.p
        q, m, r = p.q, p.m, p.r
        f = self.hit(u, x, 0)
        df = self.hit(u + m, x, 0) - f
        dg = self.hit(u + m, x, q) - self.hit(u, x, q)

        def h(z):
            if z == 0:
                return df
            if z == q:
                return np.exp(q * u) * dg
            return np.exp(z * u) * (self.hit(u + m, x, z) - self.hit(u, x, z))

        def j(z):
            up, vp = self.hit(u + m, x, z, moment=True)
            lo, vl = self.hit(u, x, z, moment=True)
            return np.exp(z * u) * (vp - vl - u * (up - lo))

        loss = (
            (1 - self.weight) * (self.D * df - self.Q * h(q)) + self.weight * self.book(h, j)
        ) / self.loss0
        right = self.infinity(x, r, self.mu)
        tail = right - self.hit(u, x, r)
        tail_m = right - self.hit(u + m, x, r)

        def carry(k, difference):
            return (np.exp(-k * u) * difference + np.exp(k * m) * tail_m - tail) / k

        tilt = self.mu + self.var
        alive = np.exp(-p.delta * u) * (1 - self.hit(u, x, 0.0, tilt))
        asset = np.exp(x) * (
            alive - self.infinity(x, p.delta, tilt) + self.hit(u, x, p.delta, tilt)
        )
        fixed = (np.exp(-r * u) * (1 - f) - tail) / r
        value = np.exp(r * u) * (
            asset
            + (-self.cost * fixed - self.D * carry(r, df) + self.Q * carry(r - q, dg)) / self.B
        )
        return np.stack([1 - f, value, loss], -1)
