"""A two-unit ReLU network with a faulty positive-side readout."""

from dataclasses import dataclass


@dataclass
class Model:
    positive: float = 1.0
    negative: float = 2.0

    def __call__(self, x):
        return self.positive * max(x, 0) + self.negative * max(-x, 0)
