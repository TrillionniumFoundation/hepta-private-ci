"""Single-interval Gaussian-margin first passage and independent time-density check."""

import itertools
import json
import math

from scipy.integrate import quad
from scipy.special import ndtr


def normal_density(z):
    return math.exp(-z * z / 2) / math.sqrt(2 * math.pi)


def bivariate_normal(a, b, correlation):
    # Integrate the standard bivariate normal density over correlation (Plackett identity).
    # Comparison is confined to the regular domain enumerated in run().
    def integrand(theta):
        rho = math.sin(theta)
        quadratic = ((a - b) ** 2 / (1 - rho) + (a + b) ** 2 / (1 + rho)) / 4
        return math.exp(-quadratic) / (2 * math.pi)

    correction = quad(integrand, 0, math.asin(correlation), epsabs=2e-14, epsrel=2e-14)[0]
    return ndtr(a) * ndtr(b) + correction


def tilted_halfspace(mean, noise, scale, tilt, intercept):
    width = math.hypot(noise, scale)
    rho = -noise / width
    shifted = mean + tilt * noise**2
    a, b = shifted / noise, (intercept - shifted) / width
    cdf = bivariate_normal(a, b, rho)
    partial_a = normal_density(a) * ndtr((b - rho * a) / math.sqrt(1 - rho * rho))
    partial_b = normal_density(b) * ndtr((a - rho * b) / math.sqrt(1 - rho * rho))
    factor = math.exp(tilt * mean + tilt * tilt * noise**2 / 2)
    value = factor * cdf
    derivative = factor * (tilt * cdf + partial_a / noise - partial_b / width)
    return value, derivative


def analytic(mean, noise, mu, sigma, duration, discount):
    """Expected exp(-q*tau) on hits by T and derivative in initial mean log-margin."""
    v = math.sqrt(mu**2 + 2 * discount * sigma**2)
    scale = sigma * math.sqrt(duration)
    value = ndtr(-mean / noise)
    derivative = -normal_density(mean / noise) / noise
    for signed_v in (v, -v):
        tilt = (-mu + signed_v) / sigma**2
        mass, slope = tilted_halfspace(mean, noise, scale, tilt, -signed_v * duration)
        value += mass
        derivative += slope
    return value, derivative


def hit_density(t, mean, noise, mu, sigma):
    """Marginal absorbing flux, derived independently by Gaussian density multiplication."""
    variance = noise**2 + sigma**2 * t
    posterior_mean = t * (sigma**2 * mean - mu * noise**2) / variance
    posterior_scale = noise * sigma * math.sqrt(t / variance)
    z = posterior_mean / posterior_scale
    positive_moment = posterior_scale * normal_density(z) + posterior_mean * ndtr(z)
    return normal_density((mean + mu * t) / math.sqrt(variance)) * positive_moment / (t * math.sqrt(variance))


def density_integral(mean, noise, mu, sigma, duration, discount):
    def integrand(u):
        t = u * u
        return 2 * u * math.exp(-discount * t) * hit_density(t, mean, noise, mu, sigma)

    mass = quad(integrand, 0, math.sqrt(duration), epsabs=1e-12, epsrel=1e-12)[0]
    return ndtr(-mean / noise) + mass


def run():
    errors = {"probability_or_discount": 0.0, "mean_gradient": 0.0, "time_gradient": 0.0}
    monotonicity_violations = 0
    maximum_bound_ratio = 0.0
    count = 0
    for values in itertools.product((-0.3, 0.0, 0.4, 0.9), (0.12, 0.25), (-0.25, 0, 0.18),
                                    (0.35, 0.6), (0.25, 1.3), (0.0, 0.09, 0.5)):
        mean, noise, mu, sigma, duration, discount = values
        prob, slope = analytic(*values)
        reference = density_integral(*values)
        eps = 1e-5
        right = density_integral(mean + eps, noise, mu, sigma, duration, discount)
        left = density_integral(mean - eps, noise, mu, sigma, duration, discount)
        empirical_slope = (right - left) / (2 * eps)
        right_t = analytic(mean, noise, mu, sigma, duration + eps, discount)[0]
        left_t = analytic(mean, noise, mu, sigma, duration - eps, discount)[0]
        empirical_time = (right_t - left_t) / (2 * eps)
        time_slope = math.exp(-discount * duration) * hit_density(duration, mean, noise, mu, sigma)
        errors["probability_or_discount"] = max(errors["probability_or_discount"], abs(prob - reference))
        errors["mean_gradient"] = max(errors["mean_gradient"], abs(slope - empirical_slope))
        errors["time_gradient"] = max(errors["time_gradient"], abs(time_slope - empirical_time))
        monotonicity_violations += not (0 <= prob <= 1 and slope < 0 and time_slope > 0)
        maximum_bound_ratio = max(maximum_bound_ratio, abs(slope) * noise * math.sqrt(2 * math.pi))
        count += 1
    assert errors["probability_or_discount"] < 1e-12
    assert errors["mean_gradient"] < 1e-8
    assert errors["time_gradient"] < 1e-8
    assert monotonicity_violations == 0 and maximum_bound_ratio <= 1
    means = [-0.02, 0.0, 0.02]
    return {"contracts": count, "maximum_absolute_errors": errors,
            "monotonicity_violations": monotonicity_violations,
            "maximum_fraction_of_gradient_upper_bound": maximum_bound_ratio,
            "example_drift_0_sigma_0p35_uncertainty_0p12_time_1p3":
                [{"mean_log_margin": mean, "event_probability": analytic(mean, .12, 0, .35, 1.3, 0)[0],
                  "mean_gradient": analytic(mean, .12, 0, .35, 1.3, 0)[1]}
                 for mean in means]}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
