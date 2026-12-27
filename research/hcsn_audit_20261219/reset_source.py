"""Continuous Gaussian source reconstruction; no point injection or clipping.

The mathematical method integrates each piecewise-linear source cell exactly.
This reference realizes the cell integral by adaptive quadrature after the
substitution age=u*u, which removes the reset-point inverse-square-root factor.
Returned quadrature estimates are diagnostics, not rigorous error bounds.
This module is a reconstruction operator, not a feedback/first-passage solver.
"""

import math

import numpy as np
from scipy.integrate import quad, quad_vec


def _inputs(knots, rates, centers, sigma, drift):
    times, rates, centers = map(lambda x: np.asarray(x, dtype=float),
                               (knots, rates, centers))
    if (times.ndim != 1 or len(times) < 2 or times[0] != 0
            or rates.shape != times.shape or centers.shape != times.shape
            or not all(np.isfinite(x).all() for x in (times, rates, centers))
            or np.any(np.diff(times) <= 0)
            or not math.isfinite(sigma) or sigma <= 0
            or not math.isfinite(drift)):
        raise ValueError("finite increasing time knots from zero and positive diffusion required")
    return times, rates, centers


def source_density(positions, knots, rates, centers, sigma, drift=0.0,
                   epsabs=2e-12, epsrel=2e-12):
    """Integral J(s) q_sigma(L-s, y-c(s)-drift*(L-s)) ds on all R.

    rates and centers are linearly interpolated between the supplied knots.
    Rates may be signed; nonnegative nodal rates preserve a nonnegative source.
    Positive/negative absorption/reset sources must be combined by the caller.
    """
    times, rates, centers = _inputs(knots, rates, centers, sigma, drift)
    y = np.asarray(positions, dtype=float)
    if not np.isfinite(y).all():
        raise ValueError("finite positions required")
    total = np.zeros_like(y)
    errors = []
    horizon = times[-1]
    factor = 2 / (sigma * math.sqrt(2 * math.pi))
    for k, (left, right) in enumerate(zip(times[:-1], times[1:])):
        width = right - left
        rate_slope = (rates[k+1] - rates[k]) / width
        center_slope = (centers[k+1] - centers[k]) / width
        # Extrapolated to s=L, only to express this cell in the age coordinate.
        rate_end = rates[k] + rate_slope * (horizon-left)
        center_end = centers[k] + center_slope * (horizon-left)
        z = y - center_end
        q = center_slope - drift
        lo, hi = math.sqrt(max(0.0, horizon-right)), math.sqrt(horizon-left)

        def integrand(u):
            if u == 0:
                return factor * rate_end * (z == 0)
            return (factor * (rate_end-rate_slope*u*u)
                    * np.exp(-0.5 * ((z+q*u*u)/(sigma*u))**2))

        # Resolve small spatial offsets near the youngest source, even when
        # an ordinary adaptive rule would not sample their narrow age scale.
        points = np.unique(np.concatenate([np.ravel(abs(z)/sigma)*v
                                          for v in (0.1, 1.0, 10.0)]))
        points = points[(points > lo) & (points < hi)]
        value, error = quad_vec(integrand, lo, hi, points=points,
                                epsabs=epsabs/len(times), epsrel=epsrel,
                                norm="max", limit=2000)
        total += value
        errors.append(float(error))
    return total, {"quadrature_error_estimate_sum": float(sum(errors)),
                   "cells": len(times)-1}


def source_mass_right(boundary, knots, rates, centers, sigma, drift=0.0):
    """Mass of the same interpolated continuous source above a fixed boundary."""
    from scipy.special import ndtr
    times, rates, centers = _inputs(knots, rates, centers, sigma, drift)
    horizon = times[-1]
    value, error = 0.0, 0.0
    for k, (left, right) in enumerate(zip(times[:-1], times[1:])):
        width = right-left
        def integrand(s):
            w = (s-left)/width
            rate = (1-w)*rates[k]+w*rates[k+1]
            center = (1-w)*centers[k]+w*centers[k+1]
            age = horizon-s
            if age == 0:
                return rate * (1.0 if center > boundary else 0.5 if center == boundary else 0.0)
            return rate*ndtr((center+drift*age-boundary)/(sigma*math.sqrt(age)))
        part, estimate = quad(integrand, left, right, epsabs=2e-13, epsrel=2e-13, limit=200)
        value += part
        error += estimate
    return value, error


def weak_cosine(knots, rates, centers, sigma, drift, frequency,
                rate_direction=None, center_direction=None):
    """Bounded smooth observation and its exact interpolation-direction derivative."""
    times, rates, centers = _inputs(knots, rates, centers, sigma, drift)
    dj = np.zeros_like(rates) if rate_direction is None else np.asarray(rate_direction, dtype=float)
    dc = np.zeros_like(centers) if center_direction is None else np.asarray(center_direction, dtype=float)
    if (dj.shape != times.shape or dc.shape != times.shape
            or not np.isfinite(dj).all() or not np.isfinite(dc).all()):
        raise ValueError("finite directions with the same time knots required")
    horizon, result = times[-1], np.zeros(2)
    for k, (left, right) in enumerate(zip(times[:-1], times[1:])):
        def integrand(s):
            w = (s-left)/(right-left)
            rate, center = (1-w)*rates[k]+w*rates[k+1], (1-w)*centers[k]+w*centers[k+1]
            d_rate, d_center = (1-w)*dj[k]+w*dj[k+1], (1-w)*dc[k]+w*dc[k+1]
            age = horizon-s
            phase = frequency*(center+drift*age)
            scale = math.exp(-0.5*frequency**2*sigma**2*age)
            return scale*np.array([rate*math.cos(phase),
                d_rate*math.cos(phase)-rate*frequency*d_center*math.sin(phase)])
        value, _ = quad_vec(integrand, left, right, epsabs=2e-13, epsrel=2e-13)
        result += value
    return {"value": float(result[0]), "directional_derivative": float(result[1])}


def uniform_constants(horizon, sigma, center_speed, drift=0.0):
    """Explicit real-analysis bounds; overflow means this numerical bound is unusable."""
    if horizon <= 0 or sigma <= 0 or center_speed < 0:
        raise ValueError("positive horizon/diffusion and nonnegative speed required")
    c = 1/(sigma*math.sqrt(2*math.pi))
    m = center_speed+abs(drift)
    b0 = 2*c*math.sqrt(horizon)
    b1 = math.exp(m*m*horizon/(2*sigma*sigma))*c/(sigma*sigma)*(2*sigma*math.sqrt(math.pi)+2*m*math.sqrt(horizon))
    return {"density_rate_constant": b0, "density_center_constant": b1,
            "l1_rate_constant": horizon,
            "l1_center_constant": 2*math.sqrt(2*horizon/math.pi)/sigma}
