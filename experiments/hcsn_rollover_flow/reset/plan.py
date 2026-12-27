"""Finite 67-step reset replay, including replanning from uncertain initial measurements."""
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from implicit.cell import R0, step, prescribe, preactivation
from overwrite.replay import norm


STEPS = 67
BISECTIONS = 32
CAP = .528
SEED = 670103
CORNER = np.array(list(product((-1., 1.), repeat=2)))
SIGNS = np.array(list(product((-1., 1.), repeat=5)))


def starts():
    def launch(first, ticks):
        s, h = np.zeros_like(first), np.full_like(first, R0)
        history = []
        for t in range(ticks):
            s, h = step(s, h, first if t == 0 else 0., .45, 1.)
            history.append(np.stack((s, h), axis=1))
        return np.vstack(history)

    phases = launch(np.array([-.5]), 254)
    grid = launch(np.linspace(-.52, -.48, 37), 103)
    records = np.vstack((phases, grid, [0., R0]))
    assert records.shape == (4066, 2)
    return records


def shoot(s, h, x, save=False):
    """Only the first 65 nominal commands are clipped. Always solve the true step."""
    refs = []
    peak = tail = 0.
    for t in range(STEPS):
        z = x if t < 65 else (.4*s if t == 65 else 0.)
        command, _ = prescribe(s, h, z, .45, 1.)
        if t < 65:
            command = np.clip(command, -CAP, CAP)
        else:
            tail = max(tail, float(abs(command).max()))
        s, h = step(s, h, command, .45, 1.)
        if save:
            peak = max(peak, float(abs(command).max()))
            refs.append(s)
    assert tail < .53
    if not save:
        return h-R0
    assert peak < .53
    return np.asarray(refs), dict(peak_nominal_command=peak, peak_tail=tail,
                                  terminal_abs_s=float(abs(s).max()),
                                  terminal_abs_h_error=float(abs(h-R0).max()),
                                  terminal_norm=float(norm(s, h).max()))


def plan(s, h):
    low, high = np.full_like(s, -.04), np.full_like(s, .56)
    fl, fh = shoot(s, h, low), shoot(s, h, high)
    assert np.all(fl > 0) and np.all(fh < 0)
    endpoints = dict(left_min=float(fl.min()), right_max=float(fh.max()))
    # Keep strict opposite signs. A computed zero can be used as a root directly.
    found = np.zeros_like(s, dtype=bool)
    root = np.zeros_like(s)
    for _ in range(BISECTIONS):
        mid = (low+high)/2
        fm = shoot(s, h, mid)
        assert np.isfinite(fm).all()
        left, right = (~found) & (fm > 0), (~found) & (fm < 0)
        root = np.where((~found) & (fm == 0), mid, root)
        found |= fm == 0
        low, fl = np.where(left, mid, low), np.where(left, fm, fl)
        high, fh = np.where(right, mid, high), np.where(right, fm, fh)
        assert np.all((fl > 0) & (fh < 0) & (low < high))
    x = np.where(found, root, (low+high)/2)
    assert np.all((x >= low) & (x <= high))
    width = float(np.max(np.where(found, 0., high-low)))
    assert width < 1.398e-10
    ref, stats = shoot(s, h, x, True)
    assert stats["terminal_norm"] < 1.e-8
    stats.update(endpoints, plans=s.size, computed_zeros=int(found.sum()),
                 max_nonzero_bracket_width=width, x_min=float(x.min()), x_max=float(x.max()))
    return ref, stats


def replay(points, refs, initial_sign, *, persistent=None, rng=None):
    """No clipping or state overwrites in execution. The first reading is reused."""
    s, h = (np.broadcast_to(v, refs.shape[1:]) for v in points.T)
    peak = actuator = fast = slow = missed = 0.
    for t, z in enumerate(refs):
        if persistent is not None:
            a, b, c, d, e = persistent
        elif rng is not None:
            a, b, c, d, e = rng.choice([-1., 1.], size=(5,)+s.shape)
        else:
            a = b = c = d = e = 0.
        if t == 0:
            a, b = initial_sign.T[:, :, None]
        command, _ = prescribe(s+1.e-6*a, h+1.e-5*b, z, .45, 1.)
        peak = max(peak, float(abs(command).max()))
        drive = .55*np.tanh(preactivation(command, 1.))+1.999999e-6*c
        assert abs(drive-command).max() <= 2.e-6
        actuator = max(actuator, float(abs(drive).max()))
        s, h = step(s, h, drive, .45, 1.)
        s, h = s+1.e-11*d, h+1.e-11*e
        fast = max(fast, float(abs(s).max()))
        slow = max(slow, float(abs(h).max()))
        missed = max(missed, float(abs(s-z).max()))
    final = norm(s, h)
    assert peak < .53 and actuator < .53 and fast < .61 and slow < .45
    assert missed < 9.236e-6 and np.all(final < .0003)
    return dict(trajectories=s.size, peak_command=peak, peak_drive=actuator,
                peak_abs_s=fast, peak_abs_h=slow, peak_tracking_error=missed,
                terminal_abs_s=float(abs(s).max()), terminal_abs_h_error=float(abs(h-R0).max()),
                terminal_norm=float(final.max()), outside=int((final >= .0003).sum()))


def merge(records):
    return {k: (sum if k in ("trajectories", "outside") else max)(r[k] for r in records)
            for k in records[0]}


def run():
    points = starts()
    s, h = points.T
    zero = np.zeros((1, 2))
    clean, exact = plan(s[None], h[None])
    clean_replay = replay(points, clean, zero)
    ref, perturbed = plan(s+1.e-6*CORNER[:, 0, None], h+1.e-5*CORNER[:, 1, None])
    # All 4 initial sign pairs crossed with the 32 persistent process sign tuples.
    # Each batch evaluates all four initial measurement corners at every start.
    fixed = merge([replay(points, ref, CORNER, persistent=sign)
                   for sign in SIGNS])
    random = replay(points, ref, CORNER, rng=np.random.default_rng(SEED))
    return dict(steps=STEPS, bisections=BISECTIONS, seed=SEED,
                counts=dict(phases=254, startup_grid=37*103, rest=1),
                clean_plan=exact, clean_replay=clean_replay, perturbed_plan=perturbed,
                persistent=fixed, random=random)


def verify(current, saved):
    if isinstance(current, dict):
        assert current.keys() == saved.keys()
        for key, value in current.items():
            verify(value, saved[key])
    elif isinstance(current, float):
        assert abs(current-saved) < 1.e-10, (current, saved)
    else:
        assert current == saved


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Requires enabled assertions")
    result = run()
    dest = Path(__file__).with_suffix(".json")
    if "--write" in sys.argv:
        dest.write_text(json.dumps(result, indent=2)+"\n")
    else:
        verify(result, json.loads(dest.read_text()))
    print(json.dumps(result, sort_keys=True))
