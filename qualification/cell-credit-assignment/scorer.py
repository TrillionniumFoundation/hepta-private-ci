"""Research-only candidate scorers; a score never authorizes an action.

Training consumes one observed physical candidate per record. Permuting a pair
does not create a second observation, an unobserved label, or another sample.
"""

from dataclasses import dataclass
import math

import numpy as np


@dataclass(frozen=True)
class Candidate:
    identity: str
    risk: float

    def __post_init__(self):
        if type(self.identity) is not str or not 1 <= len(self.identity) <= 96:
            raise ValueError("bounded physical candidate identity required")
        if type(self.risk) is not float or not math.isfinite(self.risk):
            raise ValueError("finite floating-point risk required")
        if not 0 <= self.risk <= 1:
            raise ValueError("risk must be in [0, 1]")


@dataclass(frozen=True)
class Observation:
    source: str
    context: int
    candidates: tuple[Candidate, Candidate]
    chosen: str
    failure: float
    propensity: float

    def __post_init__(self):
        validate_pair(self.context, self.candidates)
        if type(self.source) is not str or not self.source:
            raise ValueError("sampling source required")
        if self.chosen not in {item.identity for item in self.candidates}:
            raise ValueError("label must belong to an actual candidate")
        if type(self.failure) is not float or self.failure not in (0.0, 1.0):
            raise ValueError("observed binary failure required")
        if (type(self.propensity) is not float
                or not math.isfinite(self.propensity)
                or not 0 < self.propensity <= 1):
            raise ValueError("actual positive logging propensity required")


def validate_pair(context, candidates):
    if type(context) is not int or not 0 <= context < 3:
        raise ValueError("registered context required")
    if (type(candidates) is not tuple or len(candidates) != 2
            or any(type(item) is not Candidate for item in candidates)):
        raise ValueError("exactly two typed candidates required")
    if candidates[0].identity == candidates[1].identity:
        raise ValueError("distinct physical candidates required")


def candidate_features(context, candidate, contextual):
    if contextual:
        features = np.zeros(6, dtype=np.float64)
        features[context] = candidate.risk
        features[3 + context] = 1.0
        return features
    return np.array([candidate.risk, 1.0], dtype=np.float64)


def pair_features(context, candidates):
    left, right = (item.risk for item in candidates)
    return np.array([left, right, left - right,
                     float(context == 0), float(context == 1),
                     float(context == 2), 1.0], dtype=np.float64)


def fit(observations, mode, ridge=1.0):
    """Prior-centered ridge with one row per actually observed outcome.

    Uniform logging is the experiment's design. This routine does not silently
    apply IPS or claim that positive propensity makes arbitrary OPE valid.
    """
    if mode not in ("positional", "shared_linear", "shared_context"):
        raise ValueError("unknown representation")
    if (type(ridge) is not float or not math.isfinite(ridge) or ridge <= 0
            or not isinstance(observations, (tuple, list)) or not observations):
        raise ValueError("finite positive penalty and nonempty observations required")
    if any(type(row) is not Observation for row in observations):
        raise ValueError("typed observations required")
    if len({row.source for row in observations}) != len(observations):
        raise ValueError("a source is one observation, including reordered copies")
    if mode == "positional":
        prior = np.zeros((2, 7), dtype=np.float64)
        prior[0, 0], prior[1, 1] = 1.0, 1.0
    elif mode == "shared_context":
        prior = np.array([[1.0, 1.0, 1.0, 0.0, 0.0, 0.0]])
    else:
        prior = np.array([[1.0, 0.0]])
    width = prior.shape[1]
    grams = np.repeat((ridge * np.eye(width))[None], len(prior), axis=0)
    rhs = ridge * prior.copy()
    counts = [0] * len(prior)
    for row in observations:
        chosen = next(i for i, item in enumerate(row.candidates)
                      if item.identity == row.chosen)
        group = chosen if mode == "positional" else 0
        features = (pair_features(row.context, row.candidates)
                    if mode == "positional" else candidate_features(
                        row.context, row.candidates[chosen], mode == "shared_context"))
        grams[group] += np.outer(features, features)
        rhs[group] += features * row.failure
        counts[group] += 1
    weights = np.stack([np.linalg.solve(gram, target)
                        for gram, target in zip(grams, rhs, strict=True)])
    if not np.isfinite(weights).all():
        raise ValueError("nonfinite fit")
    return {"mode": mode, "weights": weights, "observations": len(observations),
            "observed_rows_per_head": counts,
            "fitted_coefficients": int(weights.size)}


def score(model, context, candidates, symmetrize=False):
    validate_pair(context, candidates)
    mode, weights = model["mode"], model["weights"]
    if mode == "positional":
        values = weights @ pair_features(context, candidates)
        if symmetrize:
            reversed_values = weights @ pair_features(context, candidates[::-1])
            values = (values + reversed_values[::-1]) / 2.0
    elif mode in ("shared_linear", "shared_context"):
        values = np.array([float(weights[0] @ candidate_features(
            context, item, mode == "shared_context")) for item in candidates])
    else:
        raise ValueError("unknown model")
    if not np.isfinite(values).all():
        raise ValueError("nonfinite prediction")
    return values


def select(candidates, scores):
    """Choose lowest predicted failure; exact ties follow identity, not position."""
    if len(candidates) != 2 or len(scores) != 2:
        raise ValueError("paired scores required")
    if not all(math.isfinite(float(value)) for value in scores):
        raise ValueError("finite scores required")
    return min(zip(candidates, scores, strict=True),
               key=lambda item: (float(item[1]), item[0].identity))[0].identity
