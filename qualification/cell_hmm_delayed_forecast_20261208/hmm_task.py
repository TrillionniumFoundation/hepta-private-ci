"""One synthetic task family: past noisy observations predict the next hidden bit."""
from fractions import Fraction

import numpy as np

Q = Fraction(1, 8)
ETA = Fraction(1, 4)
ORACLE_COST = {"filter_calls": 0, "filter_updates": 0, "last_only_calls": 0}


def generate(seed, episodes, length):
    """Control-layer only. No observation at the target time is generated."""
    rng = np.random.default_rng(seed)
    latent = np.empty((episodes, length + 1), dtype=np.int8)
    observed = np.empty((episodes, length, 1), dtype=np.float64)
    latent[:, 0] = rng.integers(0, 2, episodes)
    for t in range(length):
        noise = rng.integers(0, 4, episodes) == 0
        observed[:, t, 0] = 2 * (latent[:, t] ^ noise) - 1
        latent[:, t + 1] = latent[:, t] ^ (rng.integers(0, 8, episodes) == 0)
    return {"observed": observed, "latent": latent, "target": latent[:, length].copy()}


def filter_forecast(history):
    """P(Z_(T+1)=1 | X_1:T), plus posterior and P(X_1:T), as exact rationals."""
    ORACLE_COST["filter_calls"] += 1
    belief, evidence = Fraction(1, 2), Fraction(1)
    for t, observation in enumerate(history):
        ORACLE_COST["filter_updates"] += 1
        assert observation in (-1, 1)
        prior = belief if t == 0 else Q + (1 - 2 * Q) * belief
        likelihood = 1 - ETA if observation == 1 else ETA
        mass = prior * likelihood + (1 - prior) * (1 - likelihood)
        belief = prior * likelihood / mass
        evidence *= mass
    return Q + (1 - 2 * Q) * belief, belief, evidence


def last_observation_forecast(observation):
    """Stationary-prior P(Z_(T+1)=1 | X_T), not P(Z_T=1 | X_T)."""
    ORACLE_COST["last_only_calls"] += 1
    assert observation in (-1, 1)
    posterior = 1 - ETA if observation == 1 else ETA
    return Q + (1 - 2 * Q) * posterior


def oracle_probabilities(observed, independent_table):
    full, last = [], []
    for row in observed:
        probability = filter_forecast(row[:, 0])[0]
        key = "".join("1" if value == 1 else "0" for value in row[:, 0])
        assert probability == independent_table[key]
        full.append(float(probability))
        last.append(float(last_observation_forecast(row[-1, 0])))
    return {"bayes": np.array(full), "memoryless": np.array(last)}


def binary_nll_from_logits(logits, labels):
    """Independent scoring after prediction archival; no gradient or Model call."""
    labels = np.asarray(labels, dtype=np.int64)
    gap = logits[:, 1] - logits[:, 0]
    return np.logaddexp(0.0, np.where(labels == 1, -gap, gap))
