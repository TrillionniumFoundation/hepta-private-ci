"""Observed-action IPS policy research; no native adoption or RSI claim.

References: Swaminathan & Joachims (2015), arXiv:1502.02362,
https://proceedings.mlr.press/v37/swaminathan15.html; Hoeffding (1963),
doi:10.1080/01621459.1963.10500830. This is plain IPS plus L2, not POEM/DR.

Rows contain only the chosen action's reward. Full behavior probabilities are
recorded metadata, not missing reward labels. Features must include an intercept
if wanted. The unmasked softmax family requires support for every action.

The fixed-n bound assumes iid evaluation rows, correct propensities, globally
valid declared reward bounds/propensity floor, and policies/thresholds frozen
before evaluation. Disjoint row IDs alone do not prove independence. Multiple
pre-frozen comparisons use a union bound; adaptive holdout reuse is not covered.
Frozen fixed_cost_delta is candidate-minus-baseline cost in reward units; any
action-dependent cost must already be included in the observed bounded reward.
These declarations and read-only arrays are not an authentication boundary.
"""

from dataclasses import dataclass
import math

import numpy as np


def _number(value, name):
    if isinstance(value, (bool, np.bool_)) or not isinstance(
        value, (int, float, np.integer, np.floating)
    ) or not math.isfinite(float(value)):
        raise ValueError(f"{name} must be a finite real number")
    return float(value)


def _array(value, ndim, name, kinds="fiu"):
    array = np.asarray(value)
    if array.ndim != ndim or array.dtype.kind not in kinds:
        raise ValueError(f"{name} has invalid dimensions or dtype")
    with np.errstate(over="ignore", invalid="ignore"):
        array = np.asarray(array, dtype=np.float64 if kinds == "fiu" else array.dtype)
    if not np.isfinite(array).all():
        raise ValueError(f"{name} contains non-finite values")
    return np.frombuffer(array.tobytes(), dtype=array.dtype).reshape(array.shape)


def _ids(values):
    if isinstance(values, (str, bytes)):
        raise ValueError("row IDs require a sequence of strings")
    ids = tuple(values)
    if any(type(value) is not str or not value for value in ids) or len(set(ids)) != len(ids):
        raise ValueError("row IDs must be unique nonempty strings")
    return ids


@dataclass(frozen=True)
class LoggedBandit:
    x: np.ndarray
    actions: np.ndarray
    rewards: np.ndarray
    behavior: np.ndarray
    support: np.ndarray
    row_ids: tuple[str, ...]
    reward_bounds: tuple[float, float] = (0.0, 1.0)
    propensity_floor: float = 0.05

    def __post_init__(self):
        for name, ndim, kinds in (("x", 2, "fiu"), ("actions", 1, "iu"),
                                  ("rewards", 1, "fiu"), ("behavior", 2, "fiu"),
                                  ("support", 2, "b")):
            object.__setattr__(self, name, _array(getattr(self, name), ndim, name, kinds))
        ids = _ids(self.row_ids)
        floor = _number(self.propensity_floor, "propensity floor")
        if len(self.reward_bounds) != 2:
            raise ValueError("two reward bounds required")
        low, high = (_number(value, "reward bound") for value in self.reward_bounds)
        n, width = self.x.shape
        if n == 0 or width == 0 or self.behavior.shape[0] != n or self.behavior.shape[1] < 2:
            raise ValueError("nonempty features and at least two actions required")
        if self.actions.shape != (n,) or self.rewards.shape != (n,) or len(ids) != n:
            raise ValueError("one action, observed reward and ID per row required")
        if self.support.shape != self.behavior.shape or not np.array_equal(self.support, self.behavior > 0):
            raise ValueError("declared support differs from behavior probabilities")
        if not 0 < floor <= 1 or low > high or np.any((self.rewards < low) | (self.rewards > high)):
            raise ValueError("invalid declared floor or reward bounds")
        if np.any(self.behavior < 0) or np.any(self.behavior > 1) or not np.allclose(
            self.behavior.sum(axis=1), 1.0, rtol=0.0, atol=1e-12
        ) or np.any(self.behavior[self.support] < floor):
            raise ValueError("invalid behavior distribution or global floor")
        if np.any(self.actions >= self.behavior.shape[1]) or np.any(self.actions < 0):
            raise ValueError("invalid logged action")
        if np.any(self.behavior[np.arange(n), self.actions] <= 0):
            raise ValueError("observed action has no logging support")
        object.__setattr__(self, "row_ids", ids)
        object.__setattr__(self, "reward_bounds", (low, high))
        object.__setattr__(self, "propensity_floor", floor)


@dataclass(frozen=True)
class FrozenActor:
    weights: np.ndarray
    training_ids: tuple[str, ...] = ()

    def __post_init__(self):
        weights = _array(self.weights, 2, "weights")
        if weights.shape[0] == 0 or weights.shape[1] < 2:
            raise ValueError("invalid actor shape")
        object.__setattr__(self, "weights", weights)
        object.__setattr__(self, "training_ids", _ids(self.training_ids))


def probabilities(actor, x):
    x = _array(x, 2, "features")
    if x.shape[1] != actor.weights.shape[0]:
        raise ValueError("feature/actor dimensions differ")
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        logits = x @ actor.weights
        logits -= logits.max(axis=1, keepdims=True)
        exponential = np.exp(logits)
        result = exponential / exponential.sum(axis=1, keepdims=True)
    if not np.isfinite(result).all():
        raise ValueError("non-finite policy")
    return result


def objective_and_gradient(batch, weights, l2=0.0):
    """Maximize mean(r * pi(chosen|x) / behavior(chosen|x)) - L2/2."""
    l2 = _number(l2, "l2")
    if l2 < 0 or not batch.support.all():
        raise ValueError("nonnegative regularization and full softmax support required")
    actor = FrozenActor(weights)
    pi = probabilities(actor, batch.x)
    if pi.shape != batch.behavior.shape:
        raise ValueError("policy action width differs from logged behavior")
    rows = np.arange(len(batch.actions))
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        weighted = batch.rewards / batch.behavior[rows, batch.actions]
        chosen = pi[rows, batch.actions]
        scores = -pi.copy()
        scores[rows, batch.actions] += 1.0
        gradient = batch.x.T @ (scores * (weighted * chosen)[:, None]) / len(rows)
        gradient -= l2 * actor.weights
        value = np.mean(weighted * chosen) - l2 * np.sum(actor.weights ** 2) / 2
    if not np.isfinite(gradient).all() or not np.isfinite(value):
        raise ValueError("non-finite IPS objective")
    return float(value), gradient


def fit_ips(batch, parent, steps=200, learning_rate=0.05, l2=0.001):
    learning_rate = _number(learning_rate, "learning rate")
    if type(steps) is not int or not 1 <= steps <= 10000 or learning_rate <= 0:
        raise ValueError("invalid bounded training schedule")
    weights = parent.weights.copy()
    for _ in range(steps):
        _, gradient = objective_and_gradient(batch, weights, l2)
        with np.errstate(over="raise", invalid="raise"):
            weights = weights + learning_rate * gradient
    return FrozenActor(weights, tuple(sorted(set(parent.training_ids) | set(batch.row_ids))))


def evaluate_pair(batch, candidate, baseline, *, alpha=0.05, minimum_gain=0.0,
                  assumption="descriptive", comparisons=1, fixed_cost_delta=0.0):
    """Paired IPS difference; Candidate means research review, never deployment."""
    alpha, minimum_gain, cost = (_number(value, name) for value, name in (
        (alpha, "alpha"), (minimum_gain, "minimum gain"), (fixed_cost_delta, "cost delta")))
    if not 0 < alpha < 1 or minimum_gain < 0 or type(comparisons) is not int or comparisons < 1:
        raise ValueError("invalid frozen evaluation settings")
    if assumption not in ("descriptive", "iid_frozen"):
        raise ValueError("unknown sampling assumption")
    if set(batch.row_ids) & (set(candidate.training_ids) | set(baseline.training_ids)):
        raise ValueError("training/evaluation row overlap")
    pi, old = probabilities(candidate, batch.x), probabilities(baseline, batch.x)
    if pi.shape != batch.behavior.shape or old.shape != pi.shape:
        raise ValueError("policy/logging action widths differ")
    result = dict(n=len(batch.actions), mean_gain=None, lower_bound=None, radius=None,
                  decision="NoUpdate", reason="unsupported", production_adoption=False)
    if not batch.support.all():
        return result
    rows = np.arange(len(batch.actions))
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        paired = batch.rewards * (pi[rows, batch.actions] - old[rows, batch.actions])
        gain = float(np.mean(paired / batch.behavior[rows, batch.actions])) - cost
    if not math.isfinite(gain):
        raise ValueError("non-finite paired utility")
    result.update(mean_gain=gain, reason="descriptive_only")
    if assumption == "descriptive":
        return result
    bound = max(abs(value) for value in batch.reward_bounds) / batch.propensity_floor
    radius = bound * math.sqrt(2 * math.log(comparisons / alpha) / len(rows))
    if not math.isfinite(radius) or not math.isfinite(gain - radius):
        raise ValueError("unrepresentable confidence bound")
    accepted = gain - radius > minimum_gain
    result.update(radius=radius, lower_bound=gain - radius,
                  decision="Candidate" if accepted else "NoUpdate",
                  reason="positive_lower_bound" if accepted else "insufficient_evidence")
    return result
