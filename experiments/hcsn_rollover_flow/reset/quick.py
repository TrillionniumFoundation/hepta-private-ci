"""Fast real-arithmetic shot formula and noisy 67-step numerical replay.

Run from the study root with python -B -m reset.quick. No hidden state is
assigned during execution. The 67 references only feed the existing actuator.
"""
from pathlib import Path
import json
import sys

import numpy as np

from implicit.cell import TABLE, R0, step, prescribe
from reset.plan import (CAP, STEPS, SEED, CORNER, SIGNS, starts, shoot,
                        replay, merge, verify)


T = 10
BISECTIONS = 27
LO, HI = -.04, .50
B = .00675
NU = 2*B/(1+B)
RHO = 1-NU


def risk(x):
    """Same reconstructed r as implicit.cell.channels, omitting the tangents."""
    t = (x+.05+8.)*256
    i = t.astype(np.int64)
    assert i.min() >= 0 and i.max() < len(TABLE)
    z = t-i
    return 1.5*(TABLE[i,4]+z*(TABLE[i,5]+z*(TABLE[i,6]+z*TABLE[i,7])))


def extremes(s, h):
    levels = np.array([LO, HI]).reshape((2,)+(1,)*s.ndim)
    fast, slow = s[None], h[None]
    path = np.empty((T, 2)+s.shape)
    for j in range(T):
        u, _ = prescribe(fast, slow, levels, .45, 1.)
        fast, slow = step(fast, slow, np.clip(u, -CAP, CAP), .45, 1.)
        path[j] = fast
    assert np.all(path[:, 0] <= path[:, 1]+1.e-13)
    terminal = float(np.max(abs(path[-1]-levels)))
    assert terminal < 1.e-13
    # The tenth position equals its endpoint exactly in real arithmetic.
    path[-1] = levels
    return path[:, 0], path[:, 1], terminal


def clipped(x, edges):
    return np.clip(x[None], edges[0], edges[1])


def shot(s, h, x, edges):
    fast = clipped(x, edges)
    weighted = RHO**T*h
    old = s
    for j, new in enumerate(fast):
        weighted = weighted+NU*RHO**(T-j-1)*risk(.5*(old+new))
        old = new
    # 55 at x, then x -> .4*x -> 0, with midpoints .7*x and .2*x.
    return (RHO**57*weighted + RHO**2*(1-RHO**55)*risk(x)
            + RHO*NU*risk(.7*x) + NU*risk(.2*x) - R0)


def positions(x, edges):
    ref = np.empty((STEPS,)+x.shape)
    ref[:T] = clipped(x, edges)
    ref[T:65] = x
    ref[65] = .4*x
    ref[66] = 0.
    return ref


def plan(s, h):
    assert STEPS == 67 and CAP == .528 and s.shape == h.shape
    left, right, terminal = extremes(s, h)
    edges = left, right
    lo, hi = np.full_like(s, LO), np.full_like(s, HI)
    fl, fh = shot(s, h, lo, edges), shot(s, h, hi, edges)
    assert np.all(fl > 0) and np.all(fh < 0)
    stats = dict(plans=s.size, max_tenth_endpoint_error=terminal,
                 left_min=float(fl.min()), right_max=float(fh.max()))
    found = np.zeros_like(s, dtype=bool)
    root = np.zeros_like(s)
    for _ in range(BISECTIONS):
        mid = (lo+hi)/2
        fm = shot(s, h, mid, edges)
        assert np.isfinite(fm).all()
        take_lo, take_hi = (~found) & (fm > 0), (~found) & (fm < 0)
        root = np.where((~found) & (fm == 0), mid, root)
        found |= fm == 0
        lo, fl = np.where(take_lo, mid, lo), np.where(take_lo, fm, fl)
        hi, fh = np.where(take_hi, mid, hi), np.where(take_hi, fm, fh)
        assert np.all((fl > 0) & (fh < 0) & (lo < hi))
    x = np.where(found, root, (lo+hi)/2)
    width = float(np.max(np.where(found, 0., hi-lo)))
    residual = float(np.max(abs(shot(s, h, x, edges))))
    assert np.all((lo <= x) & (x <= hi))
    assert width < 4.024e-9 and residual < 1.e-8
    stats.update(computed_zeros=int(found.sum()), max_nonzero_bracket_width=width,
                 x_min=float(x.min()), x_max=float(x.max()), terminal_abs_h_error=residual)
    return x, edges, positions(x, edges), stats


def compare(s, h, x, edges, ref):
    # Same x on both sides. Shoot is used here only for independent validation.
    full, summary = shoot(s, h, x, True)
    axis = tuple(range(1, ref.ndim))
    err = np.max(abs(full-ref), axis=axis)
    assert err.shape == (STEPS,) and np.max(err) < 1.e-12
    # Reconstruct the two slow paths from their midpoint positions. The
    # independent shoot() final residual is recorded in summary as well.
    f, p, g, q = s, h, s, h
    slow = []
    for a, b in zip(ref, full, strict=True):
        p = RHO*p+NU*risk((f+a)*.5)
        q = RHO*q+NU*risk((g+b)*.5)
        f, g = a, b
        slow.append(float(np.max(abs(p-q))))
    tail = float(np.max(abs((q-R0)-shot(s, h, x, edges))))
    assert max(slow) < 1.e-12 and tail < 1.e-12
    return dict(plans=s.size, compared_positions=s.size*STEPS,
                max_fast=float(err.max()), max_slow_reconstructed=max(slow),
                max_tail_formula_difference=tail, max_fast_by_step=err.tolist(),
                max_slow_reconstructed_by_step=slow, full=summary)


def run():
    points = starts()
    signs = np.vstack((np.zeros((1, 2)), CORNER))
    s = points[:, 0]+1.e-6*signs[:, 0, None]
    h = points[:, 1]+1.e-5*signs[:, 1, None]
    x, edges, ref, stats = plan(s, h)
    comparison = compare(s, h, x, edges, ref)
    clean = replay(points, ref[:, :1], signs[:1])
    perturbed = ref[:, 1:]
    fixed = merge([replay(points, perturbed, CORNER, persistent=sign)
                   for sign in SIGNS])
    random = replay(points, perturbed, CORNER, rng=np.random.default_rng(SEED))
    assert s.size == 20330 and comparison["compared_positions"] == 1362110
    assert [r["trajectories"] for r in (clean, fixed, random)] == [4066, 520448, 16264]
    assert all(r["outside"] == 0 for r in (clean, fixed, random))
    return dict(starts=len(points), steps=STEPS, interval=[LO, HI], entering=T,
                bisections=BISECTIONS, nominal_implicit_steps_per_plan=2*T,
                seed=SEED, plan=stats, same_target=comparison,
                clean=clean, persistent=fixed, random=random)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to enable checks")
    result = run()
    path = Path(__file__).with_suffix(".json")
    if "--write" in sys.argv:
        path.write_text(json.dumps(result, indent=2)+"\n")
    else:
        verify(result, json.loads(path.read_text()))
    print(json.dumps(result, sort_keys=True))
