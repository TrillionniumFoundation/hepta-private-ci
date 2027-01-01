"""One deterministic group-constrained readout step and a separate local check.

No data loading, model I/O, activation or evaluation policy. Callers must bind
the exact groups, inputs, parent, FP32 readout and native scorer independently.
A refusal or any exception means the caller must keep the original model.
"""
from decimal import Context, Decimal, ROUND_CEILING, ROUND_FLOOR

import numpy as np


class NoStep(ValueError):
    """No proposal certified by this sufficient construction."""


def _need(test, reason):
    if not test:
        raise NoStep(reason)


def _real(data):
    a = np.asarray(data)
    _need(a.dtype.kind == "f" and a.dtype.itemsize <= 8 and np.isfinite(a).all(), "finite floats")
    return a


def _check(scores, labels, groups, count):
    z = _real(scores)
    y = np.asarray(labels)
    g = np.asarray(groups)
    _need(z.ndim == 2 and z.shape[1] >= 2 and len(z) > 0, "score matrix")
    _need(y.shape == g.shape == (len(z),), "rows")
    _need(y.dtype.kind in "iu" and 0 <= y.min() <= y.max() < z.shape[1], "class domain")
    _need(type(count) is int and 1 <= count <= len(z), "group count")
    _need(g.dtype.kind in "iu" and np.array_equal(np.unique(g), np.arange(count)), "missing group")
    return z, y, g


def propose(features, scores, labels, groups, count):
    """Return a float64 update including the intercept row. Do not deploy it."""
    z, y, g = _check(scores, labels, groups, count)
    h = _real(features)
    _need(h.ndim == 2 and len(h) == len(z) and h.shape[1] > 0, "feature matrix")
    x = np.column_stack((h.astype(np.float64), np.ones(len(z))))
    logits = z.astype(np.float64)
    with np.errstate(over="raise", divide="raise", invalid="raise", under="ignore"):
        r = np.exp(logits - logits.max(axis=1, keepdims=True))
        r /= r.sum(axis=1, keepdims=True)
        r[np.arange(len(r)), y] -= 1.0
        grad = np.stack([x[g == j].T @ r[g == j] for j in range(count)])
        chol = np.linalg.cholesky(np.eye(x.shape[1]) + 0.5 * (x.T @ x))
        u = np.stack([np.linalg.solve(chol, matrix).ravel() for matrix in grad])
        norms = np.linalg.norm(u, axis=1)
        _need(np.isfinite(norms).all() and norms.min() > 0, "zero or undefined gradient")
        c = u / norms[:, None]
        _need(np.linalg.matrix_rank(c) == count, "dependent normalized gradients")
        v0 = -u.sum(axis=0)
        q = np.minimum(c @ v0, -norms)
        v = v0 + c.T @ np.linalg.solve(c @ c.T, q - c @ v0)
        residual = float(np.max(np.abs(c @ v - q)))
        _need(residual <= 1e-9 * max(1.0, float(np.max(np.abs(q)))), "projection")
        direction = np.linalg.solve(chol.T, v.reshape(grad.shape[1:]))
        slopes = (grad * direction).sum(axis=(1, 2))
        shifts = x @ direction
        squared = np.array([np.square(shifts[g == j]).sum() for j in range(count)])
        _need(np.all(slopes < 0) and np.all(squared > 0), "common descent")
        base = float(-slopes.sum() / np.dot(v, v))
        alpha = min(base, float(np.min(-2.0 * slopes / squared)))
        bounds = alpha * slopes + alpha**2 * squared / 4.0
        update = alpha * direction
        _need(np.isfinite(update).all() and np.isfinite(bounds).all()
              and alpha > 0 and np.all(bounds < 0), "nominal descent")
        return update, dict(alpha=alpha, global_minimizer=base,
                            projection_error=residual, slopes=slopes.tolist(),
                            nominal_bounds=bounds.tolist(), group_count=count)


def _probability_and_loss(row, target, exact, low, high):
    v = [Decimal.from_float(float(x)) for x in row]
    top = max(v)
    shift = [exact.subtract(x, top) for x in v]
    # Decimal exp/ln use correctly rounded nearest values. Widen one adjacent
    # representable number on either side, even if the argument is exact.
    w = [low.exp(x) for x in shift]
    wl = [max(Decimal(0), low.next_minus(a)) for a in w]
    wu = [high.next_plus(a) for a in w]
    sl, su = Decimal(0), Decimal(0)
    for a, b in zip(wl, wu):
        sl = low.add(sl, a)
        su = high.add(su, b)
    _need(sl > 0 and su.is_finite(), "normalizer")
    pl = [low.divide(a, su) for a in wl]
    pu = [high.divide(a, sl) for a in wu]
    loss_lo = low.subtract(low.next_minus(low.ln(sl)), shift[target])
    loss_hi = high.subtract(high.next_plus(high.ln(su)), shift[target])
    return v, pl, pu, loss_lo, loss_hi


def certify(before, after, labels, groups, count, parent_weights, new_weights):
    """Outward decimal bounds for actual FP32 logits and readout changes.

    The caller supplies both weight matrices in (features+1, classes) order
    and both scorer outputs in matching sample order. Group IDs are contiguous.
    The result checks only the supplied rows and has no external effect.
    """
    z, y, g = _check(before, labels, groups, count)
    b, a, p = map(_real, (after, parent_weights, new_weights))
    _need(all(t.dtype.itemsize == 4 for t in (z, b, a, p)), "require binary32")
    _need(b.shape == z.shape and a.ndim == 2 and p.shape == a.shape
          and a.shape[0] >= 2 and a.shape[1] == z.shape[1], "matrix extent")
    # The exact difference of two finite binary32 values needs fewer than
    # 200 decimal significant digits, including the subnormal endpoints.
    ex = Context(prec=210)
    lo = Context(prec=60, rounding=ROUND_FLOOR)
    hi = Context(prec=60, rounding=ROUND_CEILING)
    zero = Decimal(0)
    earlier, later, bounds = ([zero] * count for _ in range(3))
    for left, right, target, group in zip(z, b, y, g):
        values, pl, pu, loss0, _ = _probability_and_loss(left, target, ex, lo, hi)
        newer, _, _, _, loss1 = _probability_and_loss(right, target, ex, lo, hi)
        d = [ex.subtract(x, old) for x, old in zip(newer, values)]
        bound = hi.minus(d[target])
        for delta, small, large in zip(d, pl, pu):
            prob = large if delta >= 0 else small
            bound = hi.add(bound, hi.multiply(prob, delta))
            bound = hi.add(bound, hi.divide(hi.multiply(delta, delta), Decimal(4)))
        earlier[group] = lo.add(earlier[group], loss0)
        later[group] = hi.add(later[group], loss1)
        bounds[group] = hi.add(bounds[group], bound)
    change = [hi.subtract(x, y0) for x, y0 in zip(later, earlier)]
    penalty = zero
    for x, x0 in zip(p.flat, a.flat):
        step = ex.subtract(Decimal.from_float(float(x)), Decimal.from_float(float(x0)))
        penalty = hi.add(penalty, hi.divide(hi.multiply(step, step), Decimal(2)))
    total = penalty
    for value in change:
        total = hi.add(total, value)
    passed = max(bounds) < 0 and max(change) < 0 and total < 0 and penalty > 0
    return dict(passed=passed, groups=count, before_lower=list(map(str, earlier)),
                after_upper=list(map(str, later)), convex_upper=list(map(str, bounds)),
                direct_delta_upper=list(map(str, change)), penalty_upper=str(penalty),
                penalized_total_delta_upper=str(total))
