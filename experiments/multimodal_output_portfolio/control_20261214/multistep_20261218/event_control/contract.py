"""Registered finite event controller contract; abstract work and utility are separate."""
import math
from dataclasses import dataclass, fields
from numbers import Real


def real(value, name, lower, upper):
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value) or not lower <= value <= upper:
        raise ValueError(f"{name}: finite real in [{lower}, {upper}] required")


@dataclass(frozen=True)
class Action:
    name: str
    mode: int
    gap: float = 0.75
    mu: float = 1.0
    sigma: float = 1.0
    c_B: float = 0.5
    k_B: float = 0.125
    c_U: float = 0.05
    k_U: float = 0.02
    delta: float = 0.0

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name or len(self.name) > 40 or type(self.mode) is not int or not 0 <= self.mode < 4:
            raise ValueError("bounded action name and integer mode in 0..3 required")
        for f in fields(self):
            if f.name not in ("name", "mode"):
                real(getattr(self, f.name), f.name, -3 if f.name == "mu" else 0, 3)
        if not 0.25 <= self.gap <= 3 or not 0.5 <= self.sigma <= 2 or self.c_B not in (0.25, 0.5, 1.0, 2.0):
            raise ValueError("registered gap, diffusion and binary physical rate required")


@dataclass(frozen=True)
class Model:
    actions: tuple
    gains: tuple
    limits: tuple
    H: float = 1.5
    e_B: float = 0.25
    emit_U: float = 0.02
    base: float = 0.0
    bonus: float = 0.4
    budget_credit: float = 0.0
    lateness: float = 0.0
    rho_base: float = 0.7
    rho_time: float = 0.0
    rho_missing: float = 0.0

    def __post_init__(self):
        if type(self.actions) is not tuple or not 1 <= len(self.actions) <= 4 or any(type(a) is not Action for a in self.actions):
            raise ValueError("one to four registered Action objects required")
        if type(self.gains) is not tuple or type(self.limits) is not tuple or not 1 <= len(self.gains) <= 4 or len(self.limits) != len(self.gains):
            raise ValueError("matching tuples of gains and progress limits required")
        if len({a.name for a in self.actions}) != len(self.actions) or any(a.mode >= len(self.gains) for a in self.actions):
            raise ValueError("unique names and valid mode indices required")
        for gain in self.gains:
            real(gain, "gain", 0, 2)
        if any(type(n) is not int or not 1 <= n <= 4 for n in self.limits):
            raise ValueError("each progress limit is an integer in 1..4")
        for f in fields(self):
            if f.name not in ("actions", "gains", "limits"):
                real(getattr(self, f.name), f.name, -2 if f.name == "base" else 0, 4)
        if self.H <= 0 or self.e_B <= 0:
            raise ValueError("positive finite deadline and emit physical reserve required")
        if 0 < self.rho_base < 0.05 or (self.rho_base == 0 and (self.rho_time != 0 or self.rho_missing != 0)):
            raise ValueError("risk is identically zero, or its base is at least 0.05")


@dataclass(frozen=True)
class State:
    t: float
    B: float
    progress: tuple


def validate_state(model, state):
    if type(model) is not Model or type(state) is not State:
        raise ValueError("registered Model and State required")
    real(state.t, "state time", 0, model.H)
    real(state.B, "state budget", model.e_B, 8)
    if type(state.progress) is not tuple or len(state.progress) != len(model.gains) or any(type(n) is not int or not 0 <= n <= limit for n, limit in zip(state.progress, model.limits)):
        raise ValueError("progress must be inside each registered mode limit")


def terminal(model, state):
    joint = model.bonus if all(state.progress) else 0.0
    return model.base + math.fsum(g * n for g, n in zip(model.gains, state.progress)) + joint + model.budget_credit * (state.B - model.e_B) - model.lateness * state.t


def risk(model, state):
    missing = sum(n == 0 for n in state.progress) / len(state.progress)
    return model.rho_base + model.rho_time * state.t / model.H + model.rho_missing * missing
