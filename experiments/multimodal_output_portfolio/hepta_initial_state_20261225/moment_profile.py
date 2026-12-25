"""Positive, bounded exponential moments of complete joint net rewards."""

from dataclasses import dataclass
import math
import numpy as np


@dataclass(frozen=True)
class MomentProfile:
    eta: float
    reward_low: float
    reward_high: float

    def __post_init__(self):
        if (not all(math.isfinite(x) for x in
                    (self.eta, self.reward_low, self.reward_high))
                or self.eta <= 0 or self.reward_high < self.reward_low):
            raise ValueError("invalid exponential utility profile")
        if not math.isfinite(self.width) or self.width > 700:
            raise ValueError("reward range underflows the positive moment floor")

    @property
    def width(self):
        return self.eta * (self.reward_high - self.reward_low)

    @property
    def floor(self):
        return math.exp(-self.width)

    def reward_targets(self, rewards):
        """Offline only: FULL net returns, including every actual path fee."""
        rewards = np.asarray(rewards, dtype=np.float64)
        if (not np.all(np.isfinite(rewards)) or np.any(rewards < self.reward_low)
                or np.any(rewards > self.reward_high)):
            raise ValueError("net reward outside the preregistered bound")
        return np.exp(-self.eta * (rewards - self.reward_low))

    def atom_target(self, rewards, probabilities):
        """Average exp over the joint law; do not exponentiate mean reward."""
        terms = self.reward_targets(rewards)
        probabilities = np.asarray(probabilities, dtype=np.float64)
        if (terms.ndim != 1 or probabilities.shape != terms.shape
                or not np.all(np.isfinite(probabilities))
                or np.any(probabilities < 0)
                or abs(math.fsum(probabilities) - 1) > 1e-12):
            raise ValueError("invalid joint terminal law")
        value = math.fsum(float(p) * float(x) for p, x in zip(probabilities, terms))
        return float(np.clip(value, self.floor, 1.0))

    def values(self, moments):
        moments = np.asarray(moments, dtype=np.float64)
        if (not np.all(np.isfinite(moments)) or np.any(moments < self.floor)
                or np.any(moments > 1)):
            raise ValueError("invalid rescaled moment")
        return self.reward_low - np.log(moments) / self.eta

    def value_error_bound(self, moment_error):
        """Both actual and clipped predicted moments lie in [floor, 1]."""
        if not math.isfinite(moment_error) or moment_error < 0:
            raise ValueError("invalid externally established uniform error")
        return math.log1p(min(moment_error, 1 - self.floor) / self.floor) / self.eta
