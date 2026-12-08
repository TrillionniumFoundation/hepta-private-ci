"""Scalar interval-end reset reference, not a change to the trained Hepta core.

Algebraic laws are exact for frozen scalar Brownian coefficients. This stdlib
implementation uses ordinary float64 CDF arithmetic and a bracketed numerical
inverse; it is not a production-tail implementation or a roundoff certificate.
Only strict interior x < b, sigma > 0, dt > 0 derivatives are implemented.
"""

from dataclasses import dataclass
import math


PARAMETERS = ("x", "b", "mu", "sigma", "dt", "reset")


@dataclass(frozen=True)
class Kernel:
    x: float = .2
    b: float = 1.1
    mu: float = .35
    sigma: float = .7
    dt: float = .8
    reset: float = 0.

    def __post_init__(self):
        values = [getattr(self, name) for name in PARAMETERS]
        if (any(isinstance(v, bool) or not isinstance(v, (int, float))
                or not math.isfinite(v) for v in values)
                or self.x >= self.b or self.sigma <= 0 or self.dt <= 0):
            raise ValueError("Strict finite interior x < b, sigma > 0, dt > 0 required")
        if not math.isfinite(self.sigma * math.sqrt(self.dt)):
            raise ValueError("Scalar reference scale exceeds float64 domain")

    @property
    def d(self):
        return self.b - self.x

    @property
    def s(self):
        return self.sigma * math.sqrt(self.dt)

    @property
    def m(self):
        return self.x + self.mu * self.dt


def phi(z):
    return math.exp(-.5 * z * z) / math.sqrt(2 * math.pi)


def Phi(z):
    return .5 * math.erfc(-z / math.sqrt(2))


def endpoint_density(spec, y):
    return phi((y - spec.m) / spec.s) / spec.s


def tangents(spec):
    """Partial derivatives of (m, d, s, b, log image multiplier, reset)."""
    ss = spec.sigma ** 2
    return {"x": (1., -1., 0., 0., -2 * spec.mu / ss, 0.),
            "b": (0., 1., 0., 1., 2 * spec.mu / ss, 0.),
            "mu": (spec.dt, 0., 0., 0., 2 * spec.d / ss, 0.),
            "sigma": (0., 0., math.sqrt(spec.dt), 0., -4 * spec.mu * spec.d / spec.sigma ** 3, 0.),
            "dt": (spec.mu, 0., spec.s / (2 * spec.dt), 0., 0., 0.),
            "reset": (0., 0., 0., 0., 0., 1.)}


def terms(spec):
    """Hit probability, killed moments and analytic first derivatives."""
    d, s, m = spec.d, spec.s, spec.m
    z, w = (spec.mu * spec.dt - d) / s, (-spec.mu * spec.dt - d) / s
    multiplier = math.exp(2 * spec.mu * d / spec.sigma ** 2)
    image = multiplier * Phi(w)
    hit, survival = Phi(z) + image, Phi(-z) - image
    if not (0 < hit < 1 and 0 < survival < 1 and math.isfinite(multiplier)):
        raise ArithmeticError("CDF saturated/cancelled: use a stable production-tail implementation")
    density, ss = phi(z), spec.sigma ** 2
    fd = -2 * density / s + 2 * spec.mu * image / ss
    id_ = -density / s + 2 * spec.mu * image / ss
    fgrad = {"x": -fd, "b": fd, "mu": 2 * d * image / ss,
             "sigma": 2 * d * density / (s * spec.sigma) - 4 * spec.mu * d * image / spec.sigma ** 3,
             "dt": d * density / (s * spec.dt), "reset": 0.}
    igrad = {"x": -id_, "b": id_, "mu": 2 * d * image / ss - spec.dt * density / s,
             "sigma": -4 * spec.mu * d * image / spec.sigma ** 3 - w * density / spec.sigma,
             "dt": (d - spec.mu * spec.dt) * density / (2 * s * spec.dt), "reset": 0.}
    mean = m * survival - 2 * d * image + spec.reset * hit
    second = ((m * m + s * s) * survival - 4 * d * (m + d) * image
              + 2 * d * s * density + spec.reset ** 2 * hit)
    mean_gradient = {}
    for name, (dm, dd, _, _, _, dr) in tangents(spec).items():
        mean_gradient[name] = (dm * survival + (spec.reset - m) * fgrad[name]
                               - 2 * dd * image - 2 * d * igrad[name] + dr * hit)
    return {"hit": hit, "survival": survival, "image_mass": image,
            "image_multiplier": multiplier, "mean": mean, "second_moment": second,
            "variance": second - mean ** 2, "event_variance": hit * survival,
            "event_voltage_covariance": hit * (spec.reset - mean),
            "hit_gradient": fgrad, "image_gradient": igrad, "mean_gradient": mean_gradient}


def bridge_probability(spec, y):
    if not math.isfinite(y):
        raise ValueError("Finite endpoint required")
    return 1. if y >= spec.b else math.exp(-2 * spec.d * (spec.b - y) / spec.s ** 2)


def bridge_sample(spec, z, uniform):
    """Law-correct transform for independent ideal Z~Normal and U~Uniform[0,1)."""
    if not math.isfinite(z) or not 0 <= uniform < 1:
        raise ValueError("Finite Gaussian innovation and a uniform in [0,1) required")
    endpoint = spec.m + spec.s * z
    probability = bridge_probability(spec, endpoint)
    hit = uniform < probability
    return {"hit": hit, "voltage": spec.reset if hit else endpoint,
            "unreset_endpoint": endpoint, "conditional_hit_probability": probability}


def killed_density(spec, y):
    if y >= spec.b:
        return 0.
    exponent = 2 * spec.d * (spec.b - y) / spec.s ** 2
    return endpoint_density(spec, y) * (-math.expm1(-exponent))


def killed_cdf_gradient(spec, y):
    """K(y)=P(H=0,Y<=y) and fixed-y parameter derivatives."""
    known = terms(spec)
    if y >= spec.b:
        return known["survival"], {name: -g for name, g in known["hit_gradient"].items()}
    u, v = (y - spec.m) / spec.s, (y - spec.m - 2 * spec.d) / spec.s
    multiplier = known["image_multiplier"]
    value = Phi(u) - multiplier * Phi(v)
    gradient = {}
    for name, (dm, dd, ds, _, dell, _) in tangents(spec).items():
        du = -dm / spec.s - u * ds / spec.s
        dv = -(dm + 2 * dd) / spec.s - v * ds / spec.s
        gradient[name] = phi(u) * du - multiplier * (Phi(v) * dell + phi(v) * dv)
    return value, gradient


def joint_log_density(spec, y, hit):
    """Density of the auxiliary joint (Y,H), not a Lebesgue density of reset V'."""
    z = (y - spec.m) / spec.s
    log_normal = -.5 * z * z - math.log(spec.s) - .5 * math.log(2 * math.pi)
    if y >= spec.b:
        if not hit:
            raise ValueError("A survivor cannot have endpoint at/above the barrier")
        return log_normal
    exponent = 2 * spec.d * (spec.b - y) / spec.s ** 2
    return log_normal - exponent if hit else log_normal + math.log(-math.expm1(-exponent))


def joint_score(spec, y, hit):
    """Full auxiliary joint LR at FIXED endpoint; barrier score has infinite L2."""
    if y >= spec.b and not hit:
        raise ValueError("Impossible survivor")
    z = (y - spec.m) / spec.s
    gradient = {name: z * dm / spec.s + (z * z - 1) * ds / spec.s
                for name, (dm, _, ds, _, _, _) in tangents(spec).items()}
    if y < spec.b:
        eta = spec.b - y
        exponent = 2 * spec.d * eta / spec.s ** 2
        ratio = 0. if exponent > 700 else 1 / math.expm1(exponent)
        factor = -1. if hit else ratio
        for name, (_, dd, ds, db, _, _) in tangents(spec).items():
            de = 2 * (dd * eta + spec.d * db) / spec.s ** 2 - 2 * exponent * ds / spec.s
            gradient[name] += factor * de
    return gradient


def reparameterized_hit_score(spec, z, hit):
    """Only Bernoulli score, after pathwise Y; x/mu/sigma can now be singular."""
    y = spec.m + spec.s * z
    if y >= spec.b:
        if not hit:
            raise ValueError("Impossible survivor")
        return dict.fromkeys(PARAMETERS, 0.)
    eta = spec.b - y
    exponent = 2 * spec.d * eta / spec.s ** 2
    ratio = 0. if exponent > 700 else 1 / math.expm1(exponent)
    factor = -1. if hit else ratio
    return {name: factor * (2 * (dd * eta + spec.d * (db - dm - ds * z)) / spec.s ** 2
                           - 2 * exponent * ds / spec.s)
            for name, (dm, dd, ds, db, _, _) in tangents(spec).items()}


def conditional_bridge_gradient(spec, z, reward, reward_derivative):
    """Exactly marginalize H for a known C1 reward f(H,V), pathwise through Y.

    reward has no other direct parameter dependence. A full future measured
    cost is not automatically such a differentiable, available two-branch f.
    """
    y = spec.m + spec.s * z
    hit_value, hit_derivative = reward(True, spec.reset), reward_derivative(True, spec.reset)
    if y >= spec.b:
        return hit_value, {name: dr * hit_derivative for name, (*_, dr) in tangents(spec).items()}
    eta = spec.b - y
    exponent = 2 * spec.d * eta / spec.s ** 2
    p, survival = math.exp(-exponent), -math.expm1(-exponent)
    value, derivative = reward(False, y), reward_derivative(False, y)
    gradient = {}
    for name, (dm, dd, ds, db, _, dr) in tangents(spec).items():
        dy = dm + ds * z
        de = 2 * (dd * eta + spec.d * (db - dy)) / spec.s ** 2 - 2 * exponent * ds / spec.s
        gradient[name] = -p * de * (hit_value - value) + survival * derivative * dy + p * hit_derivative * dr
    return p * hit_value + survival * value, gradient


def survival_quantile(spec, uniform, tolerance=1e-13):
    """Numerical conditional inverse CDF; returns bracket/residual, not a certificate."""
    if not 0 < uniform < 1 or not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("Interior uniform and positive numerical tolerance required")
    known = terms(spec); target = uniform * known["survival"]
    upper, span = spec.b, max(spec.s, spec.d)
    lower = min(spec.m - spec.s, spec.b - span)
    for _ in range(100):
        if killed_cdf_gradient(spec, lower)[0] <= target:
            break
        span *= 2; lower -= span
    else:
        raise ArithmeticError("Cannot bracket the killed-endpoint quantile")
    for iterations in range(1, 161):
        middle = (lower + upper) / 2
        if middle in (lower, upper):
            break
        value = killed_cdf_gradient(spec, middle)[0]
        if value < target:
            lower = middle
        else:
            upper = middle
        if upper - lower <= tolerance * max(1., abs(middle)):
            break
    y = (lower + upper) / 2
    value, kgrad = killed_cdf_gradient(spec, y)
    density = killed_density(spec, y)
    if density <= 0:
        raise ArithmeticError("Numerically saturated inverse-CDF derivative")
    gradient = {name: (-uniform * known["hit_gradient"][name] - kgrad[name]) / density
                for name in PARAMETERS}
    return {"endpoint": y, "gradient": gradient, "bracket": [lower, upper],
            "conditional_cdf_residual": value / known["survival"] - uniform,
            "iterations": iterations, "roundoff_certified": False}


def survival_transport_gradient(spec, y):
    """Implicit backward at ANY correctly sampled survivor; no forward inverse.

    The original Gaussian/bridge sampling graph must be stopped here: combine
    this transport with global hit score, not with another endpoint/hit score.
    """
    if not math.isfinite(y) or y >= spec.b:
        raise ValueError("A finite strict survivor endpoint is required")
    known = terms(spec); value, gradient = killed_cdf_gradient(spec, y)
    uniform = value / known["survival"]
    density = killed_density(spec, y)
    if density <= 0 or not 0 < uniform < 1:
        raise ArithmeticError("Transport CDF saturated: stable-tail implementation required")
    return {"conditional_uniform": uniform,
            "gradient": {name: (-uniform * known["hit_gradient"][name] - gradient[name]) / density
                         for name in PARAMETERS}, "roundoff_certified": False}


def split_hit_sample(spec, hit_uniform, survivor_uniform):
    """Global hit score + conditional inverse-CDF path, preserving (H,V') law."""
    if not 0 <= hit_uniform < 1:
        raise ValueError("Hit uniform in [0,1) required")
    known = terms(spec); hit = hit_uniform < known["hit"]
    factor = 1 / known["hit"] if hit else -1 / known["survival"]
    score = {name: factor * g for name, g in known["hit_gradient"].items()}
    quantile = None if hit else survival_quantile(spec, survivor_uniform)
    return {"hit": hit, "voltage": spec.reset if hit else quantile["endpoint"],
            "hit_score": score, "voltage_pathwise_gradient":
            {name: float(name == "reset") for name in PARAMETERS} if hit else quantile["gradient"],
            "quantile_diagnostics": quantile}


def barrier_second_moment_lower_bound(spec, eta_min, eta_max, residual_lower=1.):
    """Analytic lower bound if |survivor reward residual| >= residual_lower.

    This grows without bound as eta_min -> 0. It is an algebraic proof aid,
    evaluated in ordinary floating point, not a finite-MC variance estimate.
    """
    if not 0 < eta_min < eta_max or not math.isfinite(residual_lower) or residual_lower < 0:
        raise ValueError("Positive finite gap interval and nonnegative residual bound required")
    a = 2 * spec.d / spec.s ** 2
    gmin = min(endpoint_density(spec, spec.b - eta_max), endpoint_density(spec, spec.b))
    coefficient = residual_lower ** 2 * gmin * a * math.exp(-2 * a * eta_max)
    return {"coefficient": coefficient, "lower_bound": coefficient * math.log(eta_max / eta_min),
            "unit_residual_asymptotic_coefficient": endpoint_density(spec, spec.b) * a}
