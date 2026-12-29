"""A single offline grouped readout trial with a local score envelope.

No model loading, persistent state, data selection or activation. A caller must
verify inputs, the actual scorer and all other admission criteria independently.
A numerical refusal or failed check means retain the parent.
"""
from decimal import Context, Decimal, ROUND_CEILING, ROUND_FLOOR

import numpy as np


class NoTrial(ValueError):
    """The fixed construction did not yield an admissible nominal direction."""


def need(condition, message):
    if not condition:
        raise NoTrial(message)


def inputs(scores, labels, groups, count):
    raw = np.asarray(scores)
    y, g = np.asarray(labels), np.asarray(groups)
    need(raw.ndim == 2 and raw.shape[1] > 1 and raw.dtype == np.float32, "FP32 scores")
    need(np.isfinite(raw).all() and len(raw) > 0, "finite scores")
    need(y.shape == g.shape == (len(raw),), "row count")
    need(y.dtype.kind in "iu" and 0 <= y.min() and y.max() < raw.shape[1], "labels")
    need(type(count) is int and 0 < count <= len(raw) and g.dtype.kind in "iu"
         and np.array_equal(np.unique(g), np.arange(count)), "group support")
    return raw, y, g


def _forms(features, scores, labels, groups, count):
    z, y, g = inputs(scores, labels, groups, count)
    h = np.asarray(features)
    need(h.ndim == 2 and h.shape[1] > 0 and len(h) == len(z)
         and h.dtype == np.float32 and np.isfinite(h).all(), "FP32 features")
    x = np.column_stack((h.astype(np.float64), np.ones(len(z))))
    z = z.astype(np.float64)
    r = np.exp(z - z.max(axis=1, keepdims=True))
    r /= r.sum(axis=1, keepdims=True)
    r[np.arange(len(y)), y] -= 1
    masks = [g == i for i in range(count)] + [np.ones(len(g), dtype=bool)]
    energy = np.array([np.square(r[m]).sum() for m in masks])
    need(energy.min() > 0 and np.isfinite(energy).all(), "nonpositive energy")
    a = np.array([x[m].T @ r[m] for m in masks])
    b = np.array([(x[m].T @ x[m]) / 2 for m in masks])
    b[-1] += np.eye(x.shape[1])
    return a / energy[:, None, None], b / energy[:, None, None], energy


def _dual(w, a, b):
    matrix = np.einsum("n,nij->ij", w, b)
    gradient = np.einsum("n,nij->ij", w, a)
    d = np.linalg.solve(matrix, -gradient)
    costs = ((a + 0.5 * (b @ d)) * d).sum(axis=(1, 2))
    return float(w @ costs), costs, d, matrix


def _barrier(a, b):
    n = len(a)
    w = np.full(n, 1.0 / n)
    trace = []
    for exponent in range(2, 8):
        tau = 10.0 ** -exponent
        moves, searches = 0, 0
        for _ in range(12):
            f, c, d, mat = _dual(w, a, b)
            v = a + b @ d
            shaped = np.moveaxis(v, 1, 0)
            inv = np.linalg.solve(mat, shaped.reshape(len(mat), -1)).reshape(shaped.shape)
            hessian = v.reshape(n, -1) @ np.moveaxis(inv, 0, 1).reshape(n, -1).T
            hessian += np.diag(tau / np.square(w))
            grad = c + tau / w
            z, u = np.linalg.solve(hessian, np.column_stack((grad, np.ones(n)))).T
            p = z - u * (z.sum() / u.sum())
            ascent = float(grad @ p)
            if ascent <= 1e-14 or np.max(np.abs(p)) <= 1e-14:
                break
            need(np.any(p < 0), "simplex direction")
            rate = min(1.0, 0.99 * float(np.min(-w[p < 0] / p[p < 0])))
            old = f + tau * np.log(w).sum()
            for _ in range(20):
                searches += 1
                candidate = w + rate * p
                candidate /= candidate.sum()
                need(candidate.min() > 0, "interior weights")
                new = _dual(candidate, a, b)[0] + tau * np.log(candidate).sum()
                if new >= old + 1e-4 * rate * ascent:
                    w = candidate
                    moves += 1
                    break
                rate /= 2
            else:
                break
        trace.append(dict(exponent=exponent, moves=moves, searches=searches))
    f, c, d, _ = _dual(w, a, b)
    return d, f, c, trace


def _line(a, b, d):
    slope = (a * d).sum(axis=(1, 2))
    curvature = ((b @ d) * d).sum(axis=(1, 2)) / 2
    need(np.all(curvature > 0) and np.all(slope < 0), "no strict descent")
    points = [0.0, 1.0]
    points.extend((-slope / (2 * curvature)).tolist())
    for i in range(len(a)):
        for j in range(i):
            if curvature[i] != curvature[j]:
                cross = float((slope[j] - slope[i]) / (curvature[i] - curvature[j]))
                if cross >= 0 and np.isfinite(cross):
                    points.append(cross)

    def score(t):
        return float(np.max(t * (slope + t * curvature))), abs(t - 1), t

    alpha = min(points, key=score)
    return alpha, len(points), alpha * (slope + alpha * curvature)


def propose(features, scores, labels, groups, count):
    """Return one binary64 increment for the rows of weights plus final bias."""
    with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
        a, b, energy = _forms(features, scores, labels, groups, count)
        d, dual, _, trace = _barrier(a, b)
        alpha, candidates, relative = _line(a, b, d)
        upper = float(relative.max())
        gap = upper - dual
        step = alpha * d
        need(upper < 0 and np.isfinite(step).all() and -1e-9 <= gap <= 1e-4, "optimizer")
        return step, dict(trace=trace, dual=dual, nominal_max=upper, estimated_gap=gap,
                          step_multiplier=alpha, analytic_points=candidates,
                          raw_bounds=(energy * relative).tolist(), energy=energy.tolist())


def classify_change(parent, child):
    """Separate byte equality, signed-zero-only changes and real FP32 changes."""
    x, z = np.asarray(parent), np.asarray(child)
    need(x.shape == z.shape and x.ndim == 2 and x.size > 0 and x.dtype == z.dtype == np.float32
         and np.isfinite(x).all() and np.isfinite(z).all(), "FP32 matrices")
    if x.tobytes() == z.tobytes():
        return "unchanged_bytes"
    if np.array_equal(x, z):
        return "unchanged_values"
    return "changed_values"


def _rows(old, new, y, g, count):
    # Fixed parent and rectangular uncertainty in the candidate's output.
    ex = Context(prec=210)
    lo = Context(prec=60, rounding=ROUND_FLOOR)
    hi = Context(prec=60, rounding=ROUND_CEILING)
    zero, two, four = Decimal(0), Decimal(2), Decimal(4)
    base, slack = [zero] * count, [zero] * count
    lower = np.nextafter(new, np.float32(-np.inf))
    upper = np.nextafter(new, np.float32(np.inf))
    need(np.isfinite(lower).all() and np.isfinite(upper).all(), "unbounded neighbors")

    def num(v):
        return Decimal.from_float(float(v))

    for i in range(len(y)):
        values = list(map(num, old[i]))
        top = max(values)
        w = [lo.exp(ex.subtract(z, top)) for z in values]
        wl = [max(zero, lo.next_minus(x)) for x in w]
        wu = [hi.next_plus(x) for x in w]
        sl, su = zero, zero
        for l, u in zip(wl, wu):
            sl, su = lo.add(sl, l), hi.add(su, u)
        need(sl > 0, "normalizer")
        j = int(g[i])
        for k, z in enumerate(values):
            center = num(new[i, k])
            d = ex.subtract(center, z)
            eps = max(ex.subtract(num(upper[i, k]), center),
                      ex.subtract(center, num(lower[i, k])))
            hot = Decimal(int(k == int(y[i])))
            rl = lo.subtract(lo.divide(wl[k], su), hot)
            ru = hi.subtract(hi.divide(wu[k], sl), hot)
            term = hi.multiply(ru if d >= 0 else rl, d)
            base[j] = hi.add(base[j], hi.add(term, hi.divide(hi.multiply(d, d), four)))
            low = lo.add(rl, lo.divide(d, two))
            high = hi.add(ru, hi.divide(d, two))
            magnitude = max(low.copy_abs(), high.copy_abs())
            add = hi.add(hi.multiply(magnitude, eps), hi.divide(hi.multiply(eps, eps), four))
            slack[j] = hi.add(slack[j], add)
    return base, slack


def envelope(before, after, labels, groups, count, parent, child):
    """Check a one-neighbor FP32 score box. Requires separate native checks."""
    old, y, g = inputs(before, labels, groups, count)
    new, _, _ = inputs(after, labels, groups, count)
    need(new.shape == old.shape, "same score shape")
    need(classify_change(parent, child) == "changed_values", "no parameter change")
    x, z = np.asarray(parent), np.asarray(child)
    need(x.shape[1] == old.shape[1] and x.shape[0] >= 2, "readout shape")
    with np.errstate(over="ignore", under="ignore"):
        base, slack = _rows(old, new, y, g, count)
    hi = Context(prec=60, rounding=ROUND_CEILING)
    ex = Context(prec=210)
    penalty = Decimal(0)
    for a, b in zip(x.flat, z.flat):
        d = ex.subtract(Decimal.from_float(float(a)), Decimal.from_float(float(b)))
        penalty = hi.add(penalty, hi.divide(hi.multiply(d, d), Decimal(2)))
    bounds = [hi.add(v, e) for v, e in zip(base, slack)]
    total = penalty
    for bound in bounds:
        total = hi.add(total, bound)
    return dict(passed=max(bounds) < 0 and total < 0, nominal_upper=list(map(str, base)),
                neighbor_cost=list(map(str, slack)), neighbor_upper=list(map(str, bounds)),
                penalty_upper=str(penalty), net_upper=str(total))
