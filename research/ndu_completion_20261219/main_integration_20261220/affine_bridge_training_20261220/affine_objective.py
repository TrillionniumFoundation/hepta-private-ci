"""Exact first-moment gradients under the frozen finite conditional bridge.

The input probability matrix is the original full-row trigram softmax, not a
locally masked row distribution. No training, data access or generation occurs
when this module is imported.
"""
from dataclasses import dataclass
import math
import numpy as np


@dataclass
class RewardMoments:
    mean: float
    expected_counts: np.ndarray
    reward_counts: np.ndarray


def conditional_reward_moments(prob, topology, rewards):
    """Return E[R], E[N], E[R N] under P(path)/P(public mask).

All forward mass/reward arrays share the same prefix scales. Backward reward
arrays are reward-weighted suffix masses, not conditional mean rewards.
    """
    if prob.shape != (topology.s ** 2, topology.k):
        raise ValueError("model/topology shape mismatch")
    if not np.isfinite(prob).all() or not (prob > 0).all():
        raise ValueError("strictly positive finite frozen-model probabilities required")
    if not np.allclose(prob.sum(axis=1), 1.0, rtol=0.0, atol=2e-12):
        raise ValueError("full probability rows must sum to one")
    if len(rewards) != len(topology.layers):
        raise ValueError("one reward array per layer required")
    mass, first, scales, weights = [np.ones(1)], [np.zeros(1)], [], []
    flat = prob.ravel()
    for layer, reward in zip(topology.layers, rewards):
        if reward.shape != layer.token.shape or not np.isfinite(reward).all():
            raise ValueError("finite fixed edge rewards required")
        weight = flat[layer.transition]
        next_mass = np.bincount(
            layer.destination, mass[-1][layer.source] * weight,
            minlength=layer.destination_count,
        )
        next_first = np.bincount(
            layer.destination,
            (first[-1][layer.source] + mass[-1][layer.source] * reward) * weight,
            minlength=layer.destination_count,
        )
        scale = float(next_mass.sum())
        if not math.isfinite(scale) or scale <= 0:
            raise ArithmeticError("conditional mass lost")
        mass.append(next_mass / scale)
        first.append(next_first / scale)
        scales.append(scale)
        weights.append(weight)

    mean = float(first[-1].sum())
    counts, reward_counts = np.zeros(prob.size), np.zeros(prob.size)
    beta, future = np.ones(mass[-1].size), np.zeros(mass[-1].size)
    for position in range(len(topology.layers) - 1, -1, -1):
        layer, reward = topology.layers[position], rewards[position]
        factor = weights[position] / scales[position]
        suffix_mass = beta[layer.destination]
        suffix_reward = future[layer.destination]
        prefix_mass = mass[position][layer.source]
        edge_mass = prefix_mass * factor * suffix_mass
        edge_reward = factor * (
            (first[position][layer.source] + prefix_mass * reward) * suffix_mass
            + prefix_mass * suffix_reward
        )
        if abs(float(edge_mass.sum()) - 1.0) > 2e-9:
            raise ArithmeticError("conditional occupation drift")
        np.add.at(counts, layer.transition, edge_mass)
        np.add.at(reward_counts, layer.transition, edge_reward)
        future = np.bincount(
            layer.source, factor * (suffix_reward + reward * suffix_mass),
            minlength=layer.source_count,
        )
        beta = np.bincount(
            layer.source, factor * suffix_mass, minlength=layer.source_count,
        )
    if not math.isfinite(mean) or abs(float(future[0]) - mean) > 2e-9:
        raise ArithmeticError("forward/backward reward disagreement")
    return RewardMoments(mean, counts.reshape(prob.shape), reward_counts.reshape(prob.shape))


def accuracy_rewards(topology, target):
    """Reference-dependent rewards are for training/isolated scoring only."""
    if topology.holes <= 0:
        raise ValueError("the frozen task requires a nonempty set of missing characters")
    tokens = topology.target_tokens(target)
    return [
        (layer.token == tokens[position]).astype(np.float64) / topology.holes
        if topology.mask[position] == "_" else np.zeros(layer.token.size)
        for position, layer in enumerate(topology.layers)
    ]


def affine_objective(prob, topologies, targets, character_fee=1.0 / 256.0):
    """Return negative mean expected return and its full-logit gradient.

delta=0, no h rescaling. Character fees depend only on the public fixed length,
so they change the value but have zero parameter gradient.
    """
    if not topologies or len(topologies) != len(targets):
        raise ValueError("nonempty paired contexts required")
    if not math.isfinite(character_fee) or character_fee < 0:
        raise ValueError("finite nonnegative fixed character fee required")
    covariance_counts = np.zeros_like(prob)
    means, fees = [], []
    for topology, target in zip(topologies, targets):
        result = conditional_reward_moments(prob, topology, accuracy_rewards(topology, target))
        if not -2e-9 <= result.mean <= 1 + 2e-9:
            raise ArithmeticError("expected quality outside [0,1]")
        covariance_counts += result.reward_counts - result.mean * result.expected_counts
        means.append(result.mean)
        fees.append(len(topology.mask) * character_fee)
    # Both the public-event partition derivative and every full softmax row
    # normalizer are retained. The optimizer minimizes this negative return.
    gradient = -(covariance_counts - prob * covariance_counts.sum(axis=1, keepdims=True))
    gradient /= len(topologies)
    loss = -math.fsum(mean - fee for mean, fee in zip(means, fees)) / len(topologies)
    if not math.isfinite(loss) or not np.isfinite(gradient).all():
        raise ArithmeticError("nonfinite affine objective or gradient")
    return loss, gradient, means
