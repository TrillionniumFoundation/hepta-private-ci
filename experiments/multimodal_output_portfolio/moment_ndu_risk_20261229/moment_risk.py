"""Intrinsic finite-event NDU risk for a complete innovation basis.

This module evaluates a specified recursive utility, not an arbitrary NDU
or an incomplete-Z driver. Admission factors are explicit mathematical
conditions; evaluating a value alone does not admit a policy solver.
"""
from dataclasses import dataclass
import math

import numpy as np


@dataclass(frozen=True)
class Driver:
    dt: float = 0.5
    rho: float = 0.4
    curvature: float = 0.15
    beta: float = 0.3

    def __post_init__(self):
        vals = (self.dt, self.rho, self.curvature, self.beta)
        if any(isinstance(x, bool) or not math.isfinite(x) for x in vals):
            raise ValueError("finite numeric coefficients required")
        if not (self.dt > 0 and self.rho >= self.curvature >= 0 and self.beta >= 0):
            raise ValueError("dt>0, rho>=curvature>=0, beta>=0 required")

    @property
    def inverse_lipschitz(self):
        return 1.0 / (1.0 + self.dt * (self.rho - self.curvature))

    def h(self, u):
        return ((1.0 + self.dt * self.rho) * u
                + self.dt * self.curvature * (np.logaddexp(u, -u) - math.log(2)))

    def h_prime(self, u):
        return 1.0 + self.dt * self.rho + self.dt * self.curvature * np.tanh(u)


def probabilities(p):
    p = np.asarray(p, dtype=np.float64)
    if p.ndim != 1 or not 2 <= p.size <= 128 or not np.isfinite(p).all():
        raise ValueError("two to 128 finite event probabilities required")
    if np.any(p <= 0) or abs(float(p.sum()) - 1.0) > 1e-12:
        raise ValueError("strictly positive normalized event probabilities required")
    return p


def inverse_h(value, driver):
    if not math.isfinite(value):
        raise ValueError("finite implicit right hand side required")
    a = 1.0 + driver.dt * driver.rho
    b = driver.dt * driver.curvature
    if value >= 0:
        lo, hi = value / (a + b), value / a
    else:
        lo, hi = value / (a - b), value / a
    for _ in range(64):
        mid = (lo + hi) / 2.0
        if driver.h(mid) < value:
            lo = mid
        else:
            hi = mid
    u = (lo + hi) / 2.0
    return float(u), abs(float(driver.h(u)) - value)


def from_moments(mean, variance, driver, reward=0.0):
    if any(not math.isfinite(v) for v in (mean, variance, reward)) or variance < 0:
        raise ValueError("finite mean/reward and nonnegative finite variance required")
    scaled_variance = variance / driver.dt
    if not math.isfinite(scaled_variance):
        raise ValueError("variance/dt outside finite numerical domain")
    scale = math.sqrt(1.0 + scaled_variance)
    penalty = driver.beta * driver.dt * scaled_variance / (scale + 1.0)
    u, residual = inverse_h(mean + driver.dt * reward - penalty, driver)
    return {"value": u, "implicit_residual": residual, "risk_scale": scale,
            "mean": mean, "variance": variance, "penalty": penalty}


def evaluate(y, p, driver, reward=0.0):
    p = probabilities(p)
    y = np.asarray(y, dtype=np.float64)
    if y.shape != p.shape or not np.isfinite(y).all():
        raise ValueError("one finite successor utility per event required")
    mean = float(p @ y)
    centered = y - mean
    variance = float(p @ np.square(centered))
    out = from_moments(mean, variance, driver, reward)
    out["gradient"] = (p * (1.0 - driver.beta * centered / out["risk_scale"])
                       / driver.h_prime(out["value"]))
    return out


def global_monotonicity_factor(p, driver):
    p = probabilities(p)
    return driver.beta * math.sqrt(driver.dt * float(np.max((1.0 - p) / p)))


def oscillation_monotonicity_factor(p, driver, oscillation_bound):
    p = probabilities(p)
    if not math.isfinite(oscillation_bound) or oscillation_bound < 0:
        raise ValueError("finite nonnegative oscillation bound required")
    d = oscillation_bound
    return float(driver.beta * np.max((1.0 - p) * d
                 / np.sqrt(1.0 + p * (1.0 - p) * d * d / driver.dt)))


def estimated_moments(mean_hat, second_hat, absolute_bound):
    if not math.isfinite(absolute_bound) or absolute_bound <= 0:
        raise ValueError("positive finite absolute utility bound required")
    if not math.isfinite(mean_hat) or not math.isfinite(second_hat):
        raise ValueError("finite estimates required")
    mean_hat = min(absolute_bound, max(-absolute_bound, mean_hat))
    second_hat = min(absolute_bound ** 2, max(0.0, second_hat))
    return mean_hat, max(0.0, second_hat - mean_hat * mean_hat)


def moment_error_bound(driver, absolute_bound, mean_error, second_error,
                       reward_error=0.0, implicit_residual=0.0):
    vals = (absolute_bound, mean_error, second_error, reward_error, implicit_residual)
    if any(not math.isfinite(x) or x < 0 for x in vals):
        raise ValueError("finite nonnegative bounds required")
    return driver.inverse_lipschitz * (
        (1.0 + driver.beta * absolute_bound) * mean_error
        + 0.5 * driver.beta * second_error + driver.dt * reward_error
        + implicit_residual)


def hoeffding_bounds(absolute_bound, samples, failure_probability, contexts=1):
    if (not math.isfinite(absolute_bound) or absolute_bound <= 0
            or isinstance(samples, bool) or not isinstance(samples, int) or samples < 1
            or isinstance(contexts, bool) or not isinstance(contexts, int) or contexts < 1
            or not 0 < failure_probability < 1):
        raise ValueError("positive bound, positive sample/context counts, alpha in (0,1)")
    log = math.log(4.0 * contexts / failure_probability)
    return {"mean_error": absolute_bound * math.sqrt(2.0 * log / samples),
            "second_error": absolute_bound ** 2 * math.sqrt(log / (2.0 * samples)),
            "assumptions": "Independent bounded draws within each of finitely many fixed contexts; no claim for adaptively fitted critics or unobserved continuous contexts."}
