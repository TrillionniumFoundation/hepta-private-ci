"""Necessary joint bounds even with arbitrary nonnegative ordered continuation values."""
from dataclasses import replace
import json
import numpy as np
from row_bound import (panels, Constraint, q, F, DAY, UNIT, exp_bounds, RATIO, ceil, STEP,
                       OUT, PIN, CROSS_PIN, sha, save_json)
import row_bound


def terms():
    _, panel = tuple(panels())
    # H(u,v) <= H(0,0) whenever v >= max(u,0). Maximize each exercise
    # independently, ignoring WAIT feasibility, path order and all other days.
    x = replace(panel, V=np.zeros_like(panel.V))
    x.distance = panel.distance
    days = np.unique(x.days)
    assert x.label == 'D' and len(days) == 3
    valid = np.isfinite(x.pay[x.ix]).all(axis=(1, 2))
    for day, expected in ((days[0], 1), (days[2], -1)):
        subset = []
        for i in np.flatnonzero(valid & (x.t[x.ix] // DAY == day)):
            payoff, spread = map(q, x.pay[x.ix[i], 2])
            for s in (1, -1):
                if s * payoff - spread - F(1, 2) > 0:
                    assert s == expected
                    subset.append(Constraint(x, i, s, True, (1,)))
        assert len(subset) == 3
        yield subset


def upper(probe, row_ticks, bias_ticks):
    raw, low, high = probe.total
    best = -8 * UNIT
    for j, d in enumerate(probe.distance, start=1):
        radius = F(row_ticks * (int(d) + 1), STEP * 10**6) + F(bias_ticks, STEP)
        multiplier = ceil(RATIO / exp_bounds(-radius)[0])
        factors = [multiplier if (k >= j) == probe.forward else RATIO for k in range(7)]
        top = sum(a * b for a, b in zip(factors, raw))
        den = sum(a * b for a, b in zip(factors, low if top >= 0 else high))
        best = max(best, ceil(F(UNIT * top, den)))
    if bias_ticks == 0:
        assert best == probe.coefficient(row_ticks)[0]
    return best


def score(x, row_ticks, bias_ticks):
    # Every prior coordinate contributes a nonpositive sum to a Call on
    # one date and a Put on another. The positive threshold is necessary.
    call, put = x
    for a in call:
        for b in put:
            assert np.max(a.prior + b.prior) <= 0
    return sum(max(upper(t, row_ticks, bias_ticks) for t in side) for side in x)


def search(x, row_ticks=None):
    lo, hi = 0, 20000
    while lo + 1 < hi:
        t = (lo + hi) // 2
        u, v = (t, 0) if row_ticks is None else (row_ticks, t)
        if score(x, u, v) < 0:
            lo = t
        else:
            hi = t
    r, b = (lo, 0) if row_ticks is None else (row_ticks, lo)
    achieved = score(x, r, b)
    assert achieved < 0
    return dict(row_norm=r / STEP, max_bias_range=b / STEP, raw_upper=achieved / UNIT,
                raw_exact=str(F(achieved, UNIT)), raw_no_bias=score(x, r, 0) / UNIT)


if __name__ == '__main__':
    assert __debug__
    x = tuple(terms())
    result = [search(x)]
    for level in (0, 100, 200, 258, 300):
        if score(x, level, 0) < 0:
            result.append(search(x, level))
    print(result)
    save_json(OUT / 'ordered.json', dict(sample=PIN, cross=CROSS_PIN, script=sha(__file__),
        dependency=sha(row_bound.__file__), envelope=result))
