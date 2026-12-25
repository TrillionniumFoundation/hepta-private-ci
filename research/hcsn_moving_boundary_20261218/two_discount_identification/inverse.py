"""Perpetual identification from two discounts, with a declared numerical domain.

Known x>0 and 0<q1<q2, with 0<G2<G1<1 and 1<B/A<q2/q1,
where A=-log(G1), B=-log(G2). Outputs have final axis (drift, sigma).
The drift can have either sign or be zero. Inputs are never clipped.
"""

import math
from dataclasses import dataclass

import numpy as np

RESOLUTION_GUARD = 64 * np.finfo(np.float64).eps


@dataclass(frozen=True)
class _Inputs:
    first: np.ndarray
    second: np.ndarray
    distance: np.ndarray
    discount1: np.ndarray
    discount2: np.ndarray
    first_log: np.ndarray
    second_log: np.ndarray
    log_gap: np.ndarray
    variance_shape: np.ndarray
    drift_shape: np.ndarray


def _prepare(first, second, distance, discount1, discount2):
    first, second, distance, q1, q2 = np.broadcast_arrays(
        *[
            np.asarray(value, dtype=np.float64)
            for value in (first, second, distance, discount1, discount2)
        ]
    )
    if not all(np.isfinite(v).all() for v in (first, second, distance, q1, q2)):
        raise ValueError("all observations and known parameters must be finite")
    if np.any(distance <= 0) or np.any(q1 <= 0) or np.any(q2 <= q1):
        raise ValueError("known distance > 0 and 0 < discount1 < discount2 required")
    if np.any(second <= 0) or np.any(second >= first) or np.any(first >= 1):
        raise ValueError("perpetual observations require 0 < G2 < G1 < 1")
    with np.errstate(under="ignore"):
        discount_ratio = q1 / q2
    relative_discount_gap = (q2 - q1) / q2
    if np.any(discount_ratio == 0) or np.any(relative_discount_gap <= RESOLUTION_GUARD):
        raise ArithmeticError("discount ratio or separation is unresolved in binary64")
    first_log, second_log = -np.log(first), -np.log(second)
    close = first <= 2 * second
    probability_ratio_delta = np.divide(
        first - second, second, out=np.zeros_like(first), where=close
    )
    gap = np.where(close, np.log1p(probability_ratio_delta), second_log - first_log)
    ratio_increment = gap / first_log
    if np.any(ratio_increment <= RESOLUTION_GUARD):
        raise ArithmeticError("two log probabilities are unresolved in binary64")
    weighted_increment = discount_ratio * ratio_increment
    variance_shape = relative_discount_gap - weighted_increment
    if np.any(variance_shape <= 0):
        raise ValueError("positive diffusion requires 1 < log(G2)/log(G1) < q2/q1")
    if np.any(
        variance_shape
        <= RESOLUTION_GUARD * (relative_discount_gap + weighted_increment)
    ):
        raise ArithmeticError("positive diffusion boundary is numerically unresolved")
    drift_shape = np.fromiter(
        (
            math.fsum((float(d), -2 * float(w), -float(w) * float(t)))
            for d, w, t in zip(
                relative_discount_gap.flat,
                weighted_increment.flat,
                ratio_increment.flat,
            )
        ),
        dtype=np.float64,
        count=relative_discount_gap.size,
    ).reshape(relative_discount_gap.shape)
    return _Inputs(
        first,
        second,
        distance,
        q1,
        q2,
        first_log,
        second_log,
        gap,
        variance_shape,
        drift_shape,
    )


def _parameters(data):
    denominator_log = (
        np.log(data.first_log) + np.log(data.second_log) + np.log(data.log_gap)
    )
    base = np.log(data.discount2) + np.log(data.distance) - denominator_log
    log_sigma = (
        np.log(2.0)
        + base
        + np.log(data.distance)
        + np.log(data.first_log)
        + np.log(data.variance_shape)
    ) / 2
    with np.errstate(divide="ignore", over="ignore", under="ignore"):
        log_absolute_drift = (
            base + 2 * np.log(data.first_log) + np.log(np.abs(data.drift_shape))
        )
        drift = np.sign(data.drift_shape) * np.exp(log_absolute_drift)
        sigma = np.exp(log_sigma)
    if (
        not np.isfinite(drift).all()
        or not np.isfinite(sigma).all()
        or np.any(sigma <= 0)
        or np.any((data.drift_shape != 0) & (drift == 0))
    ):
        raise ArithmeticError("inverse parameters are not representable in binary64")
    return np.stack((drift, sigma), axis=-1)


def inverse_parameters(first, second, *, distance, discount1, discount2):
    """Return signed drift and positive sigma, broadcasting all five inputs.

    Zero drift is allowed. The 64-epsilon separation/boundary guards define a
    numerical subdomain of the exact feasible set; ambiguous inputs are rejected.
    """
    return _parameters(_prepare(first, second, distance, discount1, discount2))


def _jacobian(data, *, probability_coordinates):
    sigma = _parameters(data)[..., 1]
    log_x, log_sigma = np.log(data.distance), np.log(sigma)
    log_a, log_b, log_gap = (
        np.log(value) for value in (data.first_log, data.second_log, data.log_gap)
    )
    # d_i = s*w_i-a = s*w_i/2 + q_i/w_i is a positive sum.
    log_d1 = np.logaddexp(
        -np.log(2.0) + 2 * log_sigma + log_a - log_x,
        np.log(data.discount1) + log_x - log_a,
    )
    log_d2 = np.logaddexp(
        -np.log(2.0) + 2 * log_sigma + log_b - log_x,
        np.log(data.discount2) + log_x - log_b,
    )
    drift_row = np.stack(
        (log_d1 + log_b - log_a - log_gap, log_d2 + log_a - log_b - log_gap),
        axis=-1,
    )
    sigma_row = np.stack(
        (
            log_d1 + log_x - log_sigma - log_a - log_gap,
            log_d2 + log_x - log_sigma - log_b - log_gap,
        ),
        axis=-1,
    )
    log_magnitude = np.stack((drift_row, sigma_row), axis=-2)
    if probability_coordinates:
        log_magnitude -= np.log(np.stack((data.first, data.second), axis=-1))[
            ..., None, :
        ]
    with np.errstate(over="ignore", under="ignore"):
        magnitude = np.exp(log_magnitude)
    if not np.isfinite(magnitude).all() or np.any(magnitude == 0):
        raise ArithmeticError("requested inverse Jacobian is not representable")
    return magnitude * np.array([-1.0, 1.0])


def inverse_jacobian(first, second, *, distance, discount1, discount2):
    """Rows (drift,sigma), columns (G1,G2); never divides by drift."""
    return _jacobian(
        _prepare(first, second, distance, discount1, discount2),
        probability_coordinates=True,
    )


def log_probability_jacobian(first, second, *, distance, discount1, discount2):
    """Derivative of (drift,sigma) w.r.t. (log G1,log G2).

    Absolute row sums bound local absolute parameter changes for bounded
    relative probability perturbations. Drift sensitivity is not divided by a,
    so it remains meaningful at zero drift. These are local, not uniform bounds.
    """
    return _jacobian(
        _prepare(first, second, distance, discount1, discount2),
        probability_coordinates=False,
    )


def _log_rates(drift, sigma, discount):
    a, sigma, q = np.broadcast_arrays(
        *[np.asarray(value, dtype=np.float64) for value in (drift, sigma, discount)]
    )
    if (
        not all(np.isfinite(v).all() for v in (a, sigma, q))
        or np.any(sigma <= 0)
        or np.any(q <= 0)
    ):
        raise ValueError("finite drift and positive finite sigma,discount required")
    with np.errstate(divide="ignore"):
        log_abs_a = np.log(np.abs(a))
    log_sigma, log_q = np.log(sigma), np.log(q)
    log_root = 0.5 * np.logaddexp(2 * log_abs_a, np.log(2.0) + log_q + 2 * log_sigma)
    log_sum = np.logaddexp(log_abs_a, log_root)
    log_rate = np.where(
        a >= 0,
        log_sum - 2 * log_sigma,
        np.log(2.0) + log_q - log_sum,
    )
    return log_rate, log_root


def log_laplace_transform(*, distance, drift, sigma, discount):
    """Log perpetual first-hit transform, using the stable negative-drift root."""
    x = np.asarray(distance, dtype=np.float64)
    if not np.isfinite(x).all() or np.any(x <= 0):
        raise ValueError("distance must be finite and positive")
    log_rate, _ = _log_rates(drift, sigma, discount)
    with np.errstate(over="ignore", under="ignore"):
        exponent = np.exp(np.log(x) + log_rate)
    if not np.isfinite(exponent).all() or np.any(exponent == 0):
        raise ArithmeticError("log Laplace transform is not representable")
    return -exponent


def observation_moments(*, distance, drift, sigma, discount1, discount2):
    """Return (two means, 2x2 covariance) for a SINGLE shared first-hit time.

    Z_i=exp(-q_i*tau) on finite hits and zero otherwise. The covariance of N
    independent trajectories' sample mean is this matrix / N, not its diagonal.
    No censoring correction or independent-channel assumption is made.
    """
    q1, q2 = np.broadcast_arrays(
        np.asarray(discount1, dtype=np.float64),
        np.asarray(discount2, dtype=np.float64),
    )
    if (
        not np.isfinite(q1).all()
        or not np.isfinite(q2).all()
        or np.any(q1 <= 0)
        or np.any(q2 <= q1)
    ):
        raise ValueError("0 < discount1 < discount2 must be finite")
    options = {"distance": distance, "drift": drift, "sigma": sigma}
    log_means = np.stack(
        [log_laplace_transform(**options, discount=q) for q in (q1, q2)], axis=-1
    )
    with np.errstate(under="ignore"):
        means = np.exp(log_means)
    if np.any(means == 0) or np.any(means == 1):
        raise ArithmeticError("observation means have rounded to zero or one")
    states = [_log_rates(drift, sigma, q) for q in (q1, q2)]
    log_variance, log_x = 2 * np.log(sigma), np.log(distance)
    covariance = np.empty(log_means.shape[:-1] + (2, 2))
    for i, qi in enumerate((q1, q2)):
        for j in range(i, 2):
            qj = (q1, q2)[j]
            with np.errstate(over="ignore"):
                combined = qi + qj
            if not np.isfinite(combined).all():
                raise ArithmeticError(
                    "combined observation discount is not representable"
                )
            log_second = log_laplace_transform(**options, discount=combined)
            _, log_combined_root = _log_rates(drift, sigma, combined)
            log_ki, _ = states[i]
            log_kj, log_rj = states[j]
            # a+r_i+r_j+r_ij = s*kappa_i+r_j+r_ij is a positive sum.
            log_denominator = np.logaddexp(
                np.logaddexp(log_variance + log_ki, log_rj), log_combined_root
            )
            log_gap = (
                np.log(2.0) + log_variance + log_ki + log_kj - log_denominator + log_x
            )
            with np.errstate(over="ignore", under="ignore", invalid="ignore"):
                gap = np.exp(log_gap)
                value = np.exp(log_second) * -np.expm1(-gap)
            if (
                not np.isfinite(gap).all()
                or not np.isfinite(value).all()
                or np.any(value <= 0)
            ):
                raise ArithmeticError("positive observation covariance is unresolved")
            covariance[..., i, j] = value
            covariance[..., j, i] = value
    return means, covariance
