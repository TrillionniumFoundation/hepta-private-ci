"""Conditional entropic utility and selected-trajectory OCE derivatives."""

import numpy as np


def _law(probabilities, rewards):
    probabilities, rewards = np.broadcast_arrays(
        np.asarray(probabilities, dtype=np.float64),
        np.asarray(rewards, dtype=np.float64),
    )
    if probabilities.ndim == 0 or probabilities.shape[-1] == 0:
        raise ValueError("A nonempty outcome axis is required")
    if not np.all(np.isfinite(probabilities)) or np.any(probabilities < 0):
        raise ValueError("Probabilities must be finite and nonnegative")
    if not np.all(np.isfinite(rewards)):
        raise ValueError("Rewards must be finite")
    total = probabilities.sum(axis=-1, keepdims=True)
    if not np.allclose(total, 1.0, rtol=0, atol=1e-10):
        raise ValueError("Every conditional law must sum to one")
    return probabilities / total, rewards


def _gamma(risk_aversion, positive=False):
    risk_aversion = float(risk_aversion)
    if not np.isfinite(risk_aversion) or risk_aversion < 0:
        raise ValueError("Risk aversion must be finite and nonnegative")
    if positive and risk_aversion == 0:
        raise ValueError("OCE derivatives require positive risk aversion")
    return risk_aversion


def ce_value_and_grad(probabilities, rewards, risk_aversion):
    """Return utility, reward derivative, and softmax-logit derivative."""
    probabilities, rewards = _law(probabilities, rewards)
    risk_aversion = _gamma(risk_aversion)
    outer_shape = rewards.shape[:-1]
    probabilities = probabilities.reshape(-1, rewards.shape[-1])
    rewards = rewards.reshape(probabilities.shape)
    mean = np.sum(probabilities * rewards, axis=-1)
    centered = rewards - mean[:, None]
    if risk_aversion == 0:
        reward_gradient = probabilities
        logit_gradient = probabilities * centered
        value = mean
    else:
        scaled = -risk_aversion * centered
        pivot = np.max(np.where(probabilities > 0, scaled, -np.inf), axis=-1)
        exponential = np.exp(
            np.where(probabilities > 0, scaled - pivot[:, None], -np.inf)
        )
        weights = probabilities * exponential
        normalizer = weights.sum(axis=-1)
        log_partition = pivot + np.log(normalizer)
        small = np.max(np.abs(scaled), axis=-1) < 1e-4
        if np.any(small):
            log_partition[small] = np.log1p(
                np.sum(probabilities[small] * np.expm1(scaled[small]), axis=-1)
            )
        reward_gradient = weights / normalizer[:, None]
        logit_gradient = (probabilities - reward_gradient) / risk_aversion
        if np.any(small):
            logit_gradient[small] = (
                -probabilities[small]
                * np.expm1(scaled[small] - log_partition[small, None])
                / risk_aversion
            )
        value = mean - log_partition / risk_aversion
    shape = outer_shape + (probabilities.shape[-1],)
    return (
        value.reshape(outer_shape),
        reward_gradient.reshape(shape),
        logit_gradient.reshape(shape),
    )


def certainty_equivalent(probabilities, rewards, risk_aversion):
    return ce_value_and_grad(probabilities, rewards, risk_aversion)[0]


def selected_oce_terms(rewards, critic, risk_aversion):
    """Per-path value, path derivative, score multiplier, critic derivative."""
    risk_aversion = _gamma(risk_aversion, positive=True)
    rewards, critic = np.broadcast_arrays(
        np.asarray(rewards, dtype=np.float64), np.asarray(critic, dtype=np.float64)
    )
    if not np.all(np.isfinite(rewards)) or not np.all(np.isfinite(critic)):
        raise ValueError("Rewards and critic must be finite")
    exponent = -risk_aversion * (rewards - critic)
    if np.any(exponent > 700):
        raise ValueError("OCE exponent exceeds the supported numerical range")
    exponential_minus_one = np.expm1(exponent)
    return (
        critic - exponential_minus_one / risk_aversion,
        np.exp(exponent),
        -exponential_minus_one / risk_aversion,
        -exponential_minus_one,
    )


def oce_value_and_grad(probabilities, rewards, critic, risk_aversion):
    probabilities, rewards = _law(probabilities, rewards)
    critic = np.broadcast_to(np.asarray(critic, dtype=np.float64), rewards.shape[:-1])
    value, path_weight, score_weight, critic_gradient = selected_oce_terms(
        rewards, critic[..., None], risk_aversion
    )
    mean_score_weight = np.sum(probabilities * score_weight, axis=-1, keepdims=True)
    return (
        np.sum(probabilities * value, axis=-1),
        probabilities * path_weight,
        probabilities * (score_weight - mean_score_weight),
        np.sum(probabilities * critic_gradient, axis=-1),
    )
