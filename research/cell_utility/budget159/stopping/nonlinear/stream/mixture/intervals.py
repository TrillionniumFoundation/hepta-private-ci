"""Score events live on an exact rational line, including isolated tie points."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256

import numpy as np


def window(a,b,y):
    # For each competing class intersect the half-line making y win this comparison.
    lo, hi = F(0), F(1)
    left, right = True, True
    for i, (p,q) in enumerate(zip(a,b,strict=True)):
        if i==y:
            continue
        u = int(a[y])-int(p)
        v = int(b[y])-int(q)
        inclusive = y<i
        if min(u,v)>0 or (min(u,v)==0 and inclusive):
            continue
        if max(u,v)<0 or (max(u,v)==0 and not inclusive):
            return None
        boundary = F(-u,v-u)
        if v>u:
            if boundary>lo:
                lo, left = boundary, inclusive
            elif boundary==lo:
                left &= inclusive
        else:
            if boundary<hi:
                hi, right = boundary, inclusive
            elif boundary==hi:
                right &= inclusive
        if hi<lo or (lo==hi and not (left and right)):
            return None
    return lo, left, hi, right


def predict(a,b,t):
    n, d = t.numerator, t.denominator
    if not 0<=n<=d:
        raise ValueError("mixture out of range")
    cap = max(int(abs(a).max()),int(abs(b).max()))
    if d*cap < 1<<62:
        return (a*(d-n)+b*n).argmax(axis=1)
    # Midpoints of two large-denominator events need arbitrary precision.
    return (a.astype(object)*(d-n)+b.astype(object)*n).argmax(axis=1)


def cells(points):
    last = None
    for value in sorted(set(points) | {F(0), F(1)}):
        if last is not None:
            yield last, value, (last+value)/2
        yield value, value, value
        last = value


def sweep(a,b,y,teachers,groups):
    """Return exact per-source task macro gains at every event and open interval."""
    if a.dtype != np.int64 or b.dtype != np.int64 or max(abs(a).max(),abs(b).max())>8*(1<<24):
        raise ValueError("invalid Q24 scores")
    counts = Counter(zip(teachers,groups,strict=True))
    tasks = Counter(t for t,g in counts)
    size = len(tasks)
    if set(tasks) != set(range(size)):
        raise ValueError("incomplete sources")
    events = defaultdict(list)
    for j,(u,v,label,t,g) in enumerate(zip(a,b,y,teachers,groups,strict=True)):
        interval = window(u,v,int(label))
        if interval is None:
            continue
        start, left, end, right = interval
        mass = F(1,counts[t,g]*tasks[t])
        events[start].append((int(not left),int(t),mass,j,True))
        events[end].append((int(right),int(t),-mass,j,False))
    results = {}
    running = [F(0)]*size
    mask = np.zeros(len(y),bool)
    proof = sha256()

    def apply(x, side):
        for k,t,change,j,state in events[x]:
            if k==side:
                running[t] += change
                mask[j] = state

    for lo, hi, t in cells(events):
        if lo==hi:
            apply(lo,0)
            probe = t
        else:
            # A mediant has smaller operands. Only the hit mask must be constant here.
            probe = F(lo.numerator+hi.numerator,lo.denominator+hi.denominator)
        direct = predict(a,b,probe) == y
        if not np.array_equal(mask,direct):
            raise ArithmeticError("independent action hit mask")
        proof.update(str(probe).encode()+b"\0"+np.packbits(mask).tobytes())
        if t==0:
            base = tuple(running)
        results[(lo,hi)] = tuple(v-z for v,z in zip(running,base))
        if lo==hi:
            apply(lo,1)
    if any(running) or mask.any():
        raise ArithmeticError("unclosed interval")
    return results, proof.hexdigest()


def allowed(r, mode):
    c,g,m = r[:3]
    if mode=="dev":
        return c>=0 and g>=0 and m>0
    if mode not in ("held","strict"):
        raise ValueError("criterion")
    return (c+g>=0 if mode=="held" else min(c,g)>=0) and m>0 and r[3]>=0


def summarize(grid, mode):
    good = [(lo,hi) for (lo,hi),v in grid.items() if allowed(v,mode)]
    return {"any":bool(good), "endpoints":sum(lo==hi for lo,hi in good),
            "open":sum(lo<hi for lo,hi in good), "width":str(sum((hi-lo for lo,hi in good), F()))}


def choose(grid):
    feasible = []
    for (lo,hi), v in grid.items():
        if allowed(v,"dev"):
            t = (lo+hi)/2
            feasible.append((min(v), v[2], v[0]+v[1], -t))
    return -max(feasible)[-1] if feasible else F(0)


def at(grid,t):
    if (t,t) in grid:
        return grid[t,t]
    return next(v for (lo,hi),v in grid.items() if lo<t<hi)


def intersection(dev, held):
    """Process the sorted union with one cursor per grid."""
    def points(grid):
        return {lo for lo,hi in grid if lo==hi}
    def cursor(grid):
        it = iter(grid.items())
        (lo,hi), score = next(it)
        while True:
            t = yield
            while hi<t or (hi==t and lo<hi):
                (lo,hi), score = next(it)
            yield score
    ca, cb = cursor(dev), cursor(held)
    out = {}
    for lo,hi,t in cells(points(dev)|points(held)):
        next(ca)
        next(cb)
        a,b = ca.send(t), cb.send(t)
        if allowed(a,"dev") and allowed(b,"held"):
            out[lo,hi] = b
    return summarize(out,"held")
