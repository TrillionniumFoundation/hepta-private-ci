"""Spectral reduction of old Brownian cohorts with an explicit equity growth mode."""

import json
from math import pi
import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.special import ndtr

from killed import Killed

MIN_X = 0.065
MAX_X = 0.335
WINDOW = 160


class Tail(Killed):
    """Closed-form comparison without cancellation of rounded infinite-time CDFs."""

    def remaining(self, u, x, z, mu=None, moment=False):
        if mu is None:
            mu = self.mu
        a = mu / self.var
        root = np.sqrt(a * a + 2 * z / self.var)
        t = np.sqrt(self.var * u)
        a1 = np.exp((-root - a) * x) * ndtr(x / t - root * t)
        b1 = np.exp((root - a) * x) * ndtr(-x / t - root * t)
        if moment:
            return a1 - b1, x * (a1 + b1) / (self.var * root)
        return a1 - b1

    def fields(self, u, x):
        c = self.c
        r, q, m, delta = c.p.r, c.p.q, c.p.m, c.p.delta
        surv = self.remaining(u, x, 0.0)
        df = surv - self.remaining(u + m, x, 0.0)
        g, j = self.remaining(u, x, q, moment=True)
        gm, jm = self.remaining(u + m, x, q, moment=True)
        dg = g - gm
        put = (c.c0 * df + np.exp(q * u) * (c.c1 * dg + c.c2 * (j - jm - u * dg))) / c.loss0
        tr = self.remaining(u, x, r)
        trm = self.remaining(u + m, x, r)

        def carry(k, d):
            return (np.exp(-k * u) * d + np.exp(k * m) * trm - tr) / k

        nu = self.mu + self.var
        gone = -np.expm1(-2 * nu * x / self.var)
        stock = np.exp(x) * (
            np.exp(-delta * u) * (gone + self.remaining(u, x, 0.0, nu))
            - self.remaining(u, x, delta, nu)
        )
        fix = (np.exp(-r * u) * surv - tr) / r
        call = np.exp(r * u) * (
            stock + (-c.cost * fix - c.D * carry(r, df) + c.Q * carry(r - q, dg)) / c.B
        )
        return np.stack([surv, call, put], -1)


class Modes:
    """Retain positive sine amplitudes through the first common zero."""

    def __init__(self, order=8):
        self.op = op = Tail()
        c = op.c
        p = c.p
        a = op.mu / op.var
        self.rate = p.r
        self.growth = p.r - p.delta
        if not (a < 0 and a + 1 > 0):
            raise ValueError("contract drift")
        self.a = a
        cut = pi / MAX_X
        edges = np.array([0, 0.005, 0.02, 0.08, 0.32, 1.0, 3.0, 6.0, cut])
        x, w = leggauss(order)
        l, h = edges[:-1, None], edges[1:, None]
        k = ((h + l + (h - l) * x) / 2).flatten()
        weights = ((h - l) * w / 2).flatten()
        lam = 0.5 * op.var * (k * k + a * a)
        self.lam = lam
        self.k = k
        self.coeff = weights * op.var * k / (pi * lam)
        F = -np.expm1(-lam * p.m)
        z = lam + p.q
        G = -np.expm1(-z * p.m) * lam / z
        J = (1 - (1 + z * p.m) * np.exp(-z * p.m)) * lam / z**2
        self.put = (c.c0 * F + c.c1 * G + c.c2 * J) / c.loss0
        self.call = (p.delta * lam / (lam + self.growth) + (-c.cost - c.D * F + c.Q * G) / c.B) / (
            p.r + lam
        )
        if not (self.coeff > 0).all():
            raise ArithmeticError("nonpositive quadrature")

    def start(self, u, x):
        u, x = np.asarray(u), np.asarray(x)
        if np.any(x < MIN_X - 1e-15) or np.any(x > MAX_X + 1e-15) or np.any(u < 0):
            raise ValueError("outside calibrated release band")
        mass = (
            np.exp(-self.a * x[..., None] - u[..., None] * self.lam)
            * np.sin(x[..., None] * self.k)
            * self.coeff
        )
        pole = np.exp(x + self.growth * u) * (-np.expm1(-2 * (self.a + 1) * x))
        return mass, pole

    def fields(self, u, x):
        v, pole = self.start(u, x)
        return np.stack([v.sum(-1), v @ self.call + pole, v @ self.put], -1)


def validate():
    op = Tail()
    x = np.linspace(MIN_X, MAX_X, 33)[None, :]
    u = np.geomspace(0.03, 6, 65)[:, None]
    direct = float(abs(op.fields(u, x) - op.moments(u, x)).max())
    if direct > 1e-11:
        raise ArithmeticError("tail form")
    u = np.geomspace(WINDOW * 0.03, 750, 201)[:, None]
    expected = op.fields(u, x)
    if not np.isfinite(expected).all() or expected.min() <= 0:
        raise ArithmeticError("direct field")
    panels = []
    for order in (3, 5, 8, 12):
        tab = Modes(order)
        actual = tab.fields(u, x)
        residual = abs(expected - actual)
        error = (residual / expected).max(axis=(0, 1))
        row = dict(
            modes=len(tab.k),
            relative=error.tolist(),
            max_active=float(residual[..., 0].max()),
            min_put=float(tab.put.min()),
            max_put=float(tab.put.max()),
        )
        panels.append(row)
    if max(panels[2]["relative"]) > 1e-6:
        raise ArithmeticError(panels)
    h = WINDOW * 0.03
    k = pi / MAX_X
    # Bound the omitted survival integral using 1/frequency <= frequency / cutoff^2.
    c = 0.5 * op.var * h
    a = op.mu / op.var
    omitted = np.exp(-a * MAX_X - c * (a**2 + k * k)) / (pi * c * k * k)
    return dict(
        common_points=65 * 33,
        common_error=direct,
        tail_points=201 * 33,
        omitted_survival=float(omitted),
        tests=panels,
    )


if __name__ == "__main__":
    print(json.dumps(validate(), indent=2, allow_nan=False))
