"""Independent reference and predeclared controls for phase-type belief cells.

The oracle uses scipy.linalg.expm on a directly assembled generator. It imports
no candidate code and contains no Poisson-modulo or trigonometric transition.
Actual F32-stored model values are promoted to F64 before reference evaluation.
No parameter fitting, BP, optimizer, or task-feedback parameter selection occurs.
"""
from dataclasses import dataclass
import math
from typing import Mapping

import numpy as np
from scipy.linalg import expm


def _duration(value: float) -> float:
    if isinstance(value, (bool, complex)):
        raise ValueError("duration must be a real finite nonnegative scalar")
    value = float(value)
    if not math.isfinite(value) or value < 0:
        raise ValueError("duration must be finite and nonnegative")
    return value


@dataclass(frozen=True)
class ReferenceState:
    probabilities: tuple[float, float, float, float]
    physical_time: float = 0.0
    cursor: int = 0


class Oracle:
    """Column-stochastic 0->1->2->3->0 CTMC and exact Bayesian observer."""

    def __init__(self, rate: float, accuracy_by_sensor: Mapping[str, float]):
        self.rate = float(np.float32(rate))
        if not math.isfinite(self.rate) or self.rate <= 0:
            raise ValueError("positive finite F32 rate required")
        self.accuracy_by_sensor = {str(k): float(np.float32(v))
                                   for k, v in accuracy_by_sensor.items()}
        if not self.accuracy_by_sensor or any(
                not math.isfinite(v) or not 0.5 <= v <= 1.0
                for v in self.accuracy_by_sensor.values()):
            raise ValueError("nonempty sensor accuracies in [0.5, 1] required")
        self.generator = np.zeros((4, 4), dtype=np.float64)
        for source in range(4):
            self.generator[source, source] = -self.rate
            self.generator[(source + 1) % 4, source] = self.rate

    def initial(self) -> ReferenceState:
        return ReferenceState((0.25, 0.25, 0.25, 0.25))

    def transition(self, elapsed: float) -> np.ndarray:
        return expm(self.generator * _duration(elapsed))

    def advance(self, state: ReferenceState, elapsed: float) -> ReferenceState:
        elapsed = _duration(elapsed)
        p = self.transition(elapsed) @ np.asarray(state.probabilities)
        return ReferenceState(tuple(float(x) for x in p),
                              state.physical_time + elapsed, state.cursor)

    def forecast(self, state: ReferenceState, elapsed: float = 0.0,
                 delay: float = 0.0) -> float:
        total = _duration(elapsed) + _duration(delay)
        predicted = self.advance(state, total)
        return float(sum(predicted.probabilities[:2]))

    def observe(self, state: ReferenceState, observation: int, sensor: str,
                elapsed: float) -> tuple[ReferenceState, float]:
        if type(observation) is not int or observation not in (-1, 1):
            raise ValueError("observation must be the integer -1 or +1")
        accuracy = self.accuracy_by_sensor[sensor]
        prior = self.advance(state, elapsed)
        p = np.asarray(prior.probabilities)
        truth_sign = np.array([1, 1, -1, -1])
        likelihood = np.where(truth_sign == observation, accuracy, 1 - accuracy)
        unnormalized = p * likelihood
        evidence = float(unnormalized.sum())
        if evidence <= 0 or not math.isfinite(evidence):
            raise ValueError("zero or invalid evidence probability")
        post = unnormalized / evidence
        return ReferenceState(tuple(float(x) for x in post), prior.physical_time,
                              state.cursor + 1), evidence


class Baselines:
    """Independent exact and simpler baselines, updated on the same inputs."""

    def __init__(self, rate: float, accuracy_by_sensor: Mapping[str, float]):
        self.oracle = Oracle(rate, accuracy_by_sensor)
        self.exact = self.oracle.initial()
        self.frozen = self.oracle.initial()
        self.latest = self.oracle.initial()
        self.binary_plus = 0.5
        self.raw_latest_plus = 0.5

    def observe(self, observation: int, sensor: str, elapsed: float) -> None:
        elapsed = _duration(elapsed)
        accuracy = self.oracle.accuracy_by_sensor[sensor]
        self.exact, _ = self.oracle.observe(self.exact, observation, sensor, elapsed)
        self.frozen, _ = self.oracle.observe(self.frozen, observation, sensor, 0.0)
        # Best posterior from this observation alone under the stationary prior.
        self.latest, _ = self.oracle.observe(self.oracle.initial(), observation, sensor, 0.0)
        # A symmetric 2-state CTMC with flip rate r/2 has the same mean dwell 2/r.
        prior = 0.5 + (self.binary_plus - 0.5) * math.exp(-self.oracle.rate * elapsed)
        likelihood_plus = accuracy if observation == 1 else 1 - accuracy
        likelihood_minus = 1 - likelihood_plus
        denominator = prior * likelihood_plus + (1 - prior) * likelihood_minus
        self.binary_plus = prior * likelihood_plus / denominator
        self.raw_latest_plus = likelihood_plus

    def forecast(self, elapsed: float = 0.0, delay: float = 0.0) -> dict[str, float]:
        total = _duration(elapsed) + _duration(delay)
        return {
            "exact_four_state_bayes": self.oracle.forecast(self.exact, elapsed, delay),
            "frozen_clock": float(sum(self.frozen.probabilities[:2])),
            "delete_continuous_state": 0.5,
            "latest_sensor_with_exact_time_prior": self.oracle.forecast(self.latest, total),
            "latest_sensor_raw": self.raw_latest_plus,
            "two_state_bayes_matched_mean_dwell":
                0.5 + (self.binary_plus - 0.5) * math.exp(-self.oracle.rate * total),
        }


def losses(probabilities, labels) -> dict[str, np.ndarray]:
    probabilities = np.asarray(probabilities, dtype=np.float64)
    labels = np.asarray(labels)
    if probabilities.ndim != 1 or labels.shape != probabilities.shape or not len(labels):
        raise ValueError("nonempty aligned one-dimensional inputs required")
    if not np.all(np.isfinite(probabilities)) or np.any((probabilities < 0) | (probabilities > 1)):
        raise ValueError("probabilities must lie in [0, 1]")
    if np.any((labels != -1) & (labels != 1)):
        raise ValueError("labels must be -1 or +1")
    targets = (labels == 1).astype(np.float64)
    clipped = np.clip(probabilities, 1e-12, 1 - 1e-12)
    return {
        "log_loss": -(targets * np.log(clipped) + (1 - targets) * np.log1p(-clipped)),
        "brier": (probabilities - targets) ** 2,
        "error": ((probabilities >= 0.5) != (labels == 1)).astype(np.float64),
    }


def score(probabilities, labels) -> dict[str, float]:
    samples = losses(probabilities, labels)
    result = {name: float(values.mean()) for name, values in samples.items()}
    result["accuracy"] = 1 - result.pop("error")
    return result


def paired_comparison(candidate, baseline, labels) -> dict:
    """Positive values favor candidate; one terminal target per independent episode."""
    left = losses(candidate, labels)
    right = losses(baseline, labels)
    result = {}
    for name in left:
        difference = right[name] - left[name]
        mean = float(difference.mean())
        n = len(difference)
        se = float(difference.std(ddof=1) / math.sqrt(n)) if n > 1 else None
        result[name] = {"baseline_minus_candidate": mean, "episodes": n,
                        "approximate_normal_95pct_ci":
                            [mean - 1.96 * se, mean + 1.96 * se] if se is not None else None}
    return result


def generator_review(rate: float, accuracy_by_sensor: Mapping[str, float]) -> dict:
    """Numerical specification checks, not a task benchmark or weight fitting."""
    oracle = Oracle(rate, accuracy_by_sensor)
    durations = [0.0, 1e-12, 1e-7, .01, .1, .5, 1.0, 2.0, 8.0, 100.0]
    max_mass_error, minimum, max_semigroup_error = 0.0, 1.0, 0.0
    for dt in durations:
        transition = oracle.transition(dt)
        max_mass_error = max(max_mass_error, float(np.max(np.abs(transition.sum(axis=0)-1))))
        minimum = min(minimum, float(transition.min()))
        half = oracle.transition(dt / 2)
        max_semigroup_error = max(max_semigroup_error,
                                  float(np.max(np.abs(half @ half - transition))))
    return {"rate_used": oracle.rate, "accuracy_used": oracle.accuracy_by_sensor,
            "generator": oracle.generator.tolist(), "durations": durations,
            "minimum_transition_entry": minimum,
            "max_probability_mass_error": max_mass_error,
            "max_semigroup_error": max_semigroup_error,
            "candidate_imported": False}
