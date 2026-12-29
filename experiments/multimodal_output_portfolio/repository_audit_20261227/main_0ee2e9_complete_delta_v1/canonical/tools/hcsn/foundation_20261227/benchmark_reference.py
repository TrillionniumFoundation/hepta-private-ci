"""Scalar no-table reference for the declared parameter-field specification.

This module is independent of program.py: it imports neither its formula function
nor its constants, and never reads a generated coefficient table. Constants are
restated from the declared specification to make transcription errors detectable.
It is a numeric rule oracle, not a general-knowledge or semantic evaluator.
"""

import math

import numpy as np


FAMILY_NAMES = ("PERC", "MEM", "PRED", "CTRL", "VERIFY", "ACT", "LEARN")
# (gain, tonic, error cost, discount, boundary shift), all design choices.
FAMILY_PARAMETERS = (
    (.35, .2, .05, .12, -.15),
    (.18, .35, .08, .03, -.3),
    (.55, .1, .12, .08, .0),
    (.8, .05, .2, .1, .1),
    (.25, .1, .25, .2, .3),
    (.65, .15, .18, .15, .15),
    (.3, .05, .1, .06, -.1),
)


def family_for_index(index):
    if isinstance(index, (bool, np.bool_)) or not isinstance(index, (int, np.integer)):
        raise ValueError("integer family index required")
    if not 0 <= index < len(FAMILY_NAMES):
        raise ValueError("family index outside [0,7)")
    return FAMILY_NAMES[index]


def analytic_field(index, coordinates):
    """Four bounded typed inputs to the fourteen declared scalar scores."""
    family_for_index(index)
    values = np.asarray(coordinates, dtype=np.float64)
    if values.shape != (4,) or not np.all(np.isfinite(values)):
        raise ValueError("one finite four-dimensional coordinate required")
    signal, target, uncertainty, budget = map(float, values)
    if not (-1 <= signal <= 1 and -1 <= target <= 1
            and 0 <= uncertainty <= 1 and 0 <= budget <= 1):
        raise ValueError("coordinate outside the declared domain")
    gain, tonic, cost, discount, shift = FAMILY_PARAMETERS[index]
    innovation = target - signal
    square_error = target * target + signal * signal - 2 * target * signal
    belief = 1 / (1 + math.exp(-2 * signal - target))
    running_utility = -(cost + .5) * square_error - .1 * uncertainty - .05 + .05 * budget
    uncertainty_complement = 1 - uncertainty
    forecast = (.75 + .25 * uncertainty) * signal + .25 * uncertainty_complement * target
    continuation = (math.exp(-discount) * math.exp(-.5 * discount * uncertainty)
                    * (1 - .25 * square_error))
    return np.array([
        gain * innovation / (1 + uncertainty) + tonic * signal,
        1.5 * uncertainty - .25 - .5 * budget - .25 * target + shift,
        belief,
        innovation,
        forecast,
        running_utility,
        uncertainty,
        (1 - .5 * uncertainty) * budget / (.25 + budget),
        continuation,
        budget - uncertainty * budget - .25 * abs(innovation),
        .5 * uncertainty * budget * (1 + abs(innovation)),
        running_utility + budget * belief - .15 * uncertainty,
        budget * math.tanh((1 + index / 10) * (signal + target)),
        uncertainty + .5 - .5 * budget + .1 * abs(innovation),
    ], dtype=np.float64)


def indexed_candidate(model):
    """Adapt the model's named families to the benchmark's validated indices."""
    def field(index, coordinates):
        return model.field(family_for_index(index), coordinates)
    return field


def indexed_step(model):
    def step(index, coordinates, state):
        return model.step(family_for_index(index), coordinates, state)
    return step


class AnalyticRuleOracle:
    """Independent scalar fields feeding the repository's physical cell solver.

    The original HCSN solver is shared to isolate parameter-field interpolation
    and its accumulated trajectory effect. This is not an independent proof of
    that physical solver; its separate validation remains necessary.
    """

    def __init__(self, *, dt=float(np.float32(.1)), risk_weight=1.0):
        from .hcsn_adapter import HCSNCell
        self.cell = HCSNCell(dt=dt, risk_weight=risk_weight)

    def field(self, index, coordinates):
        return analytic_field(index, coordinates)

    def step(self, index, coordinates, state=None):
        from .hcsn_adapter import HCSNState
        before = self.cell.initial_state() if state is None else state
        if isinstance(before, dict):
            before = HCSNState(**before)
        outputs = analytic_field(index, coordinates)
        result = self.cell.step(before, float(outputs[0]), float(outputs[1])).to_dict()
        result["outputs"] = outputs.tolist()
        return result
