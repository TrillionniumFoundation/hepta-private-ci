"""Frozen internal computation innovation; never an observation of a hidden target."""
from dataclasses import dataclass, field
import hashlib
import numpy as np
import qvi_batch as q

FLOOR, INTERIOR = 1/16, 14/16


def immutable(value):
    result = np.array(value, dtype=np.float64, copy=True)
    result.flags.writeable = False
    return result


@dataclass(frozen=True)
class SignalStep:
    owner: object
    action: int
    raw: np.ndarray
    probability_plus: np.ndarray


@dataclass(frozen=True)
class FrozenInnovationKernel:
    weight: np.ndarray
    bias: np.ndarray
    source_id: str = field(init=False)

    def __post_init__(self):
        w, b = immutable(self.weight), immutable(self.bias)
        if w.shape != (15, 2) or b.shape != (2,) or not np.isfinite(w).all() or not np.isfinite(b).all():
            raise ValueError("finite 15-by-2 visible kernel and two biases required")
        object.__setattr__(self, "weight", w)
        object.__setattr__(self, "bias", b)
        object.__setattr__(self, "source_id", self.identity())

    def identity(self):
        return hashlib.sha256(b"hepta.natural400.internal-innovation.v1"+
            self.weight.tobytes()+self.bias.tobytes()).hexdigest()

    def check(self):
        if (type(self.weight) is not np.ndarray or type(self.bias) is not np.ndarray
                or self.weight.dtype != np.dtype(np.float64) or self.bias.dtype != np.dtype(np.float64)
                or self.weight.shape != (15, 2) or self.bias.shape != (2,)
                or not np.isfinite(self.weight).all() or not np.isfinite(self.bias).all()):
            raise ValueError("the frozen visible kernel layout changed")
        if self.identity() != self.source_id:
            raise ValueError("the frozen visible kernel changed")

    def evaluate(self, features, action):
        self.check()
        features = np.asarray(features, dtype=np.float64)
        if (features.ndim != 2 or features.shape[1] != 15 or not len(features)
                or not np.isfinite(features).all() or type(action) is not int or action not in (1, 2)):
            raise ValueError("finite visible N-by-15 input and physical action A/B required")
        with np.errstate(over="ignore", invalid="ignore"):
            raw = features @ self.weight[:, action-1]+self.bias[action-1]
        if not np.isfinite(raw).all():
            raise FloatingPointError("unrepresentable visible-kernel computation")
        probability = FLOOR+INTERIOR*q.sigmoid(raw)
        if np.any(probability < FLOOR) or np.any(probability > 1-FLOOR):
            raise FloatingPointError("the declared visible law lost its support bound")
        return SignalStep(self, action, immutable(raw), immutable(probability))

    def pullback(self, step, probability_bar):
        self.check()
        if type(step) is not SignalStep or step.owner is not self:
            raise ValueError("the exact visible-kernel step is required")
        bar = np.asarray(probability_bar, dtype=np.float64)
        if bar.shape != step.probability_plus.shape or not np.isfinite(bar).all():
            raise ValueError("finite visible-probability cotangent required")
        raw_bar = bar*INTERIOR*q.sigmoid_derivative(step.raw)
        result = raw_bar[:, None]*self.weight[:, step.action-1]
        if not np.isfinite(result).all():
            raise FloatingPointError("visible-kernel input cotangent is unrepresentable")
        return result
