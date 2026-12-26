"""Causal finite-mixture observer, including conditional target memory.

Component 0 redraws nuisance at every step; components 1..J retain one
nuisance value for the episode. This is exact filtering for that finite model,
not a claim that the finite Gaussian model equals the data generator.
"""
from dataclasses import dataclass
import numpy as np
from scipy.special import logsumexp

from belief_kernel import Q, moment_step

NUISANCE_DIRECTION = np.array([1., 1., -1., -1.])  # declared generator prior


def fit_observer(observation_q24, training_label, grid_count=17):
    x, y = np.asarray(observation_q24) / Q, np.asarray(training_label)
    if x.shape != (1536, 4) or y.shape != (1536,) or not np.array_equal(np.bincount(y), [512] * 3):
        raise ValueError("same 1536 balanced T examples as the original affine fit")
    if not isinstance(grid_count, int) or not 1 <= grid_count <= 63:
        raise ValueError("finite nuisance grid size")
    means = np.array([x[y == label].mean(axis=0) for label in range(3)])
    residual = x - means[y]
    unit = NUISANCE_DIRECTION / 2.
    along = residual @ unit
    perpendicular = residual - along[:, None] * unit
    sensor_variance = np.mean(np.sum(perpendicular ** 2, axis=1)) / 3.
    nuisance_variance = (np.mean(along ** 2) - sensor_variance) / 4.
    if sensor_variance <= 0 or nuisance_variance <= 0:
        raise ArithmeticError("T covariance does not support the specified mixture model")
    extent = np.sqrt(3 * nuisance_variance)
    grid = extent * (2 * (np.arange(grid_count) + .5) / grid_count - 1)
    return {"means": means, "sensor_variance": float(sensor_variance),
            "nuisance_extent": float(extent), "nuisance_grid": grid,
            "nuisance_direction_prior": NUISANCE_DIRECTION.copy(),
            "temperature": 1., "event_prior": np.array([1 / 3] * 3)}


def log_emissions(observation_q24, model):
    x = np.asarray(observation_q24)
    if x.ndim != 2 or x.shape[1] != 4 or x.dtype.kind not in "iu":
        raise ValueError("only current legal int32 observations enter the observer")
    if np.any(x < -(1 << 31)) or np.any(x > (1 << 31) - 1):
        raise ValueError("observation storage range")
    centers = (np.asarray(model["means"])[None, :, :]
               + np.asarray(model["nuisance_grid"])[:, None, None]
               * np.asarray(model["nuisance_direction_prior"])[None, None, :])
    residual = x[:, None, None, :] / Q - centers[None, :, :, :]
    variance = model["sensor_variance"] * model["temperature"]
    if variance <= 0:
        raise ValueError("positive calibrated variance")
    shared = -np.sum(residual ** 2, axis=3) / (2 * variance)
    # The omitted Gaussian normalizer is identical for every component/class.
    iid = logsumexp(shared, axis=1) - np.log(shared.shape[1])
    return np.concatenate((iid[:, None, :], shared), axis=1)


@dataclass
class JointState:
    log_weight: np.ndarray
    moment: np.ndarray


def new_state(batch, grid_count):
    weights = np.r_[.5, np.full(grid_count, .5 / grid_count)]
    return JointState(np.broadcast_to(np.log(weights), (batch, grid_count + 1)).copy(),
                      np.zeros((batch, grid_count + 1, 2, 3)))


def mixture_step(state, log_emission, event_prior, payload):
    """Consume current evidence only; labels/ideal memory are not arguments."""
    emission, prior = np.asarray(log_emission), np.asarray(event_prior)
    if emission.shape != state.log_weight.shape + (3,) or state.moment.shape != state.log_weight.shape + (2, 3):
        raise ValueError("mixture state/emission shape")
    if prior.shape != (3,) or np.any(prior <= 0) or not np.isclose(prior.sum(), 1):
        raise ValueError("positive event prior simplex")
    if not np.isfinite(emission).all() or not np.isfinite(state.log_weight).all():
        raise ValueError("finite log likelihoods and weights")
    log_joint = emission + np.log(prior)[None, None, :]
    log_evidence = logsumexp(log_joint, axis=2)
    conditional_probability = np.exp(log_joint - log_evidence[:, :, None])
    log_weight = state.log_weight + log_evidence
    log_weight -= logsumexp(log_weight, axis=1)[:, None]
    batch, count = log_weight.shape
    conditional_moment = moment_step(state.moment.reshape(batch * count, 2, 3),
                                     conditional_probability.reshape(batch * count, 3),
                                     np.repeat(payload, count)).reshape(batch, count, 2, 3)
    weight = np.exp(log_weight)
    marginal_moment = np.sum(weight[:, :, None, None] * conditional_moment, axis=1)
    marginal_probability = np.sum(weight[:, :, None] * conditional_probability, axis=1)
    return JointState(log_weight, conditional_moment), {
        "moment": marginal_moment, "probability": marginal_probability,
        "iid_probability": conditional_probability[:, 0], "weight": weight,
        "conditional_probability": conditional_probability}


def observer_step(state, observation_q24, payload, model):
    return mixture_step(state, log_emissions(observation_q24, model), model["event_prior"], payload)
