"""Matched prefix trials, direct fault injection and long-horizon verification."""
import hashlib
import json
from pathlib import Path

import numpy as np

from . import causal_pairs as panels
from . import refresh as model


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def run_stream(events, feedback):
    if not (np.isfinite(events).all() and np.max(abs(events)) <= 1):
        raise ValueError("event range")
    out = np.empty(events.shape[:2], dtype=np.float64)
    for i, row in enumerate(events):
        m = model.reset()
        for j, value in enumerate(row[:, 0]):
            cue = float(value)
            if feedback:
                m = model.step(m, cue)
            else:
                m = model.transition(m, model.pulse(cue), 0.2, feedback=False)
            out[i, j] = m
    return out


def long_trial():
    # Three digital-free trajectories. Stress every update using alternating
    # extreme time steps, with a directed bounded additive perturbation.
    n = 1_000_000
    states = [model.reset()] * 3
    errors = [0.0] * 3
    for t in range(n):
        dt = 0.05 if t % 2 else 0.2
        for i in range(3):
            cue = (-0.25, 0.0, 0.25)[i] if t == 0 else 0.0
            state = model.step(states[i], cue, dt)
            states[i] = state + (0.004, -0.004, -0.004)[i]
            if model.read(states[i]) != i - 1:
                raise ArithmeticError("retention")
            errors[i] = max(errors[i], abs(states[i] - (i - 1)))
    return dict(steps_per_stream=n, checked=3 * n, terminal_states=states,
                maximum_distance_to_attractor=errors)


def negative_controls():
    initial = model.step(model.reset(), 0.25)
    # Simulate an unreported, missing feedback pulse in an unguarded system.
    lost = model.transition(initial, 0.0, 0.2, feedback=False)
    rejected = False
    try:
        model.read(lost)
    except ValueError:
        rejected = True
    after = lost
    for _ in range(32):
        after = model.transition(after, 0.0, 0.2)
    bad_inputs = [True, None, 0.1, -1.001, float("inf"), float("nan")]
    bad_clocks = [True, None, -1, 0, 0.049, 0.201, float("nan")]
    count = 0
    for event, dt in ([(v, 0.2) for v in bad_inputs] + [(0.0, t) for t in bad_clocks]):
        try:
            model.step(initial, event, dt)
        except ValueError:
            count += 1
    conflicts = 0
    for sign in (-1, 1):
        m = model.step(0.0, sign)
        try:
            model.step(m, -sign)
        except model.Conflict:
            conflicts += int(model.read(m) == sign)
    if count != 13 or conflicts != 2 or not rejected or model.read(after) != 0:
        raise AssertionError("fault controls")
    return dict(
        initial=initial, missed_refresh=lost, immediate_guard_rejection=rejected,
        unguarded_after_32_steps=after, invalid_rejected=count, opposing_rejected=conflicts,
        overwrite_after_reset=model.read(model.step(model.reset(), -0.25)),
        legal_wrong_sign_when_initially_empty=model.read(model.step(0.0, -1)),
    )


def main():
    x, y = panels.paired(), panels.prolonged()
    results = {}
    for refresh in (False, True):
        short, long = run_stream(x, refresh), run_stream(y, refresh)
        results["active" if refresh else "no_feedback"] = {
            "short": panels.score(x, short),
            "interval_17_64": panels.score(y[:, :64], long[:, :64], 17),
            "interval_65_2048": panels.score(y, long, 65),
            "all_long": panels.score(y, long),
        }
    grid = [model.pulse(i / 256) for i in range(64, 257)]
    report = dict(
        sources={p.name: digest(p.read_bytes()) for p in
                 (Path(__file__), Path(model.__file__), Path(panels.__file__))},
        short_sha256=digest(x), long_sha256=digest(y),
        absolute_positive_pulse_range=[min(grid), max(grid)],
        paired=results, stress=long_trial(), failures=negative_controls(),
    )
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
