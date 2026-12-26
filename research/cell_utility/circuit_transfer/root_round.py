"""Certify the complete rounded head from integer observations at a trusted root."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve

from laplace import D, Local, MU, PAIRS, require

GRID = 1 << 72
SCALE = GRID >> 24
MASK = (1 << 27)-1
INTEGER = np.frompyfunc(int, 1, 1)


def normal(data, graph, weight):
    owners = sorted(data)
    require(owners and set(owners) <= set(range(4)) and 0 <= graph <= 63
            and (weight in MU if graph else weight == 0), "normal dimensions")
    d = D*len(owners)
    a, values = np.zeros((d, d), np.int64), []
    cols = {i: np.arange(j*D, (j+1)*D) for j, i in enumerate(owners)}
    for i in owners:
        g, b = data[i]
        Local.from_raw((g, b))
        require((g <= 65535).all() and (b <= 65535).all(), "uint16 data")
        a[np.ix_(cols[i], cols[i])] = g
        a[cols[i], cols[i]] += 4
        values.append(b)
    for k, (i, j) in enumerate(PAIRS):
        if not graph & (1 << k):
            continue
        require((i in cols) == (j in cols), "missing linked owner")
        if i in cols:
            for u, v in ((i, j), (j, i)):
                a[cols[u], cols[u]] += weight
                a[cols[u], cols[v]] -= weight
    return a, np.vstack(values)


def exact_residual(a, v, b):
    """Split the 76-bit numerators into three base-2^27 limbs with signed high limb."""
    require(a.dtype == b.dtype == np.int64 and a.shape == (len(b), len(b))
            and v.dtype == object and v.shape == b.shape and len(b) <= 4*D
            and abs(v).max() <= 8*GRID and ((a >= -256) & (a < 67000)).all(), "residual domain")
    hi = (v >> 54).astype(np.int64)
    mid = ((v >> 27) & MASK).astype(np.int64)
    low = (v & MASK).astype(np.int64)
    # Every signed dot product is bounded by 260*67000*2^27 < 2^63.
    w = (a@hi).astype(object)
    w = (w << 27)+(a@mid).astype(object)
    return (w << 27)+(a@low).astype(object)-b.astype(object)*GRID


def round_witness(v, residual):
    base = v >> 48
    rem = v-(base << 48)
    up = (rem > SCALE//2) | ((rem == SCALE//2) & ((base & 1) != 0))
    q = (base+up.astype(object)).astype(np.int64)
    twice = SCALE-2*abs(v-q.astype(object)*SCALE)
    r2 = np.sum(residual**2, axis=0)
    certified = (2*twice)**2 > r2[None, :]
    return q, int(certified.size-certified.sum()), int(max(r2)), int(twice.min())


def solve_root(data, graph, weight):
    a, b = normal(data, graph, weight)
    factor = cho_factor(a.astype(float))
    candidate = cho_solve(factor, b.astype(float))
    require(np.isfinite(candidate).all() and np.abs(candidate).max() <= 8, "finite")
    z = INTEGER(np.rint(np.ldexp(candidate, 72)))
    r = exact_residual(a, z, b)
    initial = round_witness(z, r)
    v = z-INTEGER(np.rint(cho_solve(factor, r.astype(float))))
    exact = exact_residual(a, v, b)
    q, missing, maximum, nearest = round_witness(v, exact)
    require(np.abs(q).max() <= 8*(1 << 24), "output range")
    models = dict(zip(sorted(data), np.split(q, len(data)), strict=True))
    return models, dict(before=initial[1], missing=missing, max_squared=str(maximum),
                        nearest_twice=str(nearest), entries=q.size)
