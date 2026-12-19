"""C1 inward feedback applied before the existing per-cell common clock.

This is an explicitly changed field. Complex values are derivative probes,
using the real branch of a C1 piecewise polynomial, not physical states.
"""

from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
sys.path.insert(0, str(PARENT))
from bounded_clock import BoundedClock


def smoothstep(value):
    value = np.asarray(value)
    polynomial = value * value * (3 - 2 * value)
    return np.where(value.real <= 0, np.zeros_like(value),
                    np.where(value.real >= 1, np.ones_like(value), polynomial))


class GuardedClock(BoundedClock):
    def __init__(self):
        super().__init__()
        self.guard_protocol = json.loads((HERE / "protocol.json").read_text())
        for name, expected in self.guard_protocol["source_sha256"].items():
            if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != expected:
                raise ValueError("guarded clock source identity: " + name)
        self.margin_width = self.guard_protocol["guard"]["margin"]
        self.strength = self.guard_protocol["guard"]["strength"]
        if not 0 < self.margin_width < (self.high - self.low) / 4:
            raise ValueError("nonoverlapping guard collars required")

    def guard(self, margin):
        m = self.margin_width
        lower = smoothstep((self.low + 2 * m - margin) / m)
        upper = smoothstep((margin - (self.high - 2 * m)) / m)
        return self.strength * (lower - upper)

    def rhs(self, state, theta, clock=True):
        result = super().rhs(state, theta, clock)
        if clock:
            margin = self.margin(np.asarray(state)[..., 0::3])
            result[..., 0::3] += self.coordinate_rate * self.guard(margin)
        else:
            margin = self.components(state, theta, False)[1]
            result[..., 0::3] += self.guard(margin)
        return result

    def initial(self, theta, clock=True, relative=None):
        relative = self.protocol["relative_initial"] if relative is None else relative
        values = np.asarray(relative)
        low = Fraction(self.low) + Fraction(self.margin_width)
        high = Fraction(self.high) - Fraction(self.margin_width)
        if any(not low <= Fraction(float(x)) <= high for x in values[0::3].real):
            raise ValueError("initial margins must be in the certified inner interval")
        if np.any(values[1::3].real < 0) or np.any(values[1::3].real > 1.62):
            raise ValueError("initial recovery must be in [0, 1.62]")
        if np.any(abs(values[2::3].real) > 2):
            raise ValueError("initial adaptation magnitude must be at most two")
        result = super().initial(theta, clock, relative)
        self.validate(result, theta)
        return result

