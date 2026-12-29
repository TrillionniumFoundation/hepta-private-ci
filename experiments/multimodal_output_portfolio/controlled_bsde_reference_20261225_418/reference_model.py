"""Frozen public finite reference for the controlled B-family BSDE.

Only observations, current generated state and the exact posterior are inputs.
This module does not load HCSN, natural data, or a realized hidden target.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math


PROFILE = "hepta.reference.controlled-bsde-b.v1"
ETA = 2.0
EMIT_RESOURCE = Fraction(1, 10)
PRICE = Fraction(1, 100)
EMIT_UTILITY_FEE = Fraction(1, 1000)
H_BOUND = Fraction(2)


def square_root_fraction(value: Fraction) -> Fraction:
    if not isinstance(value, Fraction) or value <= 0:
        raise ValueError("positive exact Fraction step required")
    a, b = math.isqrt(value.numerator), math.isqrt(value.denominator)
    if a * a != value.numerator or b * b != value.denominator:
        raise ValueError("this finite reference requires a rational square root")
    return Fraction(a, b)


@dataclass(frozen=True)
class State:
    x: float
    preference: float
    beta: Fraction  # P(Theta=1 | actually observed history)
    budget_units: Fraction  # available continuation resource divided by h

    def validate(self) -> None:
        if not all(math.isfinite(v) for v in (self.x, self.preference)):
            raise ValueError("finite physical and preference state required")
        if not isinstance(self.beta, Fraction) or not 0 <= self.beta <= 1:
            raise ValueError("exact posterior must be in the simplex")
        if not isinstance(self.budget_units, Fraction) or self.budget_units < 0:
            raise ValueError("nonnegative exact resource reserve required")


def resource_rate(action: int) -> int:
    if type(action) is not int or action not in (0, 1):
        raise ValueError("unknown observation/control mode")
    return 1 + action


def signal_strengths(action: int) -> tuple[Fraction, Fraction]:
    resource_rate(action)
    return (Fraction(0), Fraction(0)) if action == 0 else (Fraction(-2), Fraction(2))


def feasible_actions(state: State, steps_left: int) -> tuple[int, ...]:
    state.validate()
    if type(steps_left) is not int or steps_left < 0:
        raise ValueError("nonnegative integer horizon required")
    if steps_left == 0:
        return ()
    return tuple(a for a in (0, 1) if state.budget_units >= resource_rate(a))


def coefficients(state: State, action: int) -> dict[str, float]:
    state.validate()
    rate = resource_rate(action)
    t = math.tanh(state.preference)
    return {
        "bx": (2 * action - 1) * t / 20.0,
        "sx": (3 + 3 * action) / 5.0,
        "bp": (2 * action - 1) / 10.0 - t / 5.0,
        "sp": (2 + action) / 20.0,
        "r": 0.1 + 0.02 * t,
        "kappa": 0.04 + 0.01 * t,
        "amplitude": 0.1 + 0.02 * t,
        "q": -float(PRICE) * rate,
    }


def terminal(state: State) -> float:
    state.validate()
    u = (1.0 + math.tanh(state.x)) / 2.0
    r0, r1 = 1.0 - u * u, 1.0 - (u - 1.0) ** 2
    b = float(state.beta)
    moment = (1.0 - b) * math.exp(-ETA * r0) + b * math.exp(-ETA * r1)
    return -math.log(moment) / ETA - float(EMIT_UTILITY_FEE)


def observation_law(beta: Fraction, action: int, h: Fraction) -> dict:
    if not isinstance(beta, Fraction) or not 0 <= beta <= 1:
        raise ValueError("posterior outside simplex")
    sh = square_root_fraction(h)
    if sh * H_BOUND > Fraction(1, 2):
        raise ValueError("observation increment exceeds frozen diffusion domain")
    h0, h1 = signal_strengths(action)
    average = (1 - beta) * h0 + beta * h1
    rows = {}
    for sign in (-1, 1):
        target0 = (1 + sign * sh * h0) / 2
        target1 = (1 + sign * sh * h1) / 2
        mass = (1 - beta) * target0 + beta * target1
        posterior = beta * target1 / mass
        rows[sign] = {"mass": mass, "posterior": posterior,
                      "target_mass": (target0, target1)}
    return {"average": average, "sqrt_h": sh, "branches": rows}


def transition(state: State, action: int, sign: int, h: Fraction) -> tuple[State, dict]:
    state.validate()
    rate = resource_rate(action)
    if type(sign) is not int or sign not in (-1, 1):
        raise ValueError("only actual visible binary observations are admitted")
    if state.budget_units < rate:
        raise ValueError("continuation cannot spend the Emit reserve or overdraw")
    law = observation_law(state.beta, action, h)
    row, av = law["branches"][sign], law["average"]
    dw = (sign * float(law["sqrt_h"]) - float(h * av)) / math.sqrt(1.0 - float(h * av * av))
    c = coefficients(state, action)
    child = State(state.x + float(h) * c["bx"] + c["sx"] * dw,
                  state.preference + float(h) * c["bp"] + c["sp"] * dw,
                  row["posterior"], state.budget_units - rate)
    child.validate()
    return child, {**row, "dw": dw, "rate": rate, "average": av}
