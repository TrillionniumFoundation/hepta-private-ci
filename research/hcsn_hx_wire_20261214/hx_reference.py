"""Finite-maturity He-Xiong reference and C1 two-drive channel, in float64.

Inputs are log margins x = log(V/B). See HX_DERIVATION.md for the resolvent
identity, parameter domain, boundary extensions and precision considerations.
Run python3 hx_reference.py for independent equation and gradient checks.
"""
from dataclasses import dataclass, replace
from functools import cached_property
import json

import numpy as np
from scipy.special import erfcx, ndtr

_SQRT2 = np.sqrt(2.0)
_PHI0 = 1.0 / np.sqrt(2.0 * np.pi)


def _margin(x):
    x = np.asarray(x, dtype=np.float64)
    if not np.isfinite(x).all():
        raise ValueError("log margins must be finite")
    return x


@dataclass(frozen=True)
class HX:
    """Stationary rollover coefficients. liquidity is the product xi*k."""

    r: float = 0.08
    delta: float = 0.04
    sigma: float = 0.3
    liquidity: float = 0.03
    m: float = 2.0
    P: float = 1.0
    C: float = 0.1
    alpha: float = 0.6
    tax: float = 0.27

    def __post_init__(self):
        if not np.isfinite(list(vars(self).values())).all():
            raise ValueError("coefficients must be finite")
        if min(self.r, self.delta, self.sigma, self.m, self.P) <= 0:
            raise ValueError("r, delta, sigma, m and P must be positive")
        if min(self.liquidity, self.C) < 0 or not (0 <= self.alpha <= 1 and 0 <= self.tax < 1):
            raise ValueError("invalid liquidity, coupon, recovery or tax")
        if not np.isfinite(self.B) or self.B <= 0 or self._taylor[0] <= 0:
            raise ValueError("need positive barrier and locally convex equity at contact")

    @property
    def R(self):
        return self.r + self.liquidity

    @property
    def a(self):
        return (self.r - self.delta) / self.sigma**2 - 0.5

    @property
    def s(self):
        return self.sigma * np.sqrt(self.m)

    @property
    def p(self):
        return self.P / self.m

    @property
    def cR(self):
        return self.C / (self.m * self.R)

    @property
    def D(self):
        return (self.p - self.cR) * np.exp(-self.R * self.m)

    @property
    def K(self):
        return (1 - self.tax) * self.C - (self.p - self.cR) * np.expm1(-self.R * self.m)

    def _z(self, q):
        return np.sqrt(self.a**2 + 2 * q / self.sigma**2)

    @property
    def kappa(self):
        return self.a + self._z(self.r)

    def _terms(self, x, q):
        """H_q, spatial derivative, and difference of the two image terms."""
        if not np.isfinite(q) or q < 0:
            raise ValueError("q must be finite and nonnegative")
        a, z, s = self.a, self._z(q), self.s
        u = x / s
        w = np.exp(-0.5 * (u + a * s)**2 - q * self.m)
        plus = np.exp(-(a + z) * x) * ndtr(z * s - u)
        minus = 0.5 * w * erfcx((z * s + u) / _SQRT2)
        h, diff = plus + minus, plus - minus
        hx = -a * h - z * diff - (2 * _PHI0 / s) * w
        return np.where(x == 0, 1.0, h), hx, diff

    def _tail(self, x):
        """exp(r*m)*(L-H_r) and derivative, without forming exp(r*m)."""
        a, z, s = self.a, self._z(self.r), self.s
        u = x / s
        w = np.exp(-0.5 * (u + a * s)**2)
        offset = z * s - u
        plus = np.where(
            offset >= 0,
            0.5 * w * erfcx(np.maximum(offset, 0.0) / _SQRT2),
            np.exp(np.minimum(self.r * self.m - self.kappa * x, 0.0)) * ndtr(-offset),
        )
        minus = 0.5 * w * erfcx((z * s + u) / _SQRT2)
        return plus - minus, -a * (plus - minus) - z * (plus + minus) + (2 * _PHI0 / s) * w

    def _resolvent(self, x, q, tail):
        """J_q and spatial derivative for nonnegative x, including q=r."""
        t, tx = tail
        d = self.r - q
        if abs(d) > 1e-4 * self.r:
            h, hx, _ = self._terms(x, q)
            decay, L = np.exp(-q * self.m), np.exp(-self.kappa * x)
            return (h - L + decay * t) / d, (hx + self.kappa * L + decay * tx) / d

        # Removable singularity. -dH/dq is analytic. Average it over the
        # short interval by Simpson's rule when q is nearly, but not exactly, r.
        def moment(rate):
            h, _, diff = self._terms(x, rate)
            z = self._z(rate)
            factor = 1 / (self.sigma**2 * z)
            return factor * x * diff, factor * (diff - x * (self.a * diff + z * h))

        v, vx = moment(self.r)
        if d == 0:
            decay = self.m * np.exp(-self.r * self.m)
        else:
            mid, midx = moment((q + self.r) / 2)
            end, endx = moment(q)
            v, vx = (v + 4 * mid + end) / 6, (vx + 4 * midx + endx) / 6
            decay = np.exp(-self.r * self.m) * np.expm1(d * self.m) / d
        return v + decay * t, vx + decay * tx

    @cached_property
    def B(self):
        """Endogenous V_B from value matching, growth at infinity and pasting."""
        tail = self._tail(0.0)
        j0 = self._resolvent(0.0, 0.0, tail)[1]
        jR = self._resolvent(0.0, self.R, tail)[1]
        num = self.K * self.kappa / self.r + self.D * j0 + self.cR * jR
        return float(num / (1 + self.kappa + self.alpha / self.m * jR))

    @property
    def Q(self):
        return self.alpha * self.B / self.m - self.cR

    @cached_property
    def _taylor(self):
        """E''(0+), E'''(0+), E''''(0+) from the interior equation."""
        A = self.sigma**2 / 2
        mu = self.a * self.sigma**2
        f = self.delta * self.B - (1 - self.tax) * self.C + self.alpha * self.B / self.m - self.p
        h0, hR = self._terms(0.0, 0.0)[1], self._terms(0.0, self.R)[1]
        fx = self.delta * self.B - self.D * h0 + self.Q * hR
        fxx = self.delta * self.B + (self.D * mu * h0 + self.Q * (self.R - mu * hR)) / A
        e2 = -f / A
        e3 = (-mu * e2 - fx) / A
        e4 = (self.r * e2 - mu * e3 - fxx) / A
        return e2, e3, e4

    def hit(self, x, q=0.0):
        """E[exp(-q*tau) 1{tau<=m}], with immediate stopping for x<=0."""
        return self._terms(np.maximum(_margin(x), 0.0), q)[0]

    def bond(self, x):
        """Price of one newly rolled unit, remaining maturity m."""
        return self.cR + self.D * (1 - self.hit(x)) + self.Q * self.hit(x, self.R)

    def _equity(self, x):
        x = np.maximum(_margin(x), 0.0)
        tail = self._tail(x)
        j0, j0x = self._resolvent(x, 0.0, tail)
        jR, jRx = self._resolvent(x, self.R, tail)
        k = self.kappa
        em1 = np.expm1(-k * x)
        e = self.B * (np.expm1(x) - em1) + self.K / self.r * em1 - self.D * j0 + self.Q * jR
        ex = self.B * np.exp(x) + (self.B - self.K / self.r) * k * np.exp(-k * x)
        ex = ex - self.D * j0x + self.Q * jRx
        # Avoid subtracting O(x) terms to recover an O(x^2) number.
        e2, e3, e4 = self._taylor
        small = x < 1e-3 * min(1.0, self.s, 1 / (1 + abs(self.a) + self._z(self.R)))
        e = np.where(small, x**2 * (e2 / 2 + x * (e3 / 6 + x * e4 / 24)), e)
        ex = np.where(small, x * (e2 + x * (e3 / 2 + x * e4 / 6)), ex)
        return e, ex

    def equity(self, x):
        """Equity value, in original units."""
        return self._equity(x)[0]

    def channels(self, x):
        """Normalized equity, single-drive F and C1 independent two-drive panic."""
        h = self.hit(x)
        return self.equity(x) / self.B, h, h * (2 - h)

    def channels_dx(self, x):
        """Derivatives wrt x. F has only a right derivative at zero, selected here."""
        x = _margin(x)
        h, hx, _ = self._terms(np.maximum(x, 0.0), 0.0)
        hx = np.where(x < 0, 0.0, hx)
        return self._equity(x)[1] / self.B, hx, 2 * (1 - h) * hx


def checks():
    """Re-evaluate Eq. (12), an independent killed Green integral, and derivatives."""
    from scipy.integrate import quad

    def eq12(h):
        # Original finite-maturity formula assumes a nonzero liquidity premium
        # in the separate B(-z_R) quotient. The resolvent handles zero too.
        z, zR = h._z(h.r), h._z(h.R)
        eta = z - h.a

        def b(u):
            return (ndtr(u*h.s) - np.exp((z*z - u*u)*h.s*h.s/2)*ndtr(-z*h.s)) / (z+u)

        bh = b(zR) + b(-zR)
        num = h.K / eta + h.D * (b(h.a) + b(-h.a)) + h.cR * bh
        return num / (h.delta / (eta - 1) + h.alpha * bh / h.m)

    def green(h, x):
        # Solve (r-L)E=f on the half-line by integrating the source,
        # treating the unbounded exp(x) part exactly.
        k, eta = h.kappa, h._z(h.r) - h.a

        def integrand(y):
            source = h.bond(y) - (1 - h.tax) * h.C - h.p
            weight = np.exp(-k*(x-y)) if y < x else np.exp(-eta*(y-x))
            return (weight - np.exp(-k*x-eta*y)) * source / (h.sigma**2 * h._z(h.r))

        return h.B * (np.exp(x)-np.exp(-k*x)) + sum(
            quad(integrand, lo, hi, epsabs=1e-12, epsrel=1e-12)[0]
            for lo, hi in [(0.0, x), (x, np.inf)]
        )

    err = {}
    def record(name, value, tolerance):
        measured = float(np.max(np.abs(value)))
        if not measured <= tolerance:
            raise AssertionError((name, measured, tolerance))
        err[name] = max(measured, err.get(name, 0.0))

    cases = [
        HX(), HX(liquidity=0), HX(liquidity=1e-12),
        HX(r=.08, delta=.01, sigma=.23, liquidity=.012, m=6., P=61.79, C=6.47),
        HX(delta=.10, m=.35, sigma=.4, C=.04),
        HX(r=.125, delta=.09375, sigma=.25, m=3.0),  # exactly zero log drift
    ]
    x = np.array([.01, .05, .15, .4, .85, 1.2])
    for h in cases:
        if h.liquidity > 1e-6:
            record("eq12_relative", h.B / eq12(h) - 1, 2e-12)
        for u in [.02, .3, 1.3]:
            record("equity_green_over_B", (h.equity(u) - green(h, u)) / h.B, 2e-10)
        record("value_match", np.array(h.channels(0.0)) - [0., 1., 1.], 1e-14)
        record("bond_recovery", h.bond(0.0) - h.alpha * h.B / h.m, 1e-13)
        record("contact_derivatives", np.array(h.channels_dx(0.0))[[0, 2]], 1e-14)
        if h.channels_dx(0.0)[1] >= 0:
            raise AssertionError("single-drive slope must be negative")
        # One-sided stencil probes both sides of the local Taylor switch.
        dx = 4e-4 * min(1, h.s)
        right = np.array([h.channels(i*dx) for i in range(5)])
        slope = np.array([-25,48,-36,16,-3]) @ right / (12*dx)
        record("contact_right_fd", slope - h.channels_dx(0.0), 2e-8)
        record("small_x_equity", h.equity(1e-9)/1e-18 - h._taylor[0]/2, 3e-6)
        record("homogeneity_B", replace(h, P=3*h.P, C=3*h.C).B/h.B - 3, 1e-13)

        d = 2e-5
        fd = (np.array(h.channels(x+d)) - h.channels(x-d))/(2*d)
        record("gradient_fd", fd - h.channels_dx(x), 2e-7)
        d = 1e-3
        e2m, em, e, ep, e2p = [h.equity(x+i*d) for i in [-2, -1, 0, 1, 2]]
        ex = (e2m - 8*em + 8*ep - e2p)/(12*d)
        exx = (-e2m + 16*em - 30*e + 16*ep - e2p)/(12*d*d)
        f = h.delta*h.B*np.exp(x) - (1-h.tax)*h.C + h.bond(x) - h.p
        record("eq11_fd_over_B", (h.r*e - h.sigma**2*(h.a*ex + exx/2) - f)/h.B, 1e-7)
    record("zero_liquidity_continuity", cases[2].equity(x) - cases[1].equity(x), 1e-10)
    return {"cases": len(cases), "default_B": cases[0].B,
            "default_F_right_slope": float(cases[0].channels_dx(0.0)[1]), "max_abs_errors": err}


if __name__ == "__main__":
    print(json.dumps(checks(), indent=2, sort_keys=True))
