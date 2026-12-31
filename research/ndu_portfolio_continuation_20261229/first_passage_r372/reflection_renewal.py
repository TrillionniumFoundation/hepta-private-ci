"""Independent binomial/ballot renewal formula for the finite lattice contract.

Imports only immutable state types/validation, not one_tick/advance/boundary closure.
"""
from collections import defaultdict
from dataclasses import replace
from fractions import Fraction
from math import comb
from lattice_first_passage import Config, State, integer


def choose(n, k):
    return comb(n, k) if 0 <= k <= n else 0


def first_hit_probability(x, k):
    if x <= 0 or k < x or (k - x) % 2:
        return Fraction(0)
    return Fraction(x * choose(k, (k - x) // 2), k * (2 ** k))


def survivor_probability(x, y, ticks):
    if x <= 0 or y <= 0 or (ticks + y - x) % 2:
        return Fraction(0)
    numerator = (choose(ticks, (ticks + y - x) // 2)
                 - choose(ticks, (ticks + y + x) // 2))
    return Fraction(numerator, 2 ** ticks)


def renewal_law(state, cfg, steps):
    """Closed first-hit renewal; no per-sign-path step function is called."""
    state.validate(cfg)
    integer(steps, "steps", 0, state.ticks_left)
    if state.mode != "active":
        return {state: Fraction(1)}
    if state.ticks_left == 0:
        return {replace(state, mode="horizon"): Fraction(1)}
    if state.position == 0:
        hit = state.elapsed if state.first_hit_tick == -1 else state.first_hit_tick
        if state.resets_left == 0:
            return {replace(state, mode="guard", first_hit_tick=hit): Fraction(1)}
        new = replace(state, position=cfg.reset_position, age=0,
                      resets_left=state.resets_left - 1,
                      resets_used=state.resets_used + 1, first_hit_tick=hit)
        return renewal_law(new, cfg, steps)
    if steps == 0:
        return {state: Fraction(1)}
    if state.age < cfg.hold_ticks:
        wait = min(steps, cfg.hold_ticks - state.age)
        new = replace(state, age=state.age + wait,
                      elapsed=state.elapsed + wait, ticks_left=state.ticks_left - wait)
        if new.ticks_left == 0:
            new = replace(new, mode="horizon")
        return renewal_law(new, cfg, steps - wait)
    out = defaultdict(Fraction)
    for y in range(1, state.position + steps + 1):
        mass = survivor_probability(state.position, y, steps)
        if mass:
            new = replace(state, position=y, age=state.age + steps,
                          elapsed=state.elapsed + steps,
                          ticks_left=state.ticks_left - steps)
            if new.ticks_left == 0:
                new = replace(new, mode="horizon")
            out[new] += mass
    for k in range(1, steps + 1):
        mass = first_hit_probability(state.position, k)
        if not mass:
            continue
        hit = state.elapsed + k if state.first_hit_tick == -1 else state.first_hit_tick
        new = replace(state, position=0, age=state.age + k,
                      elapsed=state.elapsed + k, ticks_left=state.ticks_left - k,
                      first_hit_tick=hit)
        if new.ticks_left == 0:
            out[replace(new, mode="horizon")] += mass
        elif new.resets_left == 0:
            out[replace(new, mode="guard")] += mass
        else:
            new = replace(new, position=cfg.reset_position, age=0,
                          resets_left=new.resets_left - 1,
                          resets_used=new.resets_used + 1)
            for target, conditional in renewal_law(new, cfg, steps - k).items():
                out[target] += mass * conditional
    return dict(out)

