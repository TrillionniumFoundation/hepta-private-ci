"""Constant killed-diffusion identification, with explicit observation semantics."""

from dataclasses import dataclass
import math

import numpy as np
from scipy.special import log_ndtr


@dataclass(frozen=True)
class Law:
    mu: float
    sigma: float

    def __post_init__(self):
        if not (math.isfinite(self.mu) and math.isfinite(self.sigma) and self.sigma > 0):
            raise ValueError("finite drift and positive finite diffusion required")


def positive(**values):
    if any(not math.isfinite(v) or v <= 0 for v in values.values()):
        raise ValueError("positive finite " + ",".join(values) + " required")


def log_resolvent(law, x, rate):
    positive(x=x, rate=rate)
    root = math.hypot(law.mu, math.sqrt(2 * rate) * law.sigma)
    # Rationalization prevents cancellation for negative drift.
    kappa = ((law.mu + root) / law.sigma**2 if law.mu >= 0
             else 2 * rate / (root - law.mu))
    return -x * kappa


def _check_observation(logq, observation_horizon):
    if observation_horizon is not None:
        raise ValueError("finite-horizon or censored observations require a different inverse")
    if not math.isfinite(logq) or logq >= 0:
        raise ValueError("infinite-horizon log transform must be finite and strictly negative")


def edit_drift(logq, x, rate, sigma, *, observation_horizon=None):
    _check_observation(logq, observation_horizon)
    positive(x=x, rate=rate, sigma=sigma)
    kappa = -logq / x
    return Law(0.5 * sigma**2 * kappa - rate / kappa, sigma)


def identify_pair(logq1, logq2, x, r1, r2, *, observation_horizon=None,
                  max_condition=1e10):
    _check_observation(logq1, observation_horizon)
    _check_observation(logq2, observation_horizon)
    positive(x=x, r1=r1, r2=r2, max_condition=max_condition)
    if r2 <= r1 or logq2 >= logq1:
        raise ValueError("ordered distinct rates and decreasing transforms required")
    # Dimensionless exponents identify mu/x and sigma^2/x^2, in the same time units.
    a1, a2 = -logq1, -logq2
    matrix = np.array([[-a1, a1*a1/2], [-a2, a2*a2/2]])
    condition = float(np.linalg.cond(matrix))
    if not math.isfinite(condition) or condition > max_condition:
        raise ValueError("two-resolvent system is ill-conditioned")
    variance_scaled = 2 * (r2/a2 - r1/a1) / (a2-a1)
    if not math.isfinite(variance_scaled) or variance_scaled <= 0:
        raise ValueError("observations imply nonpositive diffusion variance")
    drift_scaled = variance_scaled*a1/2 - r1/a1
    return Law(x*drift_scaled, x*math.sqrt(variance_scaled)), condition


def log_finite_hit(law, x, horizon, rate=0.0):
    positive(x=x, horizon=horizon)
    if not math.isfinite(rate) or rate < 0:
        raise ValueError("finite nonnegative discount required")
    root = math.hypot(law.mu, math.sqrt(2*rate)*law.sigma)
    scale = law.sigma*math.sqrt(horizon)
    first = -(law.mu+root)*x/law.sigma**2 + log_ndtr((root*horizon-x)/scale)
    second = -(law.mu-root)*x/law.sigma**2 + log_ndtr((-root*horizon-x)/scale)
    return min(0.0, float(np.logaddexp(first, second)))


def log_hit_density(law, x, t):
    if t <= 0:
        return -math.inf
    return (math.log(x/law.sigma) - .5*math.log(2*math.pi) - 1.5*math.log(t)
            - (x+law.mu*t)**2/(2*law.sigma**2*t))


def discounted_event_count(law, x, reset_distance, refractory, rate):
    positive(reset_distance=reset_distance)
    if not math.isfinite(refractory) or refractory < 0:
        raise ValueError("finite nonnegative refractory duration required")
    log_cycle = -rate*refractory + log_resolvent(law, reset_distance, rate)
    return math.exp(log_resolvent(law, x, rate)) / -math.expm1(log_cycle)
