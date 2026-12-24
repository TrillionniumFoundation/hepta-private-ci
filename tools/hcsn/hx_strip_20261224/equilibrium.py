"""Constant-drive stationary laws of the discounted continuous population."""

import json

import numpy as np
from scipy.integrate import quad_vec
from scipy.optimize import brentq
from scipy.special import ndtr

from spectrum import Tail


class Stationary(Tail):
    def mass(self, x):
        c = self.c
        q, m, r, d = c.p.q, c.p.m, c.p.r, c.p.delta
        f, j0 = self.hit(m, x, 0.0, moment=True)
        g, j = self.hit(m, x, q, moment=True)
        s = 1 - f
        I0 = m * s + j0
        Iq = (1 - np.exp(-q * m) * s - g) / q
        Uq = (Iq - m * np.exp(-q * m) * s - j) / q
        put = (c.c0 * I0 + c.c1 * Iq + c.c2 * Uq) / c.loss0

        def resolvent(z):
            # z only discounts the fixed source g, including a fixed B, mu, q and r-delta.
            a = self.mu / self.var
            t = np.sqrt(a * a + 2 * z / self.var)
            e = np.exp(-(a + t) * x)
            v = np.sqrt(m * self.var)
            tail = e * ndtr(x / v - t * v) - np.exp((-a + t) * x) * ndtr(-x / v - t * v)
            A0 = (f + np.exp(z * m) * tail - e) / z
            Aq = (g + np.exp((z - q) * m) * tail - e) / (z - q)
            n = self.mu + self.var
            gap = z - (r - d)
            growth = -np.expm1(-(n + np.sqrt(n * n + 2 * gap * self.var)) * x / self.var) / gap
            return d * np.exp(x) * growth + (-c.cost * (1 - e) / z - c.D * A0 + c.Q * Aq) / c.B

        call = -resolvent(r + 1j * 1e-18).imag / 1e-18
        return np.stack([-x / self.mu, call, put], -1)

    def integrate(self, x):
        def integrand(u):
            a, c, p = self.fields(u, x)
            return np.array([np.exp(-self.c.p.r * u) * c, p])

        # The effective discount of the equity pole is delta, giving a tiny residual here.
        main = quad_vec(
            integrand, 0.0, 1400.0, epsabs=2e-11, epsrel=2e-11, points=[0.1, 0.5, 1, 5, 10, 100]
        )[0]
        # The Put has no outer discount. Integrate its remaining density in log time,
        # without forming exp(q*u) at very large ages.
        c = self.c
        s, w = np.polynomial.legendre.leggauss(24)
        s = (s + 1) * c.p.m / 2
        k = (c.c0 + (c.c1 + c.c2 * s) * np.exp(-c.p.q * s)) / c.loss0

        def tail(logu):
            t = np.exp(logu) + s
            f = (
                x
                * np.exp(-((x + self.mu * t) ** 2) / (2 * self.var * t))
                / np.sqrt(2 * np.pi * self.var * t**3)
            )
            return np.exp(logu) * c.p.m / 2 * ((w * k) @ f)

        extra = quad_vec(tail, np.log(1400.0), np.log(1e6), epsabs=1e-13, epsrel=1e-13)[0]
        return main + np.array([0.0, extra]), extra

    def level(self, b, d):
        a, c, p = self.mass(0.2 - b).T
        v = 1 + 0.7 * np.tanh(d + 4 * b)
        Z = a + 0.2 * v
        return np.array([c / Z, (p + 0.2 * v) / Z, v / Z, 0.2 * v / Z])

    def check(self):
        xs = np.linspace(0.065, 0.335, 9)
        numeric = [self.integrate(x) for x in xs]
        errors = [abs(self.mass(x)[1:] - value) for x, (value, _) in zip(xs, numeric)]
        worst = np.max(errors, axis=0)
        if max(worst) > 1e-9:
            raise ArithmeticError(worst)
        out = []
        anchors = {"start": self.moments(0.0, 0.2)[1:], "stationary": self.level(0.0, 0.0)[:2]}
        grid = np.linspace(-0.135, 0.135, 1501)
        for name, (c0, p0) in anchors.items():

            def phi(b, d):
                c, p, _, _ = self.level(b, d)
                return 0.135 * np.tanh(8 * (c - c0) + 6 * (p - p0))

            for d in (-4.0, -1.0, 0.0, 1.0, 4.0):

                def residual(b):
                    return b - phi(b, d)

                b = brentq(residual, -0.135, 0.135, xtol=1e-15)
                z = grid - phi(grid, d)
                inc = float(np.diff(z).min() / (grid[1] - grid[0]))
                call, put, intensity, rest = self.level(b, d)
                h = 1e-5
                db = (phi(b + h, d) - phi(b - h, d)) / (2 * h)
                dd = (phi(b, d + h) - phi(b, d - h)) / (2 * h)
                slope = dd / (1 - db)
                out.append(
                    dict(
                        reference=name,
                        drive=d,
                        b=float(b),
                        residual=float(abs(residual(b))),
                        min_grid_secant=inc,
                        source_slope=float(db),
                        input_slope=float(slope),
                        rate=float(intensity),
                        refractory=float(rest),
                        call=float(call),
                        put=float(put),
                    )
                )
        if any(
            v["residual"] > 1e-12 or abs(v["rate"] * 0.2 - v["refractory"]) > 1e-14 for v in out
        ):
            raise ArithmeticError("flow")
        return dict(
            quadrature=len(xs),
            max_errors=worst.tolist(),
            max_put_after_1400=float(max(v for _, v in numeric)),
            panel=out,
        )


if __name__ == "__main__":
    print(json.dumps(Stationary().check(), indent=2, allow_nan=False))
