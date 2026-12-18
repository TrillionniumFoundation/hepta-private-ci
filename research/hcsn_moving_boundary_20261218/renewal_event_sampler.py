"""Independent event sampler for piecewise-affine boundaries with reset.

Hits use an inverse-Gaussian / Levy draw on each affine segment. Conditional
surviving endpoints use exact rejection sampling of the killed Gaussian law.
There is no Brownian time discretization or missed-between-knot crossing.
The stated exactness is distributional; finite-precision RNG remains numerical.
"""

import math

import numpy as np


def simulate_renewal(
    times,
    boundary,
    initial_margin,
    reset_margin,
    drift,
    sigma,
    refractory,
    *,
    paths,
    seed,
):
    """Sample counts, retaining every path, for a deterministic forecast."""
    times, boundary = np.asarray(times, float), np.asarray(boundary, float)
    if (
        times.ndim != 1
        or boundary.shape != times.shape
        or len(times) < 2
        or times[0] != 0
        or not np.isfinite(times).all()
        or not np.isfinite(boundary).all()
        or np.any(np.diff(times) <= 0)
    ):
        raise ValueError("matching finite increasing time / boundary vectors required")
    if (
        not np.isfinite([initial_margin, reset_margin, drift, sigma, refractory]).all()
        or min(initial_margin, reset_margin, sigma, refractory) <= 0
        or not isinstance(paths, int)
        or paths < 1
    ):
        raise ValueError(
            "finite parameters, positive margins / diffusion / delay / path count required"
        )
    rng = np.random.default_rng(seed)
    horizon = float(times[-1])
    with np.errstate(over="ignore", divide="ignore", invalid="ignore"):
        try:
            variance = sigma**2
        except OverflowError as error:
            raise ArithmeticError("diffusion variance overflow") from error
        rates = drift - np.diff(boundary) / np.diff(times)
        event_ratio = horizon / refractory
    if (
        not np.isfinite(variance)
        or variance <= 0
        or not np.isfinite(rates).all()
        or not np.isfinite(event_ratio)
        or event_ratio > 1_000_000
    ):
        raise ArithmeticError(
            "derived variance/rates/event bound outside sampler arithmetic profile"
        )
    clock = np.zeros(paths)
    margin = np.full(paths, initial_margin, dtype=float)
    counts = np.zeros(paths, dtype=np.int64)
    event_bound = 1 + math.floor(horizon / refractory)
    proposals, rejection_rounds, passes = 0, 0, 0
    while np.any(clock < horizon):
        passes += 1
        if passes > len(times) + event_bound + 1:
            raise ArithmeticError("calendar sampler exceeded its event/knot pass bound")
        active = np.flatnonzero(clock < horizon)
        interval = np.searchsorted(times, clock[active], side="right") - 1
        duration = times[interval + 1] - clock[active]
        x, rate = margin[active], rates[interval]
        # Stable inverse-Gaussian mixture, continuous at zero drift. Writing
        # its small root this way avoids cancellation when x/|rate| is huge.
        absolute_rate = np.abs(rate)
        c = variance * rng.normal(size=len(active)) ** 2 / (2 * x)
        denominator = absolute_rate + c + np.sqrt(c) * np.sqrt(2 * absolute_rate + c)
        if not np.isfinite(c).all() or not np.isfinite(denominator).all():
            raise ArithmeticError(
                "inverse-Gaussian mixture outside finite arithmetic profile"
            )
        with np.errstate(divide="ignore", invalid="ignore"):
            first_hit = x / denominator
            probability_small = denominator / (denominator + absolute_rate)
        probability_small = np.where(denominator == 0, 1.0, probability_small)
        large = rng.random(len(active)) > probability_small
        with np.errstate(over="ignore", divide="ignore"):
            first_hit[large] = x[large] * denominator[large] / absolute_rate[large] ** 2
        positive = rate > 0
        if np.any(positive):
            escapes = rng.random(int(positive.sum())) >= np.exp(
                -2 * rate[positive] * x[positive] / variance
            )
            first_hit[np.flatnonzero(positive)[escapes]] = np.inf
        if np.isnan(first_hit).any() or np.any(first_hit < 0):
            raise ArithmeticError(
                "invalid first-hit draw; positive infinity is allowed for escape"
            )
        hits = first_hit <= duration
        hit_indices = active[hits]
        counts[hit_indices] += 1
        clock[hit_indices] += first_hit[hits] + refractory
        margin[hit_indices] = reset_margin
        survivors = active[~hits]
        old_x, old_rate, old_duration = x[~hits], rate[~hits], duration[~hits]
        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            endpoint_mean = old_x + old_rate * old_duration
            endpoint_scale = sigma * np.sqrt(old_duration)
            endpoint_variance = variance * old_duration
        if (
            not np.isfinite(endpoint_mean).all()
            or not np.isfinite(endpoint_scale).all()
            or not np.isfinite(endpoint_variance).all()
            or np.any(endpoint_scale <= 0)
            or np.any(endpoint_variance <= 0)
        ):
            raise ArithmeticError(
                "conditional Gaussian endpoint outside finite arithmetic profile"
            )
        pending = np.arange(len(survivors))
        rounds = 0
        while len(pending):
            rounds += 1
            if rounds > 10000:
                raise ArithmeticError(
                    "conditional-survival rejection budget exhausted; no paths dropped"
                )
            y = rng.normal(
                old_x[pending] + old_rate[pending] * old_duration[pending],
                sigma * np.sqrt(old_duration[pending]),
            )
            probability = np.zeros(len(pending))
            if not np.isfinite(y).all():
                raise ArithmeticError("nonfinite conditional endpoint proposal")
            eligible = y > 0
            probability[eligible] = -np.expm1(
                -2
                * old_x[pending[eligible]]
                * y[eligible]
                / (variance * old_duration[pending[eligible]])
            )
            if not np.isfinite(probability).all():
                raise ArithmeticError("nonfinite Brownian-bridge survival probability")
            accepted = rng.random(len(pending)) < probability
            margin[survivors[pending[accepted]]] = y[accepted]
            proposals += len(pending)
            pending = pending[~accepted]
        rejection_rounds = max(rejection_rounds, rounds)
        clock[survivors] = times[interval[~hits] + 1]
    if np.any(counts > event_bound):
        raise ArithmeticError("positive refractory count bound violated")
    return {
        "paths": paths,
        "seed": seed,
        "mean_count": float(counts.mean()),
        "second_moment": float(np.mean(counts**2)),
        "sample_variance": float(np.var(counts, ddof=1)) if paths > 1 else None,
        "count_histogram": np.bincount(counts, minlength=event_bound + 1).tolist(),
        "pathwise_event_bound": event_bound,
        "calendar_passes": passes,
        "endpoint_rejection_proposals": proposals,
        "maximum_endpoint_rejection_rounds": rejection_rounds,
        "no_paths_discarded": True,
    }
