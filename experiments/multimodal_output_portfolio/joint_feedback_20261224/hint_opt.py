"""Solve a policy for every message cell, then optimize the common delivery code."""
import math
import numpy as np

from clock_opt import BASE
from av_opt import ETA
from dates_opt import FEES
from resource_opt import require

FULL = 15


def bits(mask):
    require(isinstance(mask, int) and 0 <= mask <= FULL, "clock subset")
    return (mask & (1 << np.arange(4))) > 0


def partitions(mask=FULL):
    if not mask:
        yield ()
        return
    first = mask & -mask
    side = mask
    while side:
        if side & first:
            for part in partitions(mask ^ side):
                yield tuple(sorted((side, *part)))
        side = (side-1) & mask


def interval(part):
    return all(np.ptp(np.flatnonzero(bits(m)))+1 == int(m).bit_count() for m in part)


def book(rows):
    # A clock code is common to both subpopulations, controls depend on the support flag.
    records = []
    for partition in sorted(partitions()):
        items = [model[str(m)] for m in partition for model in rows.values()]
        records.append(dict(masks=list(partition), count=len(partition), ordered=interval(partition),
                            low=min(r["low"] for r in items), high=min(r["high"] for r in items)))
    require(len(records) == 15 and sum(r["ordered"] for r in records) == 8, "set partitions")
    return records


def choose(entries, ordered):
    allowed = [r for r in entries if not ordered or r["ordered"]]
    feasible = [r for r in allowed if r["low"] >= 0.]
    require(feasible, "date oracle")
    messages = min(r["count"] for r in feasible)
    possible = min(r["count"] for r in allowed if r["high"] >= 0.)
    shortlist = [r for r in allowed if r["count"] == messages]
    best = min(shortlist, key=lambda r: (-r["low"], r["masks"]))
    alternatives = [r["high"] for r in shortlist if r != best]
    return dict(selected=best["masks"], messages=messages, possible=possible,
                width=math.ceil(math.log2(messages)), low=best["low"],
                high=max(r["high"] for r in shortlist), next_bound=max(alternatives, default=None))


def paired(parts, values, target):
    """Exact interval of independent binary label error rates preserving dominance."""
    require(len(parts) == 2 and sum(parts) == 15 and parts[0] & parts[1] == 0, "partition")
    u, v = (np.exp(-ETA*np.array(values[str(m)]["ce"])) for m in parts)
    correct = np.where(bits(parts[0]), u, v)
    wrong = np.where(bits(parts[0]), v, u)
    slope = wrong-correct
    value = np.exp(-ETA*np.asarray(target))-correct
    lo, hi = 0., 1.
    for a, b in zip(slope, value, strict=True):
        if a > 0.:
            hi = min(hi, float(b/a))
        elif a < 0.:
            lo = max(lo, float(b/a))
        elif b < 0.:
            return None
    return [lo, hi] if lo <= hi else None


def lower_bound(q):
    # Every feasible prefix output lies in the simplex hull of the five vertices.
    vertices = np.column_stack([np.vstack([np.eye(4), np.zeros(4)]), np.ones(5)])
    worst = np.einsum("vi,nmij,vj->nmv", vertices, q, vertices).max()
    return 1.-worst-(FEES[-1]+15./16.)/256.


def embed(source, target, action):
    x = np.zeros(target.d)
    # For precommitted feedback all later indices include the first bit.
    for t in range(4):
        for h in range(2**(t+1)):
            j = (1 << (t+1))-2+h
            if source.mode == "single":
                k = t
            elif source.mode == "preset":
                k = 2*t+(h >> t)
            else:
                require(source.mode == "wait", "reference mode")
                k = j
            x[4*j:4*j+4] = action[4*k:4*k+4]
    require((target.A @ x <= target.B+1.e-11).all() and (x <= target.upper).all()
            and np.array_equal(target.increments(x), source.increments(action)), "containment")
    return x
