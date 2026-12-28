"""Positive calendar-time renewal quadrature for a deterministic boundary.

At each event the active process stops, waits a fixed refractory time, then
restarts at a positive margin above the boundary at release. The time grid is
uniform and the refractory time is an integer number of grid intervals.
This NumPy prototype has no trainable reset or recurrent-network VJP.
"""

import math

import numpy as np
from scipy.special import ndtr

from moving_boundary import (
    _diffusion_scale,
    hit_and_survival,
    killed_kernel,
    quadrature_grid,
)


def affine_hit_density(distance, drift, sigma, duration):
    """Continuous-time first-hit density, evaluated from its logarithm."""
    distance, drift, sigma, duration = np.broadcast_arrays(
        np.asarray(distance, float),
        np.asarray(drift, float),
        np.asarray(sigma, float),
        np.asarray(duration, float),
    )
    if (
        not all(np.isfinite(item).all() for item in (distance, drift, sigma, duration))
        or np.any(distance <= 0)
        or np.any(sigma <= 0)
        or np.any(duration <= 0)
    ):
        raise ValueError(
            "finite parameters and positive distance, sigma and duration are required"
        )
    scale = _diffusion_scale(distance, drift, sigma, duration)
    log_value = (
        np.log(distance)
        - np.log(scale)
        - np.log(duration)
        - 0.5 * math.log(2 * math.pi)
        - 0.5 * ((distance + drift * duration) / scale) ** 2
    )
    return np.exp(log_value)


def renewal_transport(
    times,
    boundary,
    initial_margin,
    reset_margin,
    drift,
    sigma,
    refractory,
    *,
    nodes=256,
    cutoff=4.0,
    mass_tolerance=1e-8,
):
    """Return cohort laws, event intensity and finite-horizon mass diagnostics.

    The spatial solver uses exact segment kernels and analytic local hit,
    survival and flux. The Volterra time integral uses composite trapezoids.
    Report time/space refinement and mass residuals; no rigorous quadrature
    error enclosure is asserted. Inputs describe a deterministic forecast.
    """
    times, boundary = np.asarray(times, dtype=float), np.asarray(boundary, dtype=float)
    if (
        times.ndim != 1
        or boundary.shape != times.shape
        or not 2 <= len(times) <= 1025
        or times[0] != 0
        or not np.isfinite(times).all()
        or not np.isfinite(boundary).all()
        or not np.all(np.diff(times) > 0)
    ):
        raise ValueError(
            "finite matching paths with 1..1024 positive intervals are required"
        )
    if (
        not np.isfinite(
            [
                initial_margin,
                reset_margin,
                drift,
                sigma,
                refractory,
                cutoff,
                mass_tolerance,
            ]
        ).all()
        or min(initial_margin, reset_margin, sigma, refractory, cutoff, mass_tolerance)
        <= 0
    ):
        raise ValueError(
            "finite parameters and positive margins, diffusion, delay and budgets required"
        )
    steps, horizon = len(times) - 1, float(times[-1])
    dt = horizon / steps
    canonical_times = np.arange(steps + 1) * dt
    if np.max(np.abs(times - canonical_times)) > 64 * np.finfo(float).eps * max(
        1, horizon
    ):
        raise ValueError("this renewal profile requires a uniform time grid")
    delay_steps = int(round(refractory / dt))  # noqa: RUF046 -- Normalize scalar inputs to a Python index.
    if delay_steps < 1 or abs(refractory / dt - delay_steps) > 1e-10:
        raise ValueError(
            "refractory duration must be a positive integer number of intervals"
        )
    times = canonical_times
    grid, weights = quadrature_grid(nodes, cutoff)
    density = np.zeros((steps + 1, nodes))
    hits, tail = np.zeros(steps + 1), np.zeros(steps + 1)
    starts = np.array([0] + list(range(steps)))
    distances = np.array([initial_margin] + [reset_margin] * steps)
    initial_flux = np.zeros(steps + 1)
    initial_hit, initial_survival = np.zeros(steps + 1), np.ones(steps + 1)
    reset_flux = np.zeros((steps + 1, steps + 1))
    reset_hit = np.zeros_like(reset_flux)
    reset_survival = np.eye(steps + 1)
    maximum_unallocated, maximum_tail = 0.0, 0.0
    for index in range(steps):
        rate = drift - (boundary[index + 1] - boundary[index]) / dt
        count = index + 2
        if index == 0:
            x = distances[:2]
            h, survival = hit_and_survival(x, rate, sigma, dt)
            hits[:2] = h
            flux = affine_hit_density(x, rate, sigma, dt)
        else:
            old_count = index + 1
            mass = density[:old_count] * weights
            local_hit, local_survival = hit_and_survival(grid, rate, sigma, dt)
            local_flux = affine_hit_density(grid, rate, sigma, dt)
            hits[:old_count] += mass @ local_hit
            new_hit, new_survival = hit_and_survival(reset_margin, rate, sigma, dt)
            hits[old_count] = new_hit
            survival = np.r_[mass @ local_survival, new_survival]
            flux = np.r_[
                mass @ local_flux, affine_hit_density(reset_margin, rate, sigma, dt)
            ]
        missing = 1 - hits[:count] - survival
        if (
            not np.isfinite(survival).all()
            or not np.isfinite(flux).all()
            or not np.isfinite(hits[:count]).all()
            or np.any(survival < 0)
            or np.any(survival > 1 + mass_tolerance)
            or np.any(hits[:count] < 0)
            or np.any(hits[:count] > 1 + mass_tolerance)
            or np.any(flux < 0)
            or np.any(missing < -mass_tolerance)
            or np.any(missing > tail[:count] + mass_tolerance)
        ):
            raise ArithmeticError(
                "cohort probability mass is unresolved; refine space or cutoff"
            )
        maximum_unallocated = max(maximum_unallocated, float(np.max(missing)))
        maximum_tail = max(maximum_tail, float(np.max(tail[:count])))
        initial_flux[index + 1] = flux[0]
        initial_hit[index + 1], initial_survival[index + 1] = hits[0], survival[0]
        reset_flux[: index + 1, index + 1] = flux[1:]
        reset_hit[: index + 1, index + 1] = hits[1:count]
        reset_survival[: index + 1, index + 1] = survival[1:]
        if index < steps - 1:
            if index == 0:
                density[:2] = killed_kernel(x[:, None], grid, rate, sigma, dt)
            else:
                transition = killed_kernel(
                    grid[:, None], grid[None, :], rate, sigma, dt
                )
                density[:old_count] = mass @ transition
                density[old_count] = killed_kernel(reset_margin, grid, rate, sigma, dt)
            ages = times[index + 1] - times[starts[:count]]
            means = (
                distances[:count]
                + drift * ages
                - boundary[index + 1]
                + boundary[starts[:count]]
            )
            tail[:count] += ndtr((means - cutoff) / (sigma * np.sqrt(ages)))
    intensity = np.zeros(steps + 1)
    for index in range(1, steps + 1):
        upper = index - delay_steps
        # The omitted endpoints have zero flux: initial J(0)=0 and reset age=0.
        reinjection = (
            dt * (intensity[:upper] @ reset_flux[delay_steps:index, index])
            if upper > 0
            else 0.0
        )
        intensity[index] = initial_flux[index] + reinjection
    mean_count = float(np.trapezoid(intensity, times))
    last_release_event = steps - delay_steps
    if last_release_event >= 0:
        event_times = times[: last_release_event + 1]
        event_intensity = intensity[: last_release_event + 1]
        future_hits = reset_hit[delay_steps : steps + 1, -1]
        future_survival = reset_survival[delay_steps : steps + 1, -1]
        renewal_count = initial_hit[-1] + np.trapezoid(
            event_intensity * future_hits, event_times
        )
        active_mass = initial_survival[-1] + np.trapezoid(
            event_intensity * future_survival, event_times
        )
        refractory_mass = np.trapezoid(
            intensity[last_release_event:], times[last_release_event:]
        )
    else:
        renewal_count, active_mass, refractory_mass = (
            initial_hit[-1],
            initial_survival[-1],
            mean_count,
        )
    event_bound = 1 + math.floor(horizon / refractory)
    return {
        "times": times,
        "event_intensity": intensity,
        "initial_first_hit_density": initial_flux,
        "initial_first_hit_probability": initial_hit,
        "reset_first_hit_density": reset_flux,
        "reset_first_hit_probability": reset_hit,
        "mean_count": mean_count,
        "count_from_renewal_cdf": float(renewal_count),
        "active_mass": float(active_mass),
        "refractory_mass": float(refractory_mass),
        "mass_residual": float(active_mass + refractory_mass - 1),
        "count_identity_residual": float(mean_count - renewal_count),
        "cohort_max_unallocated_mass": maximum_unallocated,
        "cohort_max_endpoint_tail_bound": maximum_tail,
        "pathwise_event_bound": event_bound,
        "delay_steps": delay_steps,
    }


def affine_count_moments(
    initial_margin, reset_margin, drift, sigma, horizon, refractory
):
    """Independent constant-drift renewal reference via Laplace multiplication."""
    if (
        not np.isfinite(
            [initial_margin, reset_margin, drift, sigma, horizon, refractory]
        ).all()
        or min(initial_margin, reset_margin, sigma, horizon, refractory) <= 0
    ):
        raise ValueError(
            "finite parameters and positive margins / diffusion / horizon / delay required"
        )
    mean, second = 0.0, 0.0
    for event in range(1, 2 + math.floor(horizon / refractory)):
        duration = horizon - (event - 1) * refractory
        if duration <= 0:
            break
        distance = initial_margin + (event - 1) * reset_margin
        probability = float(hit_and_survival(distance, drift, sigma, duration)[0])
        mean += probability
        second += (2 * event - 1) * probability
    return {"mean_count": mean, "second_moment": second, "variance": second - mean**2}
