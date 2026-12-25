"""Finite affine-NDU formation primitives; no terminal CE or risk tilt.

One outer interval is a declared task-clock unit, not measured wall time.
The pinned HCSN body retains its own fixed discretization and internal dt.
"""
from dataclasses import dataclass
import math
import numpy as np
from dynamic_portfolio import frozen


def integral_discount(rate):
    if not math.isfinite(rate) or rate < 0:
        raise ValueError("finite nonnegative discount required")
    return 1.0 if rate == 0 else -math.expm1(-rate)/rate


@dataclass(frozen=True)
class FormationControl:
    row: int
    feature: np.ndarray
    preference_before: float
    tanh_drive: float
    value: float
    preference_after: float
    enabled: bool


@dataclass(frozen=True)
class CompletionState:
    clock: int
    preference: float
    outputs: np.ndarray
    completed: tuple
    committed: bool
    body_state: tuple

    def absorb_to_horizon(self):
        """The committed h-gate freezes u, payload and body; no extra flow."""
        if self.clock != 1 or not self.committed or self.completed != (True, True):
            raise ValueError("only an already completed joint branch can absorb")
        return CompletionState(2, self.preference, self.outputs,
                               self.completed, True, self.body_state)


def form_control(weight, row, feature, preference, *, enabled, maximum, decay, gain):
    phi = frozen(np.concatenate((feature, [preference, 1.0])))
    if phi.shape != (8,) or row not in (0, 1, 2):
        raise ValueError("three rows and [six features, u, one] required")
    if not math.isfinite(preference):
        raise ValueError("finite inherited preference required")
    # Disabling formation omits the drive as well as its parameter derivative.
    drive = float(weight[row]@phi) if enabled else 0.0
    if not math.isfinite(drive):
        raise ArithmeticError("nonfinite formation drive")
    tangent = math.tanh(drive)
    value = maximum*tangent
    after = decay*preference+gain*value
    if not math.isfinite(after):
        raise ArithmeticError("preference transition exceeded binary64 range")
    return FormationControl(row, phi, float(preference), tangent, value, after, enabled)


def terminal_fields(outputs, preference, targets, consistency):
    y, target = frozen(outputs), frozen(targets)
    if y.shape != (2,) or target.shape != (2,) or not math.isfinite(preference):
        raise ValueError("two outputs and finite preference required")
    small = math.exp(-abs(preference))
    weight = 1/(1+small) if preference >= 0 else small/(1+small)
    error, mismatch = y-target, float(y[0]-y[1])
    qualities = 1-error*error
    cross = consistency*mismatch*mismatch
    value = float(weight*qualities[0]+(1-weight)*qualities[1]-cross)
    output_bar = -2*error*np.array([weight, 1-weight])
    output_bar -= 2*consistency*mismatch*np.array([1.0, -1.0])
    preference_bar = float(weight*(1-weight)*(qualities[0]-qualities[1]))
    external = float(1-.5*(error@error)-cross)
    values = np.array([value, external, preference_bar, weight])
    if not np.isfinite(values).all() or not np.isfinite(output_bar).all():
        raise ArithmeticError("terminal fields exceeded binary64 range")
    return value, frozen(output_bar), preference_bar, external, frozen(qualities), weight
