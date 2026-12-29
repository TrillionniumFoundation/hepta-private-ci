"""Typed CPU adapter for the repository's actual moving implicit HCSN cell.

The Risk field incorporates the declared reset point and refractory delay.
The phase state has no hard-reset event: its update is endpoint implicit Euler.
No weight training or differentiation occurs in this adapter.
"""

from dataclasses import asdict, dataclass
import math
from pathlib import Path
import sys

import numpy as np

_SOURCE = Path(__file__).resolve().parents[1] / "fixed_upper_moving_implicit_edit_20261222"
if str(_SOURCE) not in sys.path:
    sys.path.insert(0, str(_SOURCE))
from implicit import MovingImplicit
from moving import MovingPhase


@dataclass(frozen=True)
class HCSNState:
    x: float
    v: float
    b: float

    def as_tuple(self):
        return self.x, self.v, self.b


@dataclass(frozen=True)
class HCSNOutput:
    state: HCSNState
    margin: float
    risk: float
    call: float
    boundary: float
    target_boundary: float
    root_residual: float
    dynamic_residual_max: float
    root_evaluations: int

    def to_dict(self):
        return asdict(self)


class HCSNCell:
    """Stateless explicit-state wrapper; optional parameters define a new profile."""

    def __init__(self, *, risk_weight=1.0, dt=0.1):
        self.operator = MovingImplicit(phase=MovingPhase(
            risk_weight=risk_weight, dt=dt, substeps=1))

    def initial_state(self):
        lo, hi = self.operator.phase.boundary_box
        return HCSNState(0.0, 0.0, (lo + hi) / 2)

    def describe(self):
        return dict(configuration=self.operator.configuration(),
                    reset_semantics="reset-corrected Risk field; no hard phase reset",
                    runtime="Python/NumPy/SciPy CPU reference",
                    weight_update="none",
                    output_order=["margin", "risk", "call", "boundary"])

    def step(self, state, drive, boundary_logit):
        before = state.as_tuple() if isinstance(state, HCSNState) else state
        raw = np.asarray([drive, boundary_logit], dtype=np.float64)
        control = self.operator.raw_control(raw)
        lo, hi = self.operator.phase.boundary_box
        if not lo < control[1] < hi:
            raise ValueError("finite boundary logit is numerically saturated")
        step = self.operator.step(before, control)
        call, risk, margin, boundary = map(float, step.observation.value)
        return HCSNOutput(HCSNState(*map(float, step.after)), margin, risk,
                          call, boundary, float(control[1]),
                          float(step.root_residual),
                          float(np.max(np.abs(step.dynamic_residual))),
                          step.function_evaluations)

    def analytic_control(self, state, *, next_margin, next_boundary=None):
        """Direct target-to-control assignment; no forward step or gradient.

        The next recovery state is determined by the implicit dynamics.
        A physical boundary target is converted to a finite raw logit.
        """
        before = state.as_tuple() if isinstance(state, HCSNState) else state
        old = self.operator.state(before)
        b_next = float(old[2] if next_boundary is None else next_boundary)
        if not math.isfinite(next_margin) or not math.isfinite(b_next):
            raise ValueError("finite next coordinates required")
        p = self.operator.phase
        lo, hi = p.boundary_box
        alpha = self.operator.constants["alpha"]
        target = float(old[2] + (b_next - old[2]) / alpha)
        if not lo < target < hi:
            raise ValueError("next boundary is not strictly one-step reachable")
        probability = (target - lo) / (hi - lo)
        if not 0 < probability < 1:
            raise ArithmeticError("target logit cannot be resolved")
        logit = math.log(probability) - math.log1p(-probability)
        x_next = float(next_margin + b_next)
        v_next = (old[1] + self.operator.h * p.epsilon * x_next) / self.operator.constants["denominator"]
        call, risk, *_ = p.channels(x_next, b_next)
        drive = ((x_next - old[0]) / self.operator.h + p.damping * x_next
                 + p.restoring * call + p.risk_weight * risk + v_next)
        if not math.isfinite(drive):
            raise ArithmeticError("target drive exceeds the numeric domain")
        return float(drive), float(logit)


class AnalyticHCSNBank:
    """Vectorized evaluation of the same default physical fields and implicit law.

    This bounded CPU path uses bisection and checks its actual equation residual.
    It does not evaluate gradients or use the scalar oracle for successful calls.
    It supports the default FixedUpperModel and the same declared boundary box;
    the scalar wrapper remains the independent numerical oracle.
    """

    def __init__(self, *, risk_weight=1.0, dt=0.1):
        self.cell = HCSNCell(risk_weight=risk_weight, dt=dt)
        self.operator = self.cell.operator

    def _states(self, states):
        value = np.asarray(states, dtype=np.float64)
        lo, hi = self.operator.phase.boundary_box
        if (value.ndim != 2 or value.shape[1] != 3 or not len(value)
                or len(value) > 1_048_576 or not np.all(np.isfinite(value))
                or np.any(value[:, 2] < lo) or np.any(value[:, 2] > hi)):
            raise ValueError("finite bounded (N,3) state bank required")
        return value

    def channels(self, x, boundary):
        x, boundary = np.broadcast_arrays(np.asarray(x, dtype=np.float64),
                                          np.asarray(boundary, dtype=np.float64))
        model = self.operator.phase.model
        lo, hi = self.operator.phase.boundary_box
        if (not np.all(np.isfinite(x)) or not np.all(np.isfinite(boundary))
                or np.any(boundary < lo) or np.any(boundary > hi)):
            raise ValueError("finite states and admissible boundaries required")
        positive, negative = model.roots
        length = model.upper - boundary
        point = np.clip(x, boundary, model.upper)
        y = point - boundary
        denominator = -np.expm1((negative - positive) * length)
        a = -np.expm1(negative * length) * np.exp(-positive * length) / denominator
        b = -np.expm1(-positive * length) / denominator
        curvature = -model.reward / model.discount * (a * positive + b * negative)

        def call_value(distance, upper_distance):
            ap = -np.expm1(negative * length) * np.exp(-positive * upper_distance) / denominator
            raw = model.reward / model.discount * (
                distance - ap * -np.expm1(-positive * distance) / positive
                - b * np.expm1(negative * distance) / negative)
            small = max(positive, -negative) * distance < 0.01
            # Match the scalar source's contact Taylor branch without overflow
            # in unused large-distance Taylor terms.
            small_distance = np.where(small, distance, 0.0)
            series = curvature * small_distance * small_distance / 2
            factorial = 2.0
            for order in range(2, 11):
                factorial *= order + 1
                series -= (model.reward / model.discount * small_distance
                           * (a * (positive * small_distance)**order
                              + b * (negative * small_distance)**order) / factorial)
            return np.where(small, series, raw)

        scale = call_value(length, np.zeros_like(length))
        call = call_value(y, model.upper - point) / scale
        call = np.where(x <= boundary, 0.0, np.where(x >= model.upper, 1.0, call))
        z = np.exp((negative - positive) * length)
        h = (positive * np.exp(negative * y)
             - negative * np.exp(negative * length - positive * (model.upper - point))) / (positive - negative * z)
        reset_distance = model.reset - boundary
        scaled = np.exp(negative * length - positive * (model.upper - model.reset)) * -np.expm1(-positive * reset_distance)
        reset_gap = (-positive * np.expm1(negative * reset_distance) + negative * scaled) / (positive - negative * z)
        amplitude = model.missing / (model.missing + model.survival * reset_gap**2)
        risk = amplitude * h * (2 - h)
        if not np.all(np.isfinite(call)) or not np.all(np.isfinite(risk)):
            raise ArithmeticError("unresolved vectorized Call/Risk field")
        return call, risk

    def step_many(self, states, drives, boundary_logits):
        old = self._states(states)
        count = len(old)
        drive, logit = np.broadcast_arrays(np.asarray(drives, dtype=np.float64),
                                           np.asarray(boundary_logits, dtype=np.float64))
        if drive.shape != (count,) or not np.all(np.isfinite(drive)) or not np.all(np.isfinite(logit)):
            raise ValueError("one finite drive and boundary logit per cell required")
        controls = self.operator.raw_control(np.column_stack((drive, logit)))
        lo, hi = self.operator.phase.boundary_box
        target = controls[:, 1]
        if np.any(target <= lo) or np.any(target >= hi):
            raise ValueError("finite boundary logit is numerically saturated")
        p = self.operator.phase
        constants = self.operator.constants
        h, den, d = self.operator.h, constants["denominator"], constants["d"]
        bn = old[:, 2] + constants["alpha"] * (target - old[:, 2])
        rhs = old[:, 0] + h * drive - h * old[:, 1] / den
        lower = (rhs - h * (p.restoring + p.risk_weight * constants["risk_amplitude_max"])) / d
        upper = rhs / d
        if not np.all(np.isfinite(lower)) or not np.all(np.isfinite(upper)):
            raise ArithmeticError("nonfinite root bracket")
        for _ in range(64):
            midpoint = lower + (upper - lower) / 2
            call, risk = self.channels(midpoint, bn)
            residual = d * midpoint + h * (p.restoring * call + p.risk_weight * risk) - rhs
            upper = np.where(residual >= 0, midpoint, upper)
            lower = np.where(residual < 0, midpoint, lower)
        x_next = lower + (upper - lower) / 2
        v_next = (old[:, 1] + h * p.epsilon * x_next) / den
        call, risk = self.channels(x_next, bn)
        residual = d * x_next + h * (p.restoring * call + p.risk_weight * risk) - rhs
        scale = 1 + np.abs(rhs) + np.abs(d * x_next)
        if not np.all(np.isfinite(residual)) or np.any(np.abs(residual) > 2e-13 * scale):
            raise ArithmeticError("vectorized implicit equation residual exceeded budget")
        state = np.column_stack((x_next, v_next, bn))
        if not np.all(np.isfinite(state)):
            raise ArithmeticError("nonfinite next state")
        return dict(state=state, margin=x_next - bn, risk=risk, call=call,
                    boundary=bn, target_boundary=target, root_residual=residual,
                    root_iterations=64, evaluated_cells=count)
