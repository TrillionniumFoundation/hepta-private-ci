"""Conditional binary first-hit observations generated independently by bridges.

Only covariates, hit counts and the known number of trials are learner inputs.
No sampled future paths, hidden states or ground-truth coefficients enter fit().
The basis is a specified forecasting model, not a general learned encoder.
"""

import numpy as np

from moving_boundary import first_passage


def path_design(covariates, times):
    """b(t)=theta0*z0*t + theta1*z1*sin(pi*t/T) + theta2*z0*z1*t*(T-t)."""
    z = np.asarray(covariates)
    t = np.asarray(times)
    sine = np.sin(np.pi * t / t[-1])
    sine[[0, -1]] = 0.0
    return np.stack(
        (
            z[:, 0, None] * t,
            z[:, 1, None] * sine,
            (z[:, 0] * z[:, 1])[:, None] * t * (t[-1] - t),
        ),
        axis=-1,
    )


def observe_counts(covariates, times, parameters, trials, cfg, rng):
    """Exact Bernoulli first-hit draws for an exogenous polygonal boundary.

    Each independent path's knot values plus one independent uniform variable
    sample its conditional continuous-monitoring hit event. No Euler crossing
    approximation is used, and no future knot is exposed to the fitted model.
    """
    boundary = path_design(covariates, times) @ parameters
    dt = np.diff(times)
    increments = rng.normal(size=(len(covariates), trials, len(dt)))
    increments *= cfg["sigma"] * np.sqrt(dt)
    absolute = (
        cfg["initial_distance"] + cfg["drift"] * times[1:] + increments.cumsum(axis=-1)
    )
    distance = absolute - boundary[:, None, 1:]
    distance = np.concatenate(
        (np.full((*distance.shape[:2], 1), cfg["initial_distance"]), distance), axis=-1
    )
    positive = np.maximum(distance, 0)
    survive_segments = -np.expm1(
        -2 * positive[..., :-1] * positive[..., 1:] / (cfg["sigma"] ** 2 * dt)
    )
    conditional_hit = 1 - survive_segments.prod(axis=-1)
    return (rng.random(conditional_hit.shape) < conditional_hit).sum(axis=-1)


def make_dataset(cfg, seed):
    streams = np.random.SeedSequence(seed).spawn(5)
    times = np.linspace(0, cfg["horizon"], cfg["time_segments"] + 1)
    truth = np.array(cfg["true_coefficients"])
    dataset = {"times": times}
    for index, name in enumerate(["train", "validation", "test"]):
        covariates = np.random.default_rng(streams[index]).uniform(
            -1, 1, size=(cfg[f"{name}_covariates"], 2)
        )
        dataset[name + "_covariates"] = covariates
        if name != "test":
            dataset[name + "_counts"] = observe_counts(
                covariates,
                times,
                truth,
                cfg[f"{name}_paths_per_covariate"],
                cfg,
                np.random.default_rng(streams[index + 3]),
            )
    test_paths = path_design(dataset["test_covariates"], times) @ truth
    # Separate higher-resolution scalar implementation, never an input to fit.
    dataset["test_true_risk"] = np.array(
        [
            first_passage(
                times,
                b,
                cfg["initial_distance"],
                cfg["drift"],
                cfg["sigma"],
                nodes=cfg["reference_spatial_nodes"],
                cutoff=cfg["cutoff"],
            ).hit_probability
            for b in test_paths
        ]
    )
    return dataset
