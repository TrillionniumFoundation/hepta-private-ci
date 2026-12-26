"""Pinned full HCSNQ001 state -> frozen all8 preferences -> weighted NDU.

This is an additive integration surface. It does not replace the old actor,
select a policy, infer a target law, or implement a media feedback channel.
The module imports only the standard library; the caller supplies the actual
already-loaded NumPy QVI module and frozen scalar weighted-driver module.
"""

from dataclasses import dataclass
import hashlib
import math
from numbers import Real
from pathlib import Path
from types import ModuleType


QVI_SHA256 = "40bb9a0d9de91a45b35a3cefd34e43e1b31c93cf9036fe9a6a2bbbad7331c7ca"
DRIVER_SHA256 = "12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd"
LAYOUT = "HCSNQ001/F64/boundary8-active8x40-age8x8-escape8"
PROFILE = "hepta.hcsn.weighted-preference-state-bridge.v1"
WIDTHS = (8, 320, 64, 8)


def _finite(value, name):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(name + " must be a finite real scalar")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(name + " is not representable") from exc
    if not math.isfinite(result):
        raise ValueError(name + " must be finite")
    return result


def _batch(values, count, name):
    if not isinstance(values, (tuple, list)) or len(values) != count:
        raise ValueError(name + " requires one explicit entry per state row")
    return tuple(values)


def _module(module, expected):
    if not isinstance(module, ModuleType) or not getattr(module, "__file__", None):
        raise ValueError("an explicitly loaded frozen module is required")
    if hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest() != expected:
        raise ValueError("the frozen integration dependency differs")
    return module


@dataclass(frozen=True)
class StateStep:
    owner: object
    full_state_words: tuple
    features: tuple
    steps: tuple
    current_fees: tuple
    values: tuple
    profile: str = PROFILE
    layout: str = LAYOUT


@dataclass(frozen=True)
class StatePullback:
    owner: object
    full_state: tuple
    children: tuple
    probability_plus: tuple
    current_fee: tuple
    features: tuple
    profile: str = PROFILE
    layout: str = LAYOUT


class HcsnWeightedAdapter:
    """Local adapter for the exact original full-state and preference maps.

    Probability entries describe visible outcomes CONDITIONAL ON one action.
    They are not entries of the original three-action actor policy. Children
    must already include their own terminal/continuation costs. A known fee
    for the CURRENT edge is then subtracted outside this implicit driver.
    """

    def __init__(self, qvi_module, weighted_module):
        self.q = _module(qvi_module, QVI_SHA256)
        self.driver = _module(weighted_module, DRIVER_SHA256)
        if (self.q.CELLS, self.q.ACTIVE, self.q.AGE, self.q.LOW, self.q.HIGH) != (
                8, 40, 8, -.45, -.05):
            raise ValueError("the original HCSNQ001 physical profile is required")

    def _snapshot(self, state):
        if not isinstance(state, self.q.State):
            raise ValueError("the actual frozen QVI State type is required")
        # Reuse the original F64 shape, positivity, boundary and mass contract.
        state.validate()
        words = tuple(tuple(float(x) for x in row) for row in state.flat())
        if any(len(row) != sum(WIDTHS) for row in words):
            raise ValueError("all 400 original state words must be retained")
        return words

    def forward(self, state, children, probabilities_plus, *, bounds, current_fees):
        words = self._snapshot(state)
        n = len(words)
        children = _batch(children, n, "conditional children")
        probabilities_plus = _batch(probabilities_plus, n, "visible probabilities")
        current_fees = tuple(_finite(x, "current fee")
                             for x in _batch(current_fees, n, "current fees"))
        if any(fee < 0 for fee in current_fees):
            raise ValueError("current deterministic fees must be nonnegative")
        features = tuple(tuple(2*(x-self.q.LOW)/self.q.SPAN-1 for x in row[:8])
                         for row in words)
        steps = tuple(self.driver.implicit_bernoulli(
            child, probability, self.driver.coefficients_from_features(feature), bounds)
            for child, probability, feature in zip(children, probabilities_plus, features))
        values = tuple(self.driver.subtract_current_fee(step, fee)
                       for step, fee in zip(steps, current_fees))
        return StateStep(self, words, features, steps, current_fees, values)

    def pullback(self, step, value_bars):
        if not isinstance(step, StateStep) or step.owner is not self:
            raise ValueError("the step must belong to this exact adapter")
        bars = tuple(_finite(x, "value cotangent")
                     for x in _batch(value_bars, len(step.steps), "value cotangents"))
        local = tuple(self.driver.pullback(s, b) for s, b in zip(step.steps, bars))
        if any(row["features"] is None for row in local):
            raise ValueError("the frozen preference input chain is required")
        # This is the LOCAL preference contribution. Subsequent QVI sweeps
        # add child carry to all 400 coordinates; it must not be discarded.
        full = tuple(tuple(2*x/self.q.SPAN for x in row["features"])+(0.0,)*392
                     for row in local)
        if any(not math.isfinite(x) for row in full for x in row):
            raise FloatingPointError("state cotangent is not representable")
        return StatePullback(self, full, tuple(row["children"] for row in local),
            tuple(row["probability_plus"] for row in local), tuple(-b for b in bars),
            tuple(row["features"] for row in local))

    def qvi_cotangent(self, pullback, template_state):
        """Produce the original q.State cotangent without editing the state."""
        if not isinstance(pullback, StatePullback) or pullback.owner is not self:
            raise ValueError("the pullback must belong to this exact adapter")
        words = self._snapshot(template_state)
        if len(words) != len(pullback.full_state):
            raise ValueError("state cotangent batch differs")
        result = self.q.zero_cotangent(template_state)
        cursor = 0
        for array, width in zip(result.arrays(), WIDTHS):
            for row, cotangent in enumerate(pullback.full_state):
                array.reshape(len(words), width)[row, :] = cotangent[cursor:cursor+width]
            cursor += width
        return result
