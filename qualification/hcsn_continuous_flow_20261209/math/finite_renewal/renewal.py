"""Exact time-domain repeated first-passage flow for a fixed Brownian half-line."""
from dataclasses import dataclass

import numpy as np
from scipy.special import log_ndtr, ndtr


@dataclass(frozen=True)
class Model:
    mu: float
    sigma: float
    initial: float
    reset: float
    delay: float

    def validate(self):
        values = np.array([self.mu, self.sigma, self.initial, self.reset, self.delay])
        if not np.all(np.isfinite(values)):
            raise ValueError("Finite model parameters required")
        if min(self.sigma, self.initial, self.reset, self.delay) <= 0:
            raise ValueError("sigma, initial gap, reset gap and delay must be positive")


PARAMETERS = ("mu", "sigma", "initial", "reset", "delay")


def first_passage(gap, elapsed, mu, sigma):
    """CDF, density and analytic derivatives; zero extension at elapsed <= 0."""
    elapsed = np.asarray(elapsed, dtype=float)
    shape = elapsed.shape
    result = {name: np.zeros(shape) for name in (
        "density", "cdf", "density_gap", "density_mu", "density_sigma",
        "density_time", "cdf_gap", "cdf_mu", "cdf_sigma")}
    valid = elapsed > 0
    if not np.any(valid):
        return result
    u = elapsed[valid]
    root = np.sqrt(u)
    displacement = gap + mu * u
    q = -displacement / (sigma * root)
    v = (mu * u - gap) / (sigma * root)
    phi = np.exp(-0.5 * q**2) / np.sqrt(2.0 * np.pi)
    reflected = np.exp(log_ndtr(v) - 2.0 * mu * gap / sigma**2)
    density = gap * phi / (sigma * u * root)
    result["density"][valid] = density
    result["cdf"][valid] = ndtr(q) + reflected
    result["density_gap"][valid] = density * (1.0 / gap - displacement / (sigma**2 * u))
    result["density_mu"][valid] = -density * displacement / sigma**2
    result["density_sigma"][valid] = density * (-1.0 / sigma + displacement**2 / (sigma**3 * u))
    result["density_time"][valid] = density * (-1.5 / u + gap**2 / (2.0 * sigma**2 * u**2)
                                              - mu**2 / (2.0 * sigma**2))
    result["cdf_gap"][valid] = -2.0 * phi / (sigma * root) - 2.0 * mu * reflected / sigma**2
    result["cdf_mu"][valid] = -2.0 * gap * reflected / sigma**2
    result["cdf_sigma"][valid] = (2.0 * gap * phi / (sigma**2 * root)
                                  + 4.0 * mu * gap * reflected / sigma**3)
    return result


def evaluate(model, times):
    """Accumulate all feasible generations and all five physical derivatives."""
    model.validate()
    times = np.asarray(times, dtype=float)
    if not np.all(np.isfinite(times)) or np.any(times < 0):
        raise ValueError("Finite nonnegative observation times required")
    output = {"density": np.zeros_like(times), "count": np.zeros_like(times),
              "density_gradient": np.zeros(times.shape + (5,)),
              "count_gradient": np.zeros(times.shape + (5,))}
    terms = int(np.floor(np.max(times, initial=0.0) / model.delay)) + 1
    for generation in range(terms):
        local = first_passage(model.initial + generation * model.reset,
                              times - generation * model.delay, model.mu, model.sigma)
        output["density"] += local["density"]
        output["count"] += local["cdf"]
        output["density_gradient"] += np.stack((
            local["density_mu"], local["density_sigma"], local["density_gap"],
            generation * local["density_gap"], -generation * local["density_time"]), axis=-1)
        output["count_gradient"] += np.stack((
            local["cdf_mu"], local["cdf_sigma"], local["cdf_gap"],
            generation * local["cdf_gap"], -generation * local["density"]), axis=-1)
    output["generations_evaluated"] = terms
    return output


def causal_reference(model, horizon, step):
    """Full causal birth-history recursion, including the complete delay tangent.

    This discretizes the integral equation rather than the generation formula.
    Zero endpoint kernels make the trapezoidal self/initial contributions zero.
    """
    model.validate()
    count = int(round(horizon / step))
    if abs(count * step - horizon) > 1e-12:
        raise ValueError("Horizon must be a multiple of step")
    times = np.arange(count + 1, dtype=float) * step
    initial = first_passage(model.initial, times, model.mu, model.sigma)
    reset = first_passage(model.reset, times - model.delay, model.mu, model.sigma)
    flow = initial["density"].copy()
    tangent = np.zeros_like(times)
    omitted = np.zeros_like(times)
    kernel, derivative = reset["density"], -reset["density_time"]
    for index in range(1, count + 1):
        weights = kernel[1:index + 1][::-1]
        partial = derivative[1:index + 1][::-1]
        flow[index] += step * np.dot(weights, flow[:index])
        forcing = step * np.dot(partial, flow[:index])
        tangent[index] = forcing + step * np.dot(weights, tangent[:index])
        omitted[index] = forcing
    return {"time": times, "density": flow, "delay_tangent": tangent,
            "omitted_birth_tangent": omitted}
