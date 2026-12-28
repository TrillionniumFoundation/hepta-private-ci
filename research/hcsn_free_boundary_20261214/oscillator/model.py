"""Autonomous, isolated two-dimensional dual-channel oscillator variant.

Parameters are constant along a forward trajectory. Complex arguments are
local derivative probes; the state has no hard threshold or reset operation.
"""

import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def polynomial(coefficients, value, derivative=False):
    result, slope = coefficients[-1], 0 * value
    for coefficient in reversed(coefficients[:-1]):
        if derivative:
            slope = slope * value + result
        result = result * value + coefficient
    return (result, slope) if derivative else result


def smoothstep(value):
    if value.real <= 0:
        return 0 * value, 0 * value
    if value.real >= 1:
        return 1 + 0 * value, 0 * value
    return value * value * (3 - 2 * value), 6 * value * (1 - value)


class AutonomousOscillator:
    def __init__(self):
        self.protocol = json.loads((HERE / "protocol.json").read_text())
        for name, expected in self.protocol["source_sha256"].items():
            if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != expected:
                raise ValueError("oscillator source identity: " + name)
        cache = json.loads((HERE / "centre_coefficients.json").read_text())
        coefficients = cache["coefficient_values"]
        self.boundary, self.rho = coefficients[:2]
        self.p, self.r = tuple(coefficients[2:33]), tuple(coefficients[33:64])
        self.scale = cache["state_scale"]
        self.low, self.high = self.protocol["outer_interval"]
        self.margin = self.protocol["guard"]["margin"]
        self.strength = self.protocol["guard"]["strength"]
        self.section = self.protocol["section"]
        self.epsilon = self.protocol["epsilon"]

    def channels(self, x, derivative=False):
        if not np.isfinite(x) or not self.low <= x.real <= self.high:
            raise ValueError("margin outside finite frozen outer interval")
        if x.real <= 0:
            exponential = self.rho * np.exp(x)
            values = (0 * x, 1 - exponential)
            return values + (0 * x, -exponential) if derivative else values
        u = x / self.scale
        if not derivative:
            return x * x * polynomial(self.p, u), 1 - self.rho - self.rho * x + x * x * polynomial(self.r, u)
        p, dp = polynomial(self.p, u, True)
        r, dr = polynomial(self.r, u, True)
        return (x * x * p, 1 - self.rho - self.rho * x + x * x * r,
                2 * x * p + x * x * dp / self.scale,
                -self.rho + 2 * x * r + x * x * dr / self.scale)

    def guard(self, x):
        lower, dl = smoothstep((self.low + 2 * self.margin - x) / self.margin)
        upper, du = smoothstep((x - (self.high - 2 * self.margin)) / self.margin)
        return self.strength * (lower - upper), -self.strength * (dl + du) / self.margin

    def _inputs(self, state, gain, epsilon):
        state = np.asarray(state)
        epsilon = self.epsilon if epsilon is None else epsilon
        if state.shape != (2,) or not np.isfinite(state).all():
            raise ValueError("finite two-dimensional state required")
        if not np.isfinite(gain) or not 1 <= np.real(gain) <= 3:
            raise ValueError("gain probe outside [1,3]")
        if not np.isfinite(epsilon) or not .001 <= np.real(epsilon) <= .2:
            raise ValueError("epsilon probe outside [.001,.2]")
        return state[0], state[1], epsilon

    def rhs(self, state, gain, epsilon=None):
        x, h, epsilon = self._inputs(state, gain, epsilon)
        call, risk = self.channels(x)
        restoring = 1 + .25 * call / (1 + call)
        q = (x - self.low) * (self.high - x) / (-self.low * self.high)
        raw = -restoring * (x - self.section) - gain * risk + h + self.guard(x)[0]
        return np.array([q * raw, q * epsilon * (gain * risk - h)])

    def derivatives(self, state, gain, epsilon=None):
        """Return field, state Jacobian, parameter Jacobian [gain, epsilon]."""
        x, h, epsilon = self._inputs(state, gain, epsilon)
        call, risk, dc, dr = self.channels(x, True)
        restoring = 1 + .25 * call / (1 + call)
        dk = .25 * dc / (1 + call)**2
        guard, dg = self.guard(x)
        q = (x - self.low) * (self.high - x) / (-self.low * self.high)
        dq = (self.low + self.high - 2 * x) / (-self.low * self.high)
        raw = -restoring * (x - self.section) - gain * risk + h + guard
        recovery = epsilon * (gain * risk - h)
        jac = np.array([[dq * raw + q * (-dk * (x - self.section) - restoring - gain * dr + dg), q],
                        [dq * recovery + q * epsilon * gain * dr, -q * epsilon]])
        parameters = np.array([[-q * risk, 0 * x], [q * epsilon * risk, q * (gain * risk - h)]])
        return np.array([q * raw, q * epsilon * (gain * risk - h)]), jac, parameters

    def equilibrium(self, gain):
        return np.array([self.section, gain * self.channels(self.section)[1]])

    def initial(self):
        return np.array(self.protocol["initial"], dtype=np.float64)
