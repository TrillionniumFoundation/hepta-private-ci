"""Continuous-time observed-spike likelihood for a piecewise driven absorbing diffusion.

The exact reset is conditional on observing every event. Interior spatial integrals
use composite Gauss–Legendre quadrature. Times and locations use a single stated
unit system; drift is positive away from the wall.
"""
from dataclasses import dataclass
import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.special import log_ndtr, logsumexp

LOG2PI = np.log(2 * np.pi)


@dataclass(frozen=True)
class Drive:
    ends: tuple
    drift: tuple
    sigma: tuple
    wall_jumps: tuple = ()  # at the respective right endpoints, including the last
    common_atoms: tuple = ()  # union of possible atomic times for models compared

    def __post_init__(self):
        if not (len(self.ends) == len(self.drift) == len(self.sigma) > 0):
            raise ValueError("one end, drift and volatility per stimulus interval")
        if self.wall_jumps and len(self.wall_jumps) != len(self.ends):
            raise ValueError("supply one wall displacement per interval end")
        if any(not (0 < t <= self.ends[-1]) for t in self.common_atoms):
            raise ValueError("common atomic times must lie in the observation schedule")
        if not np.isfinite(self.wall_jumps).all() or not np.isfinite([self.ends, self.drift, self.sigma]).all():
            raise ValueError("drive must be finite")
        if min(np.diff((0., *self.ends))) <= 0 or min(self.sigma) <= 0:
            raise ValueError("interval lengths and diffusion scales must be positive")


def spatial_rule(upper, panels, order=8):
    if upper <= 0 or panels < 1 or order < 1:
        raise ValueError("positive upper bound, panel count and quadrature order required")
    unit, weights = leggauss(order)
    half = upper / (2 * panels)
    centers = half * (1 + 2 * np.arange(panels))
    return (centers[:, None] + half * unit).ravel(), np.tile(half * weights, panels)


def log_survival(y, dt, mu, sigma, lower=0.):
    """Log survival and its log-derivative with respect to the local drift."""
    scale = sigma * np.sqrt(dt)
    a = (y + mu * dt - lower) / scale
    first = log_ndtr(a)
    second = -2 * mu * y / sigma**2 + log_ndtr((-y + mu * dt - lower) / scale)
    with np.errstate(divide="ignore", invalid="ignore"):
        ls = first + np.log(-np.expm1(second - first))
    if not np.isfinite(ls).all():
        raise FloatingPointError("survival cancellation breaches available precision")
    slope = (2 * y / sigma**2) * np.exp(second - ls)
    if lower > 0:
        slope += (dt / scale) * np.exp(-.5 * (LOG2PI + a*a) - ls) * (-np.expm1(-2*y*lower/scale**2))
    return ls, slope


def log_first_density(y, dt, mu, sigma):
    return (np.log(y / sigma) - .5 * LOG2PI - 1.5 * np.log(dt)
            - .5 * (y + mu * dt)**2 / (sigma**2 * dt),
            -(y + mu * dt) / sigma**2)


def log_jump_mass(y, dt, mu, sigma, cutoff):
    # Subtract survivor probabilities in log space. For a tiny jump the
    # difference loses precision; integrating the positive kernel avoids it.
    l0, d0 = log_survival(y, dt, mu, sigma)
    l1, d1 = log_survival(y, dt, mu, sigma, cutoff)
    difference = -np.expm1(l1 - l0)
    stable = difference > 1e-5
    l = np.empty_like(y)
    d = np.empty_like(y)
    l[stable] = l0[stable] + np.log(difference[stable])
    d[stable] = d1[stable] + (d0[stable] - d1[stable]) / difference[stable]
    if not stable.all():
        # The integrand is positive. Use log-space integration for tiny tails.
        yy = y[~stable, None]
        nodes, weights = leggauss(48)
        zz = cutoff * (nodes[None, :] + 1)/2
        var = sigma**2 * dt
        delta = zz - yy - mu*dt
        logs = (-.5 * (LOG2PI + np.log(var) + delta**2/var)
                + np.log(-np.expm1(-2*yy*zz/var)) + np.log(cutoff*weights/2))
        total = logsumexp(logs, axis=1)
        l[~stable] = total
        d[~stable] = np.sum(np.exp(logs-total[:, None])*delta/ sigma**2, axis=1)
    return l, d


def gap(drive, start, end, distance, event, rule):
    """Log density at end or log mass surviving through end, and drift-vector score."""
    count = len(drive.ends)
    if not (0 <= start <= end <= drive.ends[-1] and np.isfinite(distance) and distance > 0):
        raise ValueError("invalid observation interval or starting distance")
    if start == end:
        return (-np.inf if event else 0.), np.zeros(count)
    query, weights = rule
    if np.any(query <= 0) or np.any(weights <= 0):
        raise ValueError("quadrature nodes and weights must be positive")
    x = np.array([distance])
    logs = np.zeros(1)
    # Tangent of each unnormalized quadrature mass, expressed as its log-derivative.
    score = np.zeros((1, count))
    i = np.searchsorted(drive.ends, start, side="right")
    t = start
    while t < end:
        until = min(end, drive.ends[i])
        dt = until - t
        mu, sigma = drive.drift[i], drive.sigma[i]
        jump = drive.wall_jumps[i] if drive.wall_jumps and until == drive.ends[i] else 0.
        if until == end:
            if event and jump > 0:
                emission, slope = log_jump_mass(x, dt, mu, sigma, jump)
            elif event and end in drive.common_atoms:
                return -np.inf, np.full(count, np.nan)
            elif event:
                emission, slope = log_first_density(x, dt, mu, sigma)
            else:
                emission, slope = log_survival(x, dt, mu, sigma, max(jump, 0.))
            total = logsumexp(logs + emission)
            posterior = np.exp(logs + emission - total)
            derivative = posterior @ score
            derivative[i] += posterior @ slope
            return float(total), derivative

        # Transition density on the positive half-line from x to a quadrature node.
        old_coordinate = query + max(0., jump)
        delta = old_coordinate[None, :] - x[:, None] - mu * dt
        variance = sigma**2 * dt
        bridge = -np.expm1(-2 * x[:, None] * old_coordinate[None, :] / variance)
        log_density = -.5 * (LOG2PI + np.log(variance) + delta**2 / variance) + np.log(bridge)
        paths = logs[:, None] + log_density
        marginal = logsumexp(paths, axis=0)
        posterior = np.exp(paths - marginal)
        next_score = posterior.T @ score
        next_score[:, i] += np.einsum("ij,ij->j", posterior, delta) / sigma**2
        logs = marginal + np.log(weights)
        score = next_score
        x = query + max(0., -jump)
        t = until
        i += 1
    raise AssertionError("observation termination unreachable")


def train_loglik(drive, events, end, initial, reset, refractory, rule):
    """Joint density with respect to ordered event times; final interval is censored."""
    if not (0 <= end <= drive.ends[-1] and np.isfinite([initial, reset, refractory]).all()
            and initial > 0 and reset > 0 and refractory >= 0):
        raise ValueError("invalid observation horizon, reset or refractory constraint")
    events = np.asarray(events, dtype=float)
    if events.ndim != 1 or not np.isfinite(events).all() or np.any(np.diff(events) <= 0):
        raise ValueError("observed events must be finite and strictly increasing")
    if np.any(events < 0) or np.any(events > end):
        raise ValueError("event outside observation window")
    release, distance = 0., initial
    parts = []
    grad = np.zeros(len(drive.ends))
    for t in events:
        if t <= release:
            return -np.inf, np.full_like(grad, np.nan), []
        value, score = gap(drive, release, t, distance, True, rule)
        parts.append(value)
        grad += score
        release, distance = t + refractory, reset
    tail, score = (gap(drive, release, end, distance, False, rule)
                   if release < end else (0., np.zeros_like(grad)))
    return sum(parts) + tail, grad + score, [*parts, tail]
