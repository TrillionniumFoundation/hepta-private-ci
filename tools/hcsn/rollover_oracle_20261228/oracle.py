"""Independent killed-resolvent reference for the He--Xiong free boundary.

This evaluates first-passage integrals rather than Eq. (12) divided differences.
It is a binary64 quadrature reference, not an interval/global stopping proof.
Parameter order matches calibrated_operator_r11_20261031/numerics/kernel.py.
"""
from dataclasses import dataclass
import math
import warnings
from scipy.integrate import IntegrationWarning, quad
from scipy.special import log_ndtr, ndtr


@dataclass(frozen=True)
class Parameters:
    r: float
    delta: float
    sigma: float
    alpha: float
    tax: float
    liquidity: float
    maturity: float
    coupon: float
    principal: float

    def __post_init__(self):
        if not all(math.isfinite(x) for x in self.__dict__.values()):
            raise ValueError("parameters must be finite")
        if min(self.r, self.delta, self.sigma, self.maturity,
               self.coupon, self.principal) <= 0:
            raise ValueError("rates, scale, maturity and debt amounts must be positive")
        if self.liquidity < 0 or not 0 <= self.alpha <= 1 or not 0 <= self.tax < 1:
            raise ValueError("invalid liquidity, recovery or tax")

    @property
    def mu(self):
        return self.r - self.delta - self.sigma**2 / 2

    @property
    def roots(self):
        variance = self.sigma**2
        a = self.mu / variance
        z = math.hypot(a, math.sqrt(2 * self.r / variance))
        eta = 2 * self.r / (variance * (z + a)) if a >= 0 else z - a
        gamma = 2 * self.r / (variance * eta)
        return eta, gamma


def first_passage(p, x):
    """P(tau<=m), E[exp(-(r+liquidity)*tau);tau<=m] at x=log(V/b)>=0.

    Risk has nonzero right boundary derivatives. No constant extension to x<0
    is made, and these channels are not claimed to be a smooth-pasted put.
    """
    if not math.isfinite(x) or x < 0:
        raise ValueError("log-distance must be finite and nonnegative")
    if x == 0:
        return 1.0, 1.0
    variance = p.sigma**2
    width = p.sigma * math.sqrt(p.maturity)
    root = math.hypot(p.mu, math.sqrt(2 * (p.r + p.liquidity) * variance))
    f = ndtr((-x - p.mu * p.maturity) / width)
    f += math.exp(-2 * p.mu * x / variance
                  + log_ndtr((-x + p.mu * p.maturity) / width))
    g = math.exp((-p.mu + root) * x / variance
                 + log_ndtr((-x - root * p.maturity) / width))
    g += math.exp((-p.mu - root) * x / variance
                  + log_ndtr((-x + root * p.maturity) / width))
    if not math.isfinite(f + g) or not -1e-12 <= g <= f + 1e-12 or f > 1 + 1e-12:
        raise ArithmeticError("unresolved first-passage value")
    return float(f), float(g)


def boundary(p):
    """Solve the smooth-pasting resolvent identity, including zero liquidity.

    QUADPACK error estimates are heuristic, not rigorous enclosures. Reject
    nonpositive or locally inadmissible candidates, as the frozen kernel does.
    """
    eta, gamma = p.roots
    width = eta * p.sigma * math.sqrt(p.maturity)
    transition = max(0.0, -eta * p.mu * p.maturity)
    cuts = sorted({0.0, min(1.0, width), min(1.0, transition + 8 * width), 1.0})
    integrals, errors = [], []
    with warnings.catch_warnings():
        warnings.simplefilter("error", IntegrationWarning)
        for channel in (0, 1):
            def integrand(y):
                return math.exp(-y) * first_passage(p, y / eta)[channel]
            pieces = [quad(integrand, lo, hi, epsabs=2e-13, epsrel=2e-13,
                           limit=150)
                      for lo, hi in zip(cuts, cuts[1:] + [math.inf])]
            integrals.append(math.fsum(v for v, _ in pieces) / eta)
            errors.append(math.fsum(e for _, e in pieces) / eta)
    i_f, i_g = integrals
    q, m = p.r + p.liquidity, p.maturity
    c, principal = p.coupon / m, p.principal / m
    gap, discount = principal - c / q, math.exp(-q * m)
    cost = (1 - p.tax) * p.coupon - math.expm1(-q * m) * gap
    numerator = cost / eta + gap * discount * i_f + c / q * i_g
    # delta/(eta-1)=sigma^2*(gamma+1)/2 avoids cancellation near eta=1.
    denominator = p.sigma**2 * (gamma + 1) / 2 + p.alpha / m * i_g
    b = numerator / denominator
    flow = (p.delta + p.alpha / m) * b - (1 - p.tax) * p.coupon - principal
    scale = abs(p.delta * b) + abs((1 - p.tax) * p.coupon)
    scale += (abs(p.alpha * b) + p.principal) / m
    if not math.isfinite(b) or b <= 0 or flow >= -64 * math.ulp(1.0) * max(1., scale):
        raise ValueError("nonpositive or locally inadmissible boundary candidate")
    lower_denominator = denominator - p.alpha / m * errors[1]
    if lower_denominator <= 0:
        raise ArithmeticError("unresolved quadrature denominator")
    error = (abs(gap * discount) * errors[0]
             + abs(c / q - b * p.alpha / m) * errors[1]) / lower_denominator
    return {"boundary": b, "quadrature_error_estimate": error,
            "first_passage_integral": i_f, "discounted_hit_integral": i_g,
            "boundary_cash_flow": flow, "denominator": denominator}
