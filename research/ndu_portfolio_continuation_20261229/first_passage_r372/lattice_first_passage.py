"""Exact finite lattice first-passage/reset kernel. SOURCE_ONLY until reviewed run.

No Brownian/Gaussian evaluator, risk solver, sampling, native call, or training.
Terminal priority: elapsed tick exhausts horizon before a coincident reset.
"""
from dataclasses import dataclass, replace
from fractions import Fraction
from collections import defaultdict

MAX_TICKS = 12
MAX_QUOTA = 4
MAX_COORD = 128


def integer(value, label, lower, upper):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError(label)


@dataclass(frozen=True)
class Config:
    reset_position: int = 2
    hold_ticks: int = 0

    def validate(self):
        integer(self.reset_position, "reset_position", 1, 16)
        integer(self.hold_ticks, "hold_ticks", 0, 8)


@dataclass(frozen=True, order=True)
class State:
    position: int
    age: int
    resets_left: int
    ticks_left: int
    elapsed: int = 0
    resets_used: int = 0
    mode: str = "active"
    first_hit_tick: int = -1

    def validate(self, cfg):
        cfg.validate()
        integer(self.position, "position", 0, MAX_COORD)
        integer(self.age, "age", 0, MAX_COORD)
        integer(self.resets_left, "resets_left", 0, MAX_QUOTA)
        integer(self.resets_used, "resets_used", 0, MAX_QUOTA)
        if self.resets_left + self.resets_used > MAX_QUOTA:
            raise ValueError("total_reset_budget")
        integer(self.ticks_left, "ticks_left", 0, MAX_TICKS)
        integer(self.elapsed, "elapsed", 0, MAX_COORD)
        integer(self.first_hit_tick, "first_hit_tick", -1, self.elapsed)
        if self.mode not in ("active", "guard", "horizon"):
            raise ValueError("mode")
        if self.mode == "guard" and (self.position != 0 or self.resets_left != 0):
            raise ValueError("guard_contract")
        if self.mode == "horizon" and self.ticks_left != 0:
            raise ValueError("horizon_contract")
        if (self.mode == "active" and self.position > 0
                and self.age < cfg.hold_ticks
                and self.position != cfg.reset_position):
            raise ValueError("hold_position")
        if self.elapsed + self.ticks_left > MAX_COORD:
            raise ValueError("time_extent")
        if (self.position + self.ticks_left > MAX_COORD
                or self.age + self.ticks_left > MAX_COORD):
            raise ValueError("remaining_extent")
        if ((self.mode == "guard" or self.resets_used > 0)
                and self.first_hit_tick < 0):
            raise ValueError("missing_first_hit")

    def record(self):
        return {
            "position": self.position, "age": self.age,
            "resets_left": self.resets_left, "ticks_left": self.ticks_left,
            "elapsed": self.elapsed, "resets_used": self.resets_used,
            "mode": self.mode, "first_hit_tick": self.first_hit_tick,
        }


def normalize_boundary(state, cfg):
    """Zero-time boundary closure; at most one reset since reset_position > 0."""
    state.validate(cfg)
    if state.mode != "active":
        return state
    if state.ticks_left == 0:
        return replace(state, mode="horizon")
    if state.position != 0:
        return state
    hit = state.elapsed if state.first_hit_tick == -1 else state.first_hit_tick
    if state.resets_left == 0:
        return replace(state, mode="guard", first_hit_tick=hit)
    return replace(state, position=cfg.reset_position, age=0,
                   resets_left=state.resets_left - 1,
                   resets_used=state.resets_used + 1, first_hit_tick=hit)


def one_tick(state, cfg):
    """One physical lattice tick, including deterministic refractory flow."""
    state = normalize_boundary(state, cfg)
    if state.mode != "active":
        return {state: Fraction(1)}
    left, elapsed, age = state.ticks_left - 1, state.elapsed + 1, state.age + 1
    if state.age < cfg.hold_ticks:
        new = replace(state, age=age, ticks_left=left, elapsed=elapsed)
        return {normalize_boundary(new, cfg): Fraction(1)}
    out = defaultdict(Fraction)
    for step in (-1, 1):
        x = state.position + step
        hit = state.first_hit_tick
        if x == 0 and hit == -1:
            hit = elapsed
        new = replace(state, position=x, age=age, ticks_left=left,
                      elapsed=elapsed, first_hit_tick=hit)
        out[normalize_boundary(new, cfg)] += Fraction(1, 2)
    return dict(out)


def advance(state, cfg, steps):
    """Exact full-state law, not only a marginal position histogram."""
    state.validate(cfg)
    integer(steps, "steps", 0, state.ticks_left)
    law = {normalize_boundary(state, cfg): Fraction(1)}
    for _ in range(steps):
        updated = defaultdict(Fraction)
        for current, mass in law.items():
            for target, conditional in one_tick(current, cfg).items():
                updated[target] += mass * conditional
        law = dict(updated)
    return law


def law_record(law):
    return [{"state": state.record(), "mass": str(mass)}
            for state, mass in sorted(law.items())]


def mass_by_first_hit(law):
    out = defaultdict(Fraction)
    for state, mass in law.items():
        if state.first_hit_tick >= 0:
            out[state.first_hit_tick] += mass
    return dict(out)


def payoff_law(law, payoff):
    out = defaultdict(Fraction)
    for state, mass in law.items():
        value = payoff(state)
        if not isinstance(value, Fraction):
            raise TypeError("payoff_must_be_Fraction")
        out[value] += mass
    return dict(out)

