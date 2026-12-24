"""Fixed relative reset distance, Brownian increments and a deterministic refractory time."""

from dataclasses import dataclass
import json
from math import ceil, exp, isfinite, log, pi, sqrt

import numpy as np
from scipy.integrate import quad
from scipy.special import log_ndtr, ndtr

from indexed import Index


@dataclass(frozen=True)
class Reset:
    drift: float
    sigma: float
    delay: float

    def __post_init__(self):
        if not all(map(isfinite, vars(self).values())) or self.sigma <= 0 or self.delay <= 0:
            raise ValueError("expected finite drift, positive volatility and refractory time")

    def first(self, t, x):
        """Density, cumulative probability and its derivative in the initial distance."""
        if not isfinite(x) or x <= 0 or not isfinite(t):
            raise ValueError("invalid first passage arguments")
        if t <= 0:
            return 0.0, 0.0, 0.0
        s = self.sigma * sqrt(t)
        m = self.drift
        z = (x + m * t) / s
        pdf = exp(-0.5 * z * z) / sqrt(2 * pi)
        reflected = exp(-2 * m * x / self.sigma**2 + log_ndtr((-x + m * t) / s))
        cdf = ndtr(-z) + reflected
        return x * pdf / (s * t), cdf, -2 * pdf / s - 2 * m / self.sigma**2 * reflected

    def population(self, t, x):
        if not isfinite(x) or x <= 0 or not isfinite(t):
            raise ValueError("invalid renewal arguments")
        rate = count = gradient = 0.0
        for i in range(max(0, ceil(t / self.delay))):
            f, p, b = self.first(t - i * self.delay, (i + 1) * x)
            rate += f
            count += p
            gradient += (i + 1) * b
        return rate, count, gradient

    def refractory(self, t, x):
        current = self.population(t, x)
        previous = self.population(t - self.delay, x)
        return current[1] - previous[1], current[2] - previous[2]

    def limit(self, x):
        if not isfinite(x) or x <= 0:
            raise ValueError("positive reset distance required")
        return 1 / (self.delay - x / self.drift) if self.drift < 0 else 0.0


def integrate(f, t, h):
    if t <= 0:
        return 0.0
    points = [j * h for j in range(1, ceil(t / h)) if j * h < t]
    return quad(f, 0, t, epsabs=3e-12, epsrel=3e-12, limit=300, points=points)[0]


def validate(cell):
    h = cell.delay
    records = []
    for x in [0.11, 0.24, 0.39]:
        for t in [0.08, h, 0.37, 0.60, 1.07, 2.43]:
            rate, count, grad = cell.population(t, x)
            r, dr = cell.refractory(t, x)
            f, p, _ = cell.first(t, x)

            def convolution(j):
                return integrate(
                    lambda a: cell.population(a, x)[0] * cell.first(t - h - a, x)[j], t - h, h
                )

            renewal_rate = f + convolution(0)
            renewal_count = p + convolution(1)
            active = (
                1
                - p
                + integrate(
                    lambda a: cell.population(a, x)[0] * (1 - cell.first(t - h - a, x)[1]), t - h, h
                )
            )
            numerical_r = integrate(lambda a: cell.population(a, x)[0], t, h) - integrate(
                lambda a: cell.population(a, x)[0], t - h, h
            )
            delta = 1e-5
            fd = (cell.refractory(t, x + delta)[0] - cell.refractory(t, x - delta)[0]) / (2 * delta)
            if not 0 <= r <= 1 or not 0 <= active <= 1 or min(count, rate) < 0:
                raise ArithmeticError("invalid mass")
            records.append(
                [
                    abs(rate - renewal_rate),
                    abs(count - renewal_count),
                    abs(r + active - 1),
                    abs(r - numerical_r),
                    abs(fd - dr),
                ]
            )
    errors = np.max(records, axis=0)
    if max(errors[:4]) > 1e-9 or errors[-1] > 2e-7:
        raise ArithmeticError(errors)

    # A single continuous boundary message sets the constant reset distance of the next cell.
    def two_layer(input_shift):
        a, da = cell.refractory(0.47, 0.16 - input_shift)
        first_message = 0.4 * a
        b, db = cell.refractory(0.68, 0.24 - first_message)
        return first_message, 0.4 * b, 0.4**2 * da * db

    first, second, d = two_layer(0)
    eps = 1e-6
    numerical = (two_layer(eps)[1] - two_layer(-eps)[1]) / (2 * eps)
    if abs(d - numerical) > 2e-8 or abs(d) < 1e-8:
        raise ArithmeticError("two-layer sensitivity")
    return dict(
        settings=vars(cell),
        points=len(records),
        errors=dict(
            zip(
                ("renewal_rate", "renewal_count", "mass", "refractory", "boundary_derivative"),
                errors,
            )
        ),
        at_reset_024=dict(
            ever_hit=exp(-2 * max(cell.drift, 0.0) * 0.24 / cell.sigma**2),
            long_run_rate=cell.limit(0.24),
            at_t_243_rate_and_count=cell.population(2.43, 0.24)[:2],
        ),
        cascade=dict(lower=first, upper=second, derivative=d, derivative_error=abs(d - numerical)),
    )


if __name__ == "__main__":
    a = Index()
    b = Index(growth=0.03, beta=0.06, rho=0.1)
    cells = [Reset(i.ordinary_drift(i.reduce().p), i.reduce().p.sigma, 0.2) for i in [a, b]]
    cells.extend([Reset(0.0, 0.30, 0.2), Reset(-0.15, 0.30, 0.2)])
    print(json.dumps([validate(c) for c in cells], indent=2, allow_nan=False))
