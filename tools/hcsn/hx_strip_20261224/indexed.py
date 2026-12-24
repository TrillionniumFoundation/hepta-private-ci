"""A two-factor indexed contract. Check the original unscaled generator numerically."""

from dataclasses import dataclass
import json
from math import exp, log, pi, sqrt

import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr

from strip import Contract, Strip


@dataclass(frozen=True)
class Index:
    growth: float = 0.02
    beta: float = 0.12
    rho: float = 0.20
    asset_vol: float = 0.30
    rate: float = 0.10
    debt_rate: float = 0.13

    def reduce(self):
        if not (0 <= self.beta and -1 <= self.rho <= 1 and self.asset_vol > 0):
            raise ValueError("invalid factors")
        v = self.asset_vol**2 + self.beta**2 - 2 * self.asset_vol * self.beta * self.rho
        if not v > 0:
            raise ValueError("degenerate relative diffusion")
        p = Contract(r=self.rate - self.growth, q=self.debt_rate - self.growth, sigma=sqrt(v))
        return Strip(p)

    def ordinary_drift(self, p):
        return self.rate - p.delta - self.growth - 0.5 * self.asset_vol**2 + 0.5 * self.beta**2


def check(profile):
    curve = profile.reduce()
    p = curve.p
    mu = profile.ordinary_drift(p)
    tilted = p.r - p.delta - p.sigma**2 / 2
    loading = profile.beta * (profile.rho * profile.asset_vol - profile.beta) / p.sigma
    if abs(tilted - mu - loading * p.sigma) > 1e-14:
        raise ArithmeticError("change of scale")

    def price(v, s, u):
        # Return total dollar equity and the price per unit of maturity time.
        x = log(v / (curve.B * s))
        if x <= 0:
            return np.array([0.0, p.alpha * v / p.m])
        if u == 0:
            debt = 1 / p.m
        else:
            width = p.sigma * sqrt(u)

            def hit(z):
                return sum(exp((k - curve.a) * x) * ndtr(-x / width - k * width) for k in (z, -z))

            debt = (
                p.coupon / (p.q * p.m)
                + curve.A * exp(-p.q * u) * (1 - hit(curve.a))
                + curve.Q * hit(curve.zq)
            )
        call = curve.values(x)[0]
        return s * np.array([curve.B * call / (1 - call), debt])

    def joint_loss(x, u):
        # Conditional scale at a first hit under the original (untilted) ratio law.
        def integrand(t):
            density = (
                x
                * exp(-((x + mu * t) ** 2) / (2 * p.sigma**2 * t))
                / (p.sigma * sqrt(2 * pi * t**3))
            )
            scale = exp(
                profile.growth * t - 0.5 * loading**2 * t - loading * (x + mu * t) / p.sigma
            )
            return (
                density
                * scale
                * exp(-profile.debt_rate * t)
                * (curve.A * exp(-p.q * (u - t)) - curve.Q)
            )

        return quad(integrand, 0, u, epsabs=1e-13, epsrel=1e-12)[0]

    offsets = np.arange(-2, 3)
    d1 = np.array([1.0, -8.0, 0.0, 8.0, -1.0]) / 12
    d2 = np.array([-1.0, 16.0, -30.0, 16.0, -1.0]) / 12
    residuals = []
    discount_errors = []
    boundary_errors = []
    for s in [0.37, 1.0, 2.7]:
        vb = s * curve.B
        boundary_errors.append(max(abs(price(vb, s, p.m) - [0.0, p.alpha * vb / p.m])) / s)
        for x in [0.025, 0.17, 0.41, 0.72]:
            v = vb * exp(x)
            for u in [0.3, 1.1, 2.0]:
                step = 0.0008
                h, k = step * v, step * s
                grid = np.array(
                    [[price(v + i * h, s + j * k, u) for j in offsets] for i in offsets]
                )
                dv, dv2 = d1 @ grid[:, 2] / h, d2 @ grid[:, 2] / h**2
                ds, ds2 = d1 @ grid[2] / k, d2 @ grid[2] / k**2
                cross = np.einsum("i,j,ijk->k", d1, d1, grid) / (h * k)
                center = grid[2, 2]
                dt = d1 @ np.array([price(v, s, u + i * step)[1] for i in offsets]) / step
                op = (
                    (profile.rate - p.delta) * v * dv
                    + profile.growth * s * ds
                    + 0.5 * ((v * profile.asset_vol) ** 2 * dv2 + (s * profile.beta) ** 2 * ds2)
                )
                op += profile.rho * v * s * profile.asset_vol * profile.beta * cross
                cash = p.delta * v - (1 - p.tax) * s * p.coupon + price(v, s, p.m)[1] - s / p.m
                residuals.append(
                    [
                        abs(op[0] - profile.rate * center[0] + cash) / s,
                        abs(op[1] - profile.debt_rate * center[1] + s * p.coupon / p.m - dt) / s,
                    ]
                )
                safe = p.coupon / (p.q * p.m) + curve.A * exp(-p.q * u)
                discount_errors.append(abs(safe - center[1] / s - joint_loss(x, u)))
                boundary_errors.append(abs(price(v, s, 0)[1] / s - 1 / p.m))
    worst = np.max(residuals, axis=0)
    if max(worst) > 2e-7 or max(discount_errors) > 2e-11 or max(boundary_errors) > 1e-13:
        raise ArithmeticError((worst, max(discount_errors), max(boundary_errors)))
    return dict(
        index=vars(profile),
        B=curve.B,
        w=curve.weight,
        ordinary_drift=mu,
        scaled_drift=tilted,
        unweighted_ever_hit_at_024=exp(-2 * max(mu, 0.0) * 0.24 / p.sigma**2),
        points=len(residuals),
        max_generator=worst.tolist(),
        max_joint_loss=max(discount_errors),
        max_boundary=max(boundary_errors),
    )


if __name__ == "__main__":
    panel = [
        Index(),
        Index(growth=0.03, beta=0.06, rho=0.10),
        Index(growth=0.016, beta=0.09, rho=0.12, asset_vol=0.295),
        Index(growth=0.026, beta=0.135, rho=0.17, asset_vol=0.302),
    ]
    print(json.dumps([check(p) for p in panel], indent=2, allow_nan=False))
