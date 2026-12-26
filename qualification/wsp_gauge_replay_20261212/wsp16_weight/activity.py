"""Single-row monotone corrections with parameter-only scale and box bounds."""
import numpy as np
from radius import bounded
from edit import geometry


def pooled(A, b, W):
    """One equal vote per nonzero canonical hidden direction.

    Return raw row coefficients, a nominal scale and rigorous upper bound for
    the pooled nonnegative hidden response anywhere in the unit input box.
    """
    A, b, W = [np.asarray(x, dtype=float) for x in (A, b, W)]
    live = np.flatnonzero((b + np.maximum(A, 0.).sum(1) > 0.) & (np.linalg.norm(A, axis=1) > 0.))
    if not len(live):
        return None
    vectors = np.column_stack((A[live], b[live]))
    norms = np.linalg.norm(vectors, axis=1)
    unit = vectors / norms[:, None]
    _, first, group, count = np.unique(unit.round(12), axis=0, return_index=True,
                                        return_inverse=True, return_counts=True)
    group = group.ravel()
    V = np.zeros((len(first), len(W)))
    np.add.at(V, group, (W - W.mean(0))[:, live].T * norms[:, None])
    size = np.linalg.norm(V, axis=1)
    usable = size > size.max() * 1.e-10
    if not usable.any():
        return None
    coeff = np.zeros(len(b))
    coeff[live] = usable[group] / (norms * count[group] * usable.sum())
    U = unit[first[usable], :-1]
    intercept = unit[first[usable], -1]
    # Midpoint of the endpoint values along the gray diagonal of the input box.
    # This is a nominated parameter scale, not a measured activation average.
    anchor = .5 * (np.maximum(intercept, 0.).mean() +
                   np.maximum(U.sum(1) + intercept, 0.).mean())
    # Secant majorant for each ReLU, then maximize the single resulting affine
    # functional jointly over x in [0,1]^d. Each retained upper bound is positive.
    low = intercept + np.minimum(U, 0.).sum(1)
    high = intercept + np.maximum(U, 0.).sum(1)
    slope = np.where(low >= 0., 1., high / (high - low))
    constant = intercept * slope - np.minimum(low, 0.) * slope
    bound = constant.mean() + np.maximum((slope[:, None] * U).mean(0), 0.).sum()
    if anchor <= 1.e-12 or bound <= 1.e-12:
        return None
    return coeff, float(anchor), float(bound)


def policies(A, b, W, c):
    """Return (row, bias delta, row delta) for the prespecified alternatives."""
    k, d, meta = bounded(A, b, W, c)
    pool = pooled(A, b, W)
    zero = np.zeros_like(b, dtype=float)
    empty = (-1, 0., zero.copy())
    names = ('strict_bias', 'activity', 'homogeneous', 'certified', 'loose_activity', 'quarter')
    if k < 0 or pool is None:
        return {name: empty for name in names}
    v, anchor, bound = pool
    H, P, _ = geometry(A, b, W, c)
    s = np.sort(H**.7 * P**.3)
    guard = meta['participation'] >= 6.95 or (s[0] < .68 and s[0] / s[1] < .84)
    main = (k, .25 * d, .75 * d * v / anchor)
    out = {'loose_activity': main, 'strict_bias': (k, d, zero),
           'activity': main, 'homogeneous': (k, 0., d * v / anchor),
           'certified': (k, .25 * d, .75 * d * v / bound), 'quarter': (k, .25 * d, zero)}
    if not guard:
        for name in names:
            if name != 'loose_activity':
                out[name] = empty
    return out


def edit(A, b, W, c, policy='activity'):
    """Return new output coefficients and biases without source mutation."""
    i, step, delta = policies(A, b, W, c)[policy]
    w, bias = np.array(W, dtype=float, copy=True), np.array(c, dtype=float, copy=True)
    if i >= 0:
        w[i] += delta
        bias[i] += step
    return w, bias
