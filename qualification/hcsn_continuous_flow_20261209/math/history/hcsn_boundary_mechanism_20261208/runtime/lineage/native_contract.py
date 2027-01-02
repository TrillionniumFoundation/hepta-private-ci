"""Scalar float64 reference for He & Xiong (2012), JF 67(2), equations 8–12.

The equity formula evaluates the constant-coefficient resolvent analytically.
The finite-horizon renewal readout is a neural extension with fixed parameters,
an instantaneous state reset, and an absolute refractory duration.
"""
from dataclasses import dataclass
from math import exp, expm1, isfinite, pi, sqrt

from math import erfc, log

def ndtr(x):
    return .5 * erfc(-x / sqrt(2.))

def log_ndtr(x):
    y=ndtr(x)
    if y:
        return log(y)
    # Mills asymptotic at underflow, beyond the domain used by bounded probes.
    t=1/(x*x)
    return -x*x/2 - log(-x) - log(2*pi)/2 + log(1-t+3*t*t-15*t**3)



@dataclass(frozen=True)
class Parameters:
    rate: float = 0.08
    dividend: float = 0.02
    volatility: float = 0.23
    premium: float = 0.01
    maturity: float = 1.0
    tax: float = 0.27
    recovery: float = 0.60
    annual_coupon: float = 6.39
    aggregate_face: float = 61.68


def cdf_laplace(exponent, center, width):
    """Integral over y>=0 of exp(-exponent*y)*Phi((center-y)/width)."""
    point = center / width
    if abs(exponent) * (abs(center) + width) < 1e-5:
        density = exp(-point**2 / 2) / sqrt(2 * pi)
        probability = ndtr(point)
        # Small-exponent expansion via three truncated Gaussian moments.
        m0 = center * probability + width * density
        m1 = ((center**2 + width**2) * probability + center * width * density) / 2
        m2 = (
            (center**3 + 3 * center * width**2) * probability
            + (center**2 + 2 * width**2) * width * density
        ) / 3
        return m0 - exponent * m1 + exponent**2 * m2 / 2
    log_first = log_ndtr(point)
    log_second = (
        -exponent * center
        + (exponent * width) ** 2 / 2
        + log_ndtr(point - exponent * width)
    )
    # The difference is signed. Scaling by the larger exponent avoids overflow
    # in the expm1 factor when integrating deep in a Gaussian tail.
    if log_first >= log_second:
        return exp(log_first) * (-expm1(log_second - log_first)) / exponent
    return exp(log_second) * expm1(log_first - log_second) / exponent


class RolloverCell:
    """Analytic continuation values on the nondegenerate Table I model domain."""

    def __init__(self, params=Parameters()):
        self.params = p = params
        if not all(isfinite(x) for x in vars(p).values()):
            raise ValueError("Parameters must be finite.")
        if min(p.rate, p.dividend, p.volatility, p.maturity, p.aggregate_face) <= 0:
            raise ValueError("Rates, maturity, volatility and aggregate face must be positive.")
        if min(p.premium, p.annual_coupon) < 0 or not (0 <= p.tax <= 1 and 0 <= p.recovery <= 1):
            raise ValueError("Invalid coupon, premium, tax or recovery.")
        self.q = p.rate + p.premium
        self.variance = p.volatility**2
        self.drift = p.rate - p.dividend - self.variance / 2
        self.pos, self.neg = self._roots(p.rate)
        self.scale = (self.pos - self.neg) * self.variance / 2
        self.width = p.volatility * sqrt(p.maturity)
        self.coupon = p.annual_coupon / p.maturity
        self.face = p.aggregate_face / p.maturity
        self.amortized = self.coupon / self.q
        self.terminal = (self.face - self.amortized) * exp(-self.q * p.maturity)
        self.overhead = (1 - p.tax) * p.annual_coupon + self.face
        self.fixed_cash = self.amortized + self.terminal - self.overhead
        mass_integral = self._weighted_transform(0)
        discount_integral = self._weighted_transform(self.q)
        self.boundary = (
            -self.fixed_cash / self.pos
            + self.terminal * mass_integral
            + self.amortized * discount_integral
        ) / (p.dividend / (self.pos - 1) + p.recovery * discount_integral / p.maturity)
        if self.boundary <= 0:
            raise ValueError("No interior positive boundary on the selected parameters.")
        self.recovery_value = p.recovery * self.boundary / p.maturity

    def _roots(self, discount):
        root = sqrt(self.drift**2 + 2 * self.variance * discount)
        return (root - self.drift) / self.variance, (-root - self.drift) / self.variance

    def _terms(self, discount, horizon):
        root = sqrt(self.drift**2 + 2 * self.variance * discount)
        pos, neg = self._roots(discount)
        return ((pos, -root * horizon), (neg, root * horizon))

    def _weighted_transform(self, discount):
        return sum(
            cdf_laplace(self.pos - power, center, self.width)
            for power, center in self._terms(discount, self.params.maturity)
        )

    def passage(self, margin, horizon, discount=0.0):
        """Finite-horizon first-passage mass with optional exponential discount."""
        if horizon < 0 or discount < 0:
            raise ValueError("Horizon and discount must be nonnegative.")
        if margin <= 0:
            return 1.0
        if horizon == 0:
            return 0.0
        width = self.params.volatility * sqrt(horizon)
        return sum(
            exp(power * margin + log_ndtr((center - margin) / width))
            for power, center in self._terms(discount, horizon)
        )

    def passage_gradient(self, margin, horizon):
        """First-passage CDF derivative inside the continuation region."""
        if margin <= 0 or horizon <= 0:
            raise ValueError("Use a positive time and a strictly positive continuation margin.")
        width = self.params.volatility * sqrt(horizon)
        slope = 0.0
        for power, center in self._terms(0, horizon):
            point = (center - margin) / width
            slope += power * exp(power * margin + log_ndtr(point))
            slope -= exp(power * margin - point**2 / 2) / (width * sqrt(2 * pi))
        return slope

    def first_of_two(self, margin, horizon):
        """Probability at least one of two independent subunits hits by this horizon."""
        f = self.passage(margin, horizon)
        return f * (2 - f)

    def first_of_two_gradient(self, margin, horizon):
        if horizon <= 0:
            raise ValueError("Require a strictly positive horizon.")
        if margin <= 0:
            return 0.0
        return 2 * (1 - self.passage(margin, horizon)) * self.passage_gradient(margin, horizon)

    def bond(self, margin):
        if margin <= 0:
            return self.recovery_value
        m = self.params.maturity
        return (
            self.amortized
            + self.terminal * (1 - self.passage(margin, m))
            + (self.recovery_value - self.amortized) * self.passage(margin, m, self.q)
        )

    def source(self, margin):
        return self.params.dividend * self.boundary * exp(margin) + self.bond(margin) - self.overhead

    def _power_resolvent(self, x, power, derivative):
        factor = exp(power * x)
        upper = factor / (self.pos - power)
        lower = -factor * expm1((self.neg - power) * x) / (power - self.neg)
        return self.pos * upper + self.neg * lower if derivative else upper + lower

    def _passage_resolvent(self, x, discount, derivative):
        upper = lower = 0.0
        for power, center in self._terms(discount, self.params.maturity):
            factor = exp(power * x)
            upper += factor * cdf_laplace(self.pos - power, center - x, self.width)
            lower += exp(self.neg * x) * cdf_laplace(self.neg - power, center, self.width)
            lower -= factor * cdf_laplace(self.neg - power, center - x, self.width)
        return self.pos * upper + self.neg * lower if derivative else upper + lower

    def _equity_resolvent(self, x, derivative):
        if x <= 0:
            return 0.0
        return (
            self.params.dividend * self.boundary * self._power_resolvent(x, 1, derivative)
            + self.fixed_cash * self._power_resolvent(x, 0, derivative)
            - self.terminal * self._passage_resolvent(x, 0, derivative)
            + (self.recovery_value - self.amortized) * self._passage_resolvent(x, self.q, derivative)
        ) / self.scale

    def equity(self, margin):
        """Optimal equity, extended by zero to the stopping region."""
        return self._equity_resolvent(margin, derivative=False)

    def equity_gradient(self, margin):
        """Exact first derivative with respect to log(V/B) at fixed parameters."""
        return self._equity_resolvent(margin, derivative=True)

    def expected_spikes(self, margin, horizon, reset_margin, refractory):
        """Renewal count for constant coefficients and a fixed reset above the barrier."""
        if min(reset_margin, refractory) <= 0 or horizon < 0 or margin < 0:
            raise ValueError("Require positive reset and refractory, nonnegative initial margin and horizon.")
        count = 0.0
        k = 0
        while k * refractory <= horizon:
            count += self.passage(margin + k * reset_margin, horizon - k * refractory)
            k += 1
        return count
