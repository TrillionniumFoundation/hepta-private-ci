"""Exact conditional bounds for fixed-dimension asynchronous Cell error graphs.

Inputs are declared nonnegative error gains, not fitted neural weights. This
checker validates those declarations and a supplied finite trace; measuring a
real model's gains and authenticating its observations remain separate tasks.
"""

from dataclasses import dataclass
from fractions import Fraction
import re


def rational(value):
    if type(value) not in (int, str, Fraction):
        raise ValueError("use exact integers or rational strings, not floats/bools")
    if isinstance(value, str) and (len(value) > 80 or not re.fullmatch(
            r"[+-]?[0-9]+(?:/[0-9]+)?", value)):
        raise ValueError("use bounded integer or numerator/denominator text")
    try:
        result = Fraction(value)
    except (ValueError, ZeroDivisionError) as error:
        raise ValueError("invalid rational") from error
    if max(result.numerator.bit_length(), result.denominator.bit_length()) > 256:
        raise ValueError("input rational exceeds 256 bits")
    return result


@dataclass(frozen=True)
class GainMode:
    gain: tuple
    disturbance: tuple


@dataclass(frozen=True, init=False)
class GainBound:
    weights: tuple
    modes: tuple
    contraction: Fraction
    max_delay: int
    sweep_steps: int
    steady_radius: Fraction

    def __init__(self, weights, modes, contraction, *, max_delay, sweep_steps):
        """Check one common weighted norm for every allowed graph mode."""
        if (type(max_delay) is not int or not 0 <= max_delay <= 256
                or type(sweep_steps) is not int or not 1 <= sweep_steps <= 256):
            raise ValueError("delay/sweep must be bounded integers")
        if not 1 <= len(weights) <= 64 or not 1 <= len(modes) <= 64:
            raise ValueError("bounded nonempty coordinates and modes required")
        w = tuple(map(rational, weights))
        q = rational(contraction)
        if min(w) <= 0 or not 0 <= q < 1:
            raise ValueError("positive common weights and 0 <= q < 1 required")
        checked = []
        normalized_noise = Fraction(0)
        for mode in modes:
            if not isinstance(mode, GainMode):
                raise ValueError("GainMode required")
            if len(mode.gain) != len(w) or len(mode.disturbance) != len(w):
                raise ValueError("mode dimension mismatch")
            rows = []
            noise = tuple(map(rational, mode.disturbance))
            if min(noise) < 0:
                raise ValueError("nonnegative disturbance bound required")
            for i, raw in enumerate(mode.gain):
                if len(raw) != len(w):
                    raise ValueError("gain matrix must be square")
                row = tuple(map(rational, raw))
                if min(row) < 0:
                    raise ValueError("signed weights are not nonnegative error gains")
                if sum(a * b for a, b in zip(row, w)) > q * w[i]:
                    raise ValueError("common weighted contraction condition failed")
                rows.append(row)
                normalized_noise = max(normalized_noise, noise[i] / w[i])
            checked.append(GainMode(tuple(rows), noise))
        for name, value in {
            "weights": w, "modes": tuple(checked), "contraction": q,
            "max_delay": max_delay, "sweep_steps": sweep_steps,
            "steady_radius": normalized_noise / (1 - q),
        }.items():
            object.__setattr__(self, name, value)

    def initial_excess(self, history):
        if len(history) != self.max_delay + 1:
            raise ValueError("complete initial delay window required")
        rows = [self.state(row) for row in history]
        return max(Fraction(0), max(
            row[i] / weight - self.steady_radius
            for row in rows for i, weight in enumerate(self.weights)))

    def state(self, row):
        if len(row) != len(self.weights):
            raise ValueError("state dimension mismatch")
        parsed = tuple(map(rational, row))
        if min(parsed) < 0:
            raise ValueError("error states must be nonnegative")
        return parsed

    def envelope(self, initial_excess, time):
        if type(time) is not int or not 0 <= time <= 10000:
            raise ValueError("time must be an integer in 0..10000")
        # Derived exact ratios may be wider than individual input rationals.
        excess = initial_excess if type(initial_excess) is Fraction else rational(initial_excess)
        if excess < 0:
            raise ValueError("initial excess must be nonnegative")
        epochs = time // (self.sweep_steps + self.max_delay)
        return self.steady_radius + self.contraction ** epochs * excess


def check_trace(bound, initial_history, events):
    """Check transitions, sliding-window fairness, delays and the exact bound.

    Event at index t reads time t-delay and produces state t+1. Each event is
    (mode_index, updated_coordinates, delay_matrix, resulting_state). Unupdated
    coordinates must hold. Only this observed prefix is checked.
    """
    if not isinstance(bound, GainBound):
        raise ValueError("GainBound required")
    if not 1 <= len(events) <= 10000:
        raise ValueError("bounded nonempty trace required")
    initial = bound.initial_excess(initial_history)
    history = [bound.state(row) for row in initial_history]
    n = len(bound.weights)
    last = [0] * n
    updated_count = 0
    peak_ratio = Fraction(0)
    for time, event in enumerate(events):
        mode_index, updated, delays, raw_next = event
        if type(mode_index) is not int or not 0 <= mode_index < len(bound.modes):
            raise ValueError("unknown graph mode")
        if (len(set(updated)) != len(updated)
                or any(type(i) is not int or not 0 <= i < n for i in updated)):
            raise ValueError("invalid updated coordinates")
        if len(delays) != n or any(len(row) != n for row in delays):
            raise ValueError("delay dimension mismatch")
        if any(type(d) is not int or not 0 <= d <= bound.max_delay
               for row in delays for d in row):
            raise ValueError("delay outside declared window")
        nxt = bound.state(raw_next)
        mode = bound.modes[mode_index]
        for i in range(n):
            if i in updated:
                upper = mode.disturbance[i] + sum(
                    mode.gain[i][j] * history[-1 - delays[i][j]][j]
                    for j in range(n))
                if nxt[i] > upper:
                    raise ValueError("transition exceeds declared error gain")
                last[i] = time + 1
                updated_count += 1
            elif nxt[i] != history[-1][i]:
                raise ValueError("inactive coordinate did not hold")
        now = time + 1
        if now >= bound.sweep_steps and min(last) <= now - bound.sweep_steps:
            raise ValueError("sliding-window update fairness failed")
        limit = bound.envelope(initial, now)
        observed = max(value / weight for value, weight in zip(nxt, bound.weights))
        if observed > limit:
            raise ValueError("derived asynchronous envelope violated")
        if limit:
            peak_ratio = max(peak_ratio, observed / limit)
        history.append(nxt)
        history = history[-bound.max_delay - 1:]
    return {
        "schema": "hepta.cell.asynchronous-gain-trace.v1",
        "transitions": len(events), "coordinate_updates": updated_count,
        "initial_excess": str(initial), "steady_radius": str(bound.steady_radius),
        "final_envelope": str(bound.envelope(initial, len(events))),
        "final_normalized_error": str(max(
            value / weight for value, weight in zip(history[-1], bound.weights))),
        "peak_observed_to_bound_ratio": str(peak_ratio),
        "scope": "declared gain matrices and supplied finite trace only",
    }
