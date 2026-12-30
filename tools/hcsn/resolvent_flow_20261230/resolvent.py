"""Killed-semigroup equity evaluation with a removable zero-liquidity limit.

This is an alternative formula for the existing He--Xiong problem, not a new
financial model. The pinned scalar Dual arithmetic, boundary and local ODE
series are shared; independence is only in the nonlocal equity expression.
"""
import hashlib
import importlib.util
import math
from pathlib import Path
import numpy as np

KERNEL_BLOB = "509a4811d9f6ac9b96ef8933e82bd8ad6045f040"
KERNEL_PATH = Path(__file__).resolve().parents[1] / "calibrated_operator_r11_20261031/numerics/kernel.py"
_content = KERNEL_PATH.read_bytes()
if hashlib.sha1(b"blob " + str(len(_content)).encode() + b"\0" + _content).hexdigest() != KERNEL_BLOB:
    raise ImportError("pinned R11 arithmetic and local series changed")
_spec = importlib.util.spec_from_file_location("hcsn_resolvent_shared_arithmetic", KERNEL_PATH)
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
Dual, exp, expm1, sqrt, exp_cdf = base.Dual, base.exp, base.expm1, base.sqrt, base.exp_cdf
NAMES, BASE = base.NAMES, base.BASE
_NODES, _WEIGHTS = np.polynomial.legendre.leggauss(12)
_NODES, _WEIGHTS = (_NODES + 1) / 2, _WEIGHTS / 2


class ResolventHX(base.FullHX):
    """Same financial problem, shorter semigroup-resolvent equity expression."""

    def hit_at_discount(self, x, discount):
        root = sqrt(self.a * self.a + 2 * discount / self.s2)
        first = exp_cdf((-self.a + root) * x, -x / self.s - root * self.s)
        second = exp_cdf((-self.a - root) * x, -x / self.s + root * self.s)
        derivative = x / (self.s2 * root) * (first - second)
        return first + second, derivative

    def hit_resolvent(self, x, survival_transform, hit_r):
        gap = self.R - self.r
        size = gap * self.m
        integral = None
        if size.v < .05:
            # Divided difference = integral of its analytic derivative.
            # Tangents at a zero gap remain in the executed expression.
            result = x.coerce(0.)
            for node, weight in zip(_NODES, _WEIGHTS):
                _, derivative = self.hit_at_discount(x, self.r + node * gap)
                result += weight * (self.m * exp(-gap * self.m * node)
                                    * (survival_transform - hit_r) - derivative)
            integral = result
            if size.v <= .025:
                return integral
        hit_q, _ = self.hit_at_discount(x, self.R)
        direct = ((hit_q - hit_r) + expm1(-gap * self.m)
                  * (survival_transform - hit_r)) / (-gap)
        if integral is None:
            return direct
        u = (size - .025) / .025
        blend = u ** 3 * (10 + u * (-15 + 6 * u))
        return (1 - blend) * integral + blend * direct

    def raw_equity(self, x):
        f, _ = self.first_hit(x, self.m)
        hit_r, _ = self.hit_at_discount(x, self.r)
        h = exp(-self.gamma * x)
        r_one = -expm1(-self.gamma * x) / self.r
        r_survival = ((1 - f) - exp(self.r * self.m) * (h - hit_r)) / self.r
        r_hit = self.hit_resolvent(x, h, hit_r)
        forcing = self.c / self.R - (1 - self.theta[4]) * self.theta[7] - self.p
        return (self.b * (exp(x) - h) + forcing * r_one
                + self.q * self.discount * r_survival
                + (self.alpha * self.b / self.m - self.c / self.R) * r_hit)


def evaluate(theta, x):
    """Return [b,E,F,G,debt] and derivatives [nine parameters,x].

    Uses the original controlled F64 box with liquidity extended to zero.
    Coordinates are log(V/b); x=0 returns right derivatives for F/G.
    No default-region constant extension is differentiated.
    """
    theta = np.asarray(theta, dtype=np.float64)
    lower = base.LOWER.copy()
    lower[5] = 0.
    if theta.shape != (9,) or not np.isfinite(theta).all():
        raise ValueError("nine finite financial parameters required")
    if np.any(theta < lower) or np.any(theta > base.UPPER):
        raise ValueError("outside the controlled box with nonnegative liquidity")
    if not math.isfinite(x) or not 0 <= x <= 3:
        raise ValueError("finite log-distance in [0,3] required")
    basis = np.eye(10)
    model = ResolventHX([Dual(v, basis[i]) for i, v in enumerate(theta)])
    argument = Dual(x, basis[-1])
    equity = model.equity(argument)
    f, g = model.first_hit(argument, model.m)
    debt = model.c / model.R + model.discount * model.q * (1 - f)
    debt += (model.alpha * model.b / model.m - model.c / model.R) * g
    outputs = [model.b, equity, f, g, debt]
    values = np.array([v.v for v in outputs])
    jacobian = np.array([v.g for v in outputs])
    if not np.isfinite(values).all() or not np.isfinite(jacobian).all():
        raise ArithmeticError("nonfinite value or derivative")
    return values, jacobian
