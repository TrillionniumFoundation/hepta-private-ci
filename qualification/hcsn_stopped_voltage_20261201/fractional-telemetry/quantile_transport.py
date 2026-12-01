"""Conditional survivor quantile transport for a fixed original state and controls."""
from dataclasses import dataclass
from math import exp, inf, log, pi, sqrt

import numpy as np
from scipy.optimize import brentq
from scipy.special import log_ndtr


@dataclass(frozen=True)
class BrownianMargin:
    drift: float
    volatility: float

    def __post_init__(self):
        if not np.isfinite(self.drift) or not np.isfinite(self.volatility) or self.volatility <= 0:
            raise ValueError("Require finite drift and positive finite volatility.")

    def log_tail_mass(self, t, x, y):
        """Log probability of being alive and exceeding y at t for initial x>0."""
        if t <= 0 or np.any(np.asarray(x) <= 0) or np.any(np.asarray(y) < 0):
            raise ValueError("Require t>0, x>0, y>=0.")
        s = self.volatility * sqrt(t)
        z = np.asarray(y)
        first = log_ndtr((x + self.drift*t - z) / s)
        image = -2 * self.drift * x / self.volatility**2 + log_ndtr((-x + self.drift*t - z) / s)
        return first + np.log(-np.expm1(image - first))

    def survival(self, t, x):
        return np.exp(self.log_tail_mass(t, x, 0.0))

    def density(self, t, x, y):
        variance = self.volatility**2 * t
        normal = np.exp(-(y - x - self.drift * t)**2 / (2 * variance)) / sqrt(2 * pi * variance)
        return normal * (-np.expm1(-2*x*y / variance))

    def interval_mass(self, t, x, low, high):
        lower_tail = np.exp(self.log_tail_mass(t, x, low))
        if high == inf:
            return lower_tail
        return lower_tail - np.exp(self.log_tail_mass(t, x, high))

    def from_conditional_log_tail(self, t, x, log_probability):
        if log_probability >= 0:
            return 0.0
        log_surv = self.log_tail_mass(t, x, 0)
        upper = max(x + self.drift*t, 0) + 4*self.volatility*sqrt(t)

        def difference(y):
            return self.log_tail_mass(t, x, y) - log_surv - log_probability
        while difference(upper) > 0:
            upper *= 2
        return brentq(difference, 0., upper, xtol=2e-14)

    def wall_density_slope(self, t, x):
        variance = self.volatility**2 * t
        normal_at_zero = exp(-(x + self.drift*t)**2 / (2*variance)) / sqrt(2*pi*variance)
        return 2*x*normal_at_zero / (variance * self.survival(t, x))


class QuantileLift:
    def __init__(self, origin, base, endpoint):
        if not np.isfinite(origin) or origin <= 0:
            raise ValueError("Origin must be finite and strictly positive.")
        self.origin = origin
        self.base = base
        self.endpoint = endpoint

    def map(self, age, value, inverse=False):
        if value == inf:
            return inf
        if age <= 0 or value < 0:
            raise ValueError("Use a positive age and a nonnegative live margin.")
        if value == 0:
            return 0.
        source, target = (self.endpoint, self.base) if inverse else (self.base, self.endpoint)
        relative_tail = (source.log_tail_mass(age, self.origin, value)
                         - source.log_tail_mass(age, self.origin, 0))
        return target.from_conditional_log_tail(age, self.origin, relative_tail)

    def inverse_jacobian(self, age, observed, original):
        conditional_endpoint = self.endpoint.density(age, self.origin, observed) / self.endpoint.survival(age, self.origin)
        conditional_base = self.base.density(age, self.origin, original) / self.base.survival(age, self.origin)
        return conditional_endpoint / conditional_base

    def observed_marginal(self, age, values):
        return (self.base.survival(age, self.origin) / self.endpoint.survival(age, self.origin)
                * self.endpoint.density(age, self.origin, values))
