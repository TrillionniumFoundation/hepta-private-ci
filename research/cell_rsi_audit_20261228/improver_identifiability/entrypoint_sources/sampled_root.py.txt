"""Bounded, fresh on-policy root-risk gradient reference primitives.

Real-arithmetic theorems require valid differentiation under expectation.
Input checks verify samples, not global bounds, smoothness, or stationarity.
No finite precision or large-model convergence guarantee is made.
"""
from dataclasses import dataclass
from fractions import Fraction
import math
import numpy as np


def _positive(value, name):
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError(name + " must be finite and positive")
    return value


def weight_bound(eta, lower, upper):
    eta = _positive(eta, "eta")
    if eta < 1e-6:
        raise ValueError("reference F64 profile requires eta>=1e-6")
    if not math.isfinite(lower) or not math.isfinite(upper) or lower > upper:
        raise ValueError("fixed finite ordered cost bounds required")
    span = eta * (upper - lower)
    if not math.isfinite(span) or span > 30:
        raise ValueError("reference F64 profile requires eta*(upper-lower)<=30")
    return math.exp(span)


def observations(costs, pathwise, scores, eta, lower, upper, bd, bs):
    """Return W, h=D+S/eta; derivatives have shape [samples, coordinates]."""
    radius = weight_bound(eta, lower, upper)
    costs = np.asarray(costs, dtype=float)
    pathwise = np.asarray(pathwise, dtype=float)
    scores = np.asarray(scores, dtype=float)
    if (costs.ndim != 1 or len(costs) == 0 or pathwise.ndim != 2
            or scores.shape != pathwise.shape or pathwise.shape[0] != len(costs)
            or pathwise.shape[1] == 0):
        raise ValueError("expect nonempty [n], [n,d], [n,d]")
    if (not all(np.isfinite(a).all() for a in (costs, pathwise, scores))
            or not math.isfinite(bd) or not math.isfinite(bs) or min(bd, bs) < 0):
        raise ValueError("finite observations and nonnegative derivative bounds required")
    if ((costs < lower).any() or (costs > upper).any()
            or (np.abs(pathwise) > bd).any() or (np.abs(scores) > bs).any()):
        raise ValueError("observed violation of the declared bounded profile")
    weights = np.exp(eta * (costs - lower))
    h = pathwise + scores / eta
    if not np.isfinite(h).all():
        raise ValueError("unrepresentable risk-scaled score")
    return weights, h, radius


def ratio_error_bound(n, dimension, delta, radius, h_bound, z_hat):
    """Conditional fixed-n simultaneous coordinate bound; no anytime claim."""
    if (not isinstance(n, int) or n < 1 or not isinstance(dimension, int)
            or dimension < 1 or not 0 < delta < 1
            or not 1 <= z_hat <= radius or not math.isfinite(radius)
            or not math.isfinite(h_bound) or h_bound < 0):
        raise ValueError("invalid bounded-ratio parameters")
    eps_n = radius * h_bound * math.sqrt(2 * math.log(4 * dimension / delta) / n)
    eps_z = (radius - 1) * math.sqrt(math.log(4 / delta) / (2 * n))
    return min(2 * h_bound, (eps_n + h_bound * eps_z) / z_hat)


def estimate_root(costs, pathwise, scores, eta, lower, upper, bd, bs, delta=.05):
    weights, h, radius = observations(costs, pathwise, scores, eta, lower, upper, bd, bs)
    z_hat = float(weights.mean())
    numerator = np.mean(weights[:, None] * h, axis=0)
    gradient = numerator / z_hat
    values = np.concatenate(([z_hat], numerator, gradient))
    if not np.isfinite(values).all():
        raise ValueError("unrepresentable moment calculation")
    scaled = eta * (np.asarray(costs) - lower)
    increment = float(np.mean(np.expm1(scaled)))
    if np.any(scaled > 0) and increment < np.finfo(float).tiny:
        raise ValueError("unrepresentable positive mean exponential increment")
    with np.errstate(over='ignore', invalid='ignore'):
        result = {
            "shifted_partition": z_hat,
            "shifted_partition_gradient": eta * numerator,
            "root_gradient": gradient,
            "sample_root_loss": lower + math.log1p(increment) / eta,
            "error_bound": ratio_error_bound(len(weights), h.shape[1], delta, radius,
                                             bd + bs / eta, z_hat),
            "weight_ess_diagnostic": float(weights.sum() ** 2 / np.dot(weights, weights)),
        }
    if not all(np.isfinite(value).all() for value in result.values()):
        raise ValueError("unrepresentable returned gradient, loss, bound, or diagnostic")
    return result


def default_survival(c):
    """A conservative rho>b choice from W>=1, c>=sup W."""
    c = _positive(c, "c")
    if c < 1:
        raise ValueError("c must be at least one")
    r = 1 - 1 / c
    rho = (1 + r * r) / 2
    if not r * r < rho < 1:
        raise ValueError("survival probability is not representable")
    return rho


def reciprocal_moments(a, b, c, rho, cap=None):
    """Exact real formulas given a=E[1-W/c], b=E[(1-W/c)^2]."""
    if (not all(math.isfinite(x) for x in (a, b, c, rho))
            or c < 1 or not 0 <= a < 1 or not 0 <= b < rho < 1):
        raise ValueError("require c>=1, 0<=a<1 and 0<=b<rho<1")
    r = 1 - 1 / c
    if not 0 <= r < 1 or not math.isfinite(c * c):
        raise ValueError("unrepresentable reciprocal scaling domain")
    # Check feasibility for the exact rationals represented by these inputs.
    # Near-boundary rounded moments may be refused; no tolerance manufactures
    # an admissible distribution and no directed-rounding output is claimed.
    fa, fb, fc = (Fraction(float(x)) for x in (a, b, c))
    fr = 1 - 1 / fc
    if fa > fr or fa * fa > fb or fb > fr * fa:
        raise ValueError("infeasible moments: require a<=r and a^2<=b<=r*a")
    if cap is None:
        result = {
            "mean": 1 / (c * (1 - a)),
            "second_moment": (1 + a) / (c * c * (1 - a) * (1 - b / rho)),
            "expected_series_draws": rho / (1 - rho),
        }
    else:
        if not isinstance(cap, int) or cap < 0:
            raise ValueError("cap must be a nonnegative integer or None")
        second = sum((b / rho) ** k *
                     (1 + 2 * sum(a ** j for j in range(1, cap - k + 1)))
                     for k in range(cap + 1)) / (c * c)
        result = {
            "mean": (1 - a ** (cap + 1)) / (c * (1 - a)),
            "second_moment": second,
            "expected_series_draws": sum(rho ** k for k in range(1, cap + 1)),
        }
    if (not all(math.isfinite(x) for x in result.values()) or result['mean'] <= 0
            or result['second_moment'] <= 0 or result['expected_series_draws'] < 0):
        raise ValueError("unrepresentable reciprocal moments")
    return result


def rr_root_gradient(draw, rng, eta, lower, upper, bd, bs, *, c=None,
                     rho=None, cap=None, numerator_samples=1):
    """Independent numerator times randomized reciprocal.

    draw(rng,n) must return n fresh iid current-theta trajectories as C,D,S.
    cap=None permits unbounded random work, almost surely finite. A hard cap
    is explicitly biased. Independence and global bounds remain obligations.
    """
    radius = weight_bound(eta, lower, upper)
    c = radius if c is None else float(c)
    if not math.isfinite(c) or c < radius:
        raise ValueError("c must dominate the declared weight upper bound")
    rho = default_survival(c) if rho is None else float(rho)
    if not (1 - 1 / c) ** 2 < rho < 1:
        raise ValueError("require conservative finite-second-moment survival")
    if (not isinstance(numerator_samples, int) or numerator_samples < 1
            or (cap is not None and (not isinstance(cap, int) or cap < 0))):
        raise ValueError("invalid sample count or hard cap")
    w0, h0, _ = observations(*draw(rng, numerator_samples), eta, lower, upper, bd, bs)
    numerator = np.mean(w0[:, None] * h0, axis=0)
    raw_depth = int(rng.geometric(1 - rho)) - 1
    depth = raw_depth if cap is None else min(raw_depth, cap)
    total, term = 1.0, 1.0
    remaining = depth
    while remaining:
        count = min(remaining, 128)
        weights, _, _ = observations(*draw(rng, count), eta, lower, upper, bd, bs)
        for weight in weights:
            factor = 1 - float(weight) / c
            previous = term
            term *= factor / rho
            total += term
            if (factor < 0 or not math.isfinite(total) or not math.isfinite(term)
                    or (previous > 0 and factor > 0 and term == 0)):
                raise ValueError("unrepresentable reciprocal series")
        remaining -= count
    reciprocal = total / c
    gradient = numerator * reciprocal
    if not np.isfinite(gradient).all():
        raise ValueError("unrepresentable randomized gradient")
    return {"root_gradient": gradient, "reciprocal": reciprocal,
            "series_depth": depth, "raw_depth": raw_depth,
            "trajectory_draws": numerator_samples + depth,
            "hard_cap": cap, "real_arithmetic_unbiased_profile": cap is None}


def sigmoid(x):
    x = np.asarray(x)
    return 1 / (1 + np.exp(-x))


@dataclass(frozen=True)
class BernoulliSequence:
    """Analytic H-step, two-context qualification, not an HCSN media model.

    Counts are sufficient statistics of H iid actions conditional on context.
    This implementation does not claim to perform H decoder calls.
    """
    theta: float = .4
    horizon: int = 64
    eta: float = 1.5

    def __post_init__(self):
        if (not math.isfinite(self.theta) or abs(self.theta) > 10
                or not isinstance(self.horizon, int) or not 1 <= self.horizon <= 4096):
            raise ValueError("toy requires finite |theta|<=10 and 1<=H<=4096")
        weight_bound(self.eta, 0., 1.)

    def components(self):
        context = np.array([-.8, .6])
        mu = np.array([.3, .7])
        p = sigmoid(self.theta + context)
        s0 = sigmoid(self.theta + .3 + .2 * context)
        s1 = sigmoid(-self.theta - .7 + .1 * context)
        c0, c1 = .4 * s0, .5 + .5 * s1
        d0, d1 = .4 * s0 * (1 - s0), -.5 * s1 * (1 - s1)
        return mu, p, c0, c1, d0, d1

    def fields(self, contexts, counts):
        _, p, c0, c1, d0, d1 = self.components()
        contexts = np.asarray(contexts, dtype=int)
        counts = np.asarray(counts)
        fraction = counts / self.horizon
        costs = c0[contexts] + (c1[contexts] - c0[contexts]) * fraction
        pathwise = d0[contexts] + (d1[contexts] - d0[contexts]) * fraction
        scores = counts - self.horizon * p[contexts]
        return costs, pathwise[..., None], scores[..., None]

    def draw(self, rng, n):
        mu, p, *_ = self.components()
        contexts = rng.choice(2, size=n, p=mu)
        counts = rng.binomial(self.horizon, p[contexts])
        return self.fields(contexts, counts)

    def count_law(self):
        """O(H) oracle aggregation; never enumerates 2^H action sequences."""
        mu, p, *_ = self.components()
        indices, counts, probabilities = [], [], []
        h = self.horizon
        for index in range(2):
            for k in range(h + 1):
                log_prob = (math.lgamma(h + 1) - math.lgamma(k + 1)
                            - math.lgamma(h - k + 1) + k * math.log(p[index])
                            + (h - k) * math.log1p(-p[index]))
                indices.append(index)
                counts.append(k)
                probabilities.append(mu[index] * math.exp(log_prob))
        return np.asarray(probabilities), self.fields(indices, counts)

    def exact(self):
        mu, p, c0, c1, d0, d1 = self.components()
        logit = np.log(p) - np.log1p(-p)
        tilted = sigmoid(logit + self.eta * (c1 - c0) / self.horizon)
        log_single = self.eta * c0 / self.horizon + np.log1p(
            p * np.expm1(self.eta * (c1 - c0) / self.horizon))
        log_z = self.horizon * log_single
        z_each = np.exp(log_z)
        g_each = ((1 - tilted) * d0 + tilted * d1
                  + self.horizon * (tilted - p) / self.eta)
        z = float(mu @ z_each)
        gradient = float((mu * z_each) @ g_each / z)
        return {"partition": z, "root_loss": math.log(z) / self.eta,
                "root_gradient": gradient, "partition_gradient": self.eta * z * gradient,
                "mean_conditional_root_loss": float(mu @ log_z / self.eta),
                "mean_conditional_gradient": float(mu @ g_each)}
