"""Smooth HX-feature feedback with adaptation; not a financial time solution.

The financial profile is deliberately fixed to the registered R11 BASE tuple.
Only a compact continuation chart is used. Qualification compares this scalar
closed-form specialization with the existing R11 implementation.
"""

from dataclasses import dataclass

import numpy as np
from scipy.special import ndtr


THETA = (".08", ".02", ".23", ".6", ".27", ".01", "1", "6.39", "61.68")


class FloatOps:
    number = staticmethod(float)
    sqrt = staticmethod(np.sqrt)
    exp = staticmethod(np.exp)
    cdf = staticmethod(ndtr)


class HXFormula:
    """Eq12 boundary, A7 equity and discounted first-passage channel.

    Arithmetic operations are explicit so the same mathematical expression
    can be independently evaluated with high precision and interval jets.
    This is not a replacement for the broad-domain stabilized R11 kernel.
    """

    def __init__(self, ops=FloatOps):
        self.ops = ops
        r, delta, sigma, alpha, tax, ell, maturity, coupon, principal = map(ops.number, THETA)
        self.delta, self.alpha, self.m = delta, alpha, maturity
        self.s2, self.R = sigma * sigma, r + ell
        self.a = (r - delta - self.s2 / 2) / self.s2
        self.z = ops.sqrt(self.a * self.a + 2 * r / self.s2)
        self.zt = ops.sqrt(self.a * self.a + 2 * self.R / self.s2)
        self.eta, self.gamma = self.z - self.a, self.z + self.a
        self.s, self.c = sigma * ops.sqrt(maturity), coupon / maturity
        self.gap = principal / maturity - self.c / self.R
        self.discount = ops.exp(-self.R * maturity)
        self.cost = (1 - tax) * coupon - (self.discount - 1) * self.gap
        bs = self._B(-self.zt) + self._B(self.zt)
        self.b = (self.cost / self.eta
                  + self.gap * self.discount * (self._B(-self.a) + self._B(self.a))
                  + self.c / self.R * bs) / (self.s2 * (self.gamma + 1) / 2 + alpha / maturity * bs)

    def _B(self, y):
        exp, cdf = self.ops.exp, self.ops.cdf
        return (cdf(y * self.s) - exp((self.z * self.z - y * y) * self.s * self.s / 2)
                * cdf(-self.z * self.s)) / (self.z + y)

    def _A(self, x, y):
        exp, cdf = self.ops.exp, self.ops.cdf
        result = self.ops.number(0)
        for u in (y, -y):
            exponent = (self.z * self.z - u * u) * self.s * self.s / 2
            common = -exp(exponent - self.gamma * x) * (cdf(self.z * self.s) - cdf(self.z * self.s - x / self.s))
            common += exp(exponent + self.eta * x) * cdf(-x / self.s - self.z * self.s)
            numerator = exp(-self.gamma * x) * cdf(u * self.s) + common
            numerator -= exp(-(self.a + u) * x) * cdf(-x / self.s + u * self.s)
            numerator -= exp(-(self.a - u) * x) * cdf(-x / self.s - u * self.s)
            result += numerator / (self.z - u)
        return result

    def channels(self, x):
        exp, cdf = self.ops.exp, self.ops.cdf
        equity = self.b * exp(x) - self.delta * self.b / (self.z * self.s2) * exp(-self.gamma * x) / (self.gamma + 1)
        equity -= self.cost / (self.z * self.s2) * (1 / self.eta - (exp(-self.gamma * x) - 1) / self.gamma)
        equity += (self.discount * self.gap * self._A(x, self.a)
                   - (self.alpha * self.b / self.m - self.c / self.R) * self._A(x, self.zt)) / (self.z * self.s2)
        risk = exp((-self.a + self.zt) * x) * cdf(-x / self.s - self.zt * self.s)
        risk += exp((-self.a - self.zt) * x) * cdf(-x / self.s + self.zt * self.s)
        return equity / (equity + self.b), risk, equity


@dataclass
class FeedbackCell:
    """Two-state autonomous neural ODE using stationary HX reference features.

    The equilibrium is (z,a)=(0,0) for every gain. Financial m and neural time
    are separate. The fixed asset chart never crosses the financial boundary.
    """

    center: float = .30
    width: float = .08
    epsilon: float = .10
    adaptation: float = 1.
    call_weight: float = 1.
    risk_weight: float = 1.
    orientation: int = -1

    def __post_init__(self):
        parameters = (self.center, self.width, self.epsilon, self.adaptation,
                      self.call_weight, self.risk_weight)
        if not np.isfinite(parameters).all() or min(parameters) <= 0 or self.center <= self.width:
            raise ValueError("Positive finite coefficients and center > width > 0 required")
        if self.orientation not in (-1, 1):
            raise ValueError("Chart orientation must be -1 or 1")
        self.financial = HXFormula()
        self.reference_asset = float(self.financial.b) * np.exp(self.center)
        self.q0 = float(self.feedback(0.))

    def log_distance(self, z):
        return self.center + self.orientation * self.width * np.tanh(z)

    def feedback(self, z):
        call, risk, _ = self.financial.channels(self.log_distance(z))
        return self.risk_weight * risk - self.call_weight * call

    def feedback_derivative(self, z):
        """Complex-step numerical diagnostic; not an exact training Jacobian."""
        return np.imag(self.feedback(np.asarray(z, dtype=complex) + 1e-20j)) / 1e-20

    def rhs(self, gain):
        if not np.isfinite(gain) or gain < 0:
            raise ValueError("Finite nonnegative gain required")

        def flow(_time, state):
            z, a = state
            return np.array([-z + gain * (self.feedback(z) - self.q0) - a,
                             self.epsilon * (z - self.adaptation * a)])
        return flow

    def linearization(self, gain):
        return np.array([[-1 + gain * self.feedback_derivative(0.), -1.],
                         [self.epsilon, -self.epsilon * self.adaptation]])
