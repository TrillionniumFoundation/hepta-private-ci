"""Enumerate open intervals and one-sided limits for a threshold decision rule."""
from math import ceil, lcm

import numpy as np

from .accounting import check


def weights(ids, seeds, by_dialogue=True):
    """Use integer weights. On these panels all weighted counts fit in 53 bits."""
    _, loc, counts = np.unique(ids, return_inverse=True, return_counts=True)
    if by_dialogue:
        scale = lcm(*np.unique(counts).tolist())
        row = scale // counts[loc]
        size = len(counts)
    else:
        scale = 1
        row = np.ones(len(ids), dtype=np.int64)
        size = len(ids)
    check(scale * seeds * size < 2**53, "integer accumulation bound")
    return np.tile(row, seeds), scale * seeds


def halfspace(a, b, width):
    """Measure and integral of the strictly positive part of a linear interpolation."""
    high, low = np.maximum(a, b), np.minimum(a, b)
    full = (low >= 0) & (high > 0)
    cross = (low < 0) & (high > 0)
    partial = width[cross] * high[cross] / (high[cross] - low[cross])
    measure = width[full].sum() + partial.sum()
    area = (width[full] * (high[full] + low[full])).sum() + (partial * high[cross]).sum()
    return float(measure), float(area / 2)


def scan(y, ref, candidate, weight, scale):
    """Every identical score crosses simultaneously. The rule is action iff score >= t."""
    n = len(y)
    all_values = np.r_[ref, candidate, 0., 1.]
    check(n > 0 and len(ref) == len(candidate) == len(weight) == n, "length")
    check(np.all((0 <= all_values) & (all_values <= 1)) and np.isin(y, [0, 1]).all(), "domain")
    points, ix = np.unique(all_values, return_inverse=True)
    lo, hi = points[:-1], points[1:]
    pos, neg = weight * y, weight * (1 - y)
    # For t in (lo, hi] only scores <= lo have turned off.
    def counts(labels):
        def cumulative(w):
            bins = np.bincount(labels, weights=w, minlength=len(points))
            return np.cumsum(bins[:-1])
        return neg.sum() - cumulative(neg), cumulative(pos)
    fp, fn = counts(ix[:n])
    cp, cn = counts(ix[n:2*n])
    def gain(t):
        return ((fp - cp)*t + (fn - cn)*(1-t)) / scale
    left, right = gain(lo), gain(hi)

    def extreme(which):
        i, j = which(left), which(right)
        # At zero all rows trigger, including zero scores. Its loss is identically zero.
        select = which([0., left[i], right[j]])
        if select == 0:
            return dict(t=0., right_limit=False, gain=0., ref_loss=0., candidate_loss=0.)
        k = i if select == 1 else j
        t = float(lo[k] if select == 1 else hi[k])
        def loss(x, z):
            return float((x[k]*t + z[k]*(1-t)) / scale)
        return dict(t=t, right_limit=bool(select == 1),
                    gain=float(left[k] if select == 1 else right[k]),
                    ref_loss=loss(fp, fn), candidate_loss=loss(cp, cn))

    worst, best = extreme(np.argmin), extreme(np.argmax)
    width = hi - lo
    helped, positive = halfspace(left, right, width)
    hurt, negative = halfspace(-left, -right, width)
    tied = float(width[(left == 0) & (right == 0)].sum())
    check(abs(helped + hurt + tied - 1) < 1e-12, "threshold coverage")
    delta = float(np.sum(weight * ((ref-y)**2 - (candidate-y)**2)) / scale)
    error = abs(2*(positive - negative) - delta)
    check(error < 1e-9, "integral")
    u = delta / 2
    return dict(intervals=len(width), worst=worst, best=best, brier_sum_gain=delta,
                helped_width=helped, hurt_width=hurt, tied_width=tied,
                positive_area=positive, negative_area=negative, identity_error=error,
                contamination_tie=u / (u - worst["gain"]) if u > 0 else 0.)


def selection(values):
    """Sharp subset utility bounds on the OBSERVED dialogue pairs only."""
    ordered = np.sort(values)
    n = len(ordered)
    lower, upper = np.cumsum(ordered), np.cumsum(ordered[::-1])
    total = float(values.sum())
    # For k = n both selections are the same, regardless of summation order.
    lower[-1] = upper[-1] = total
    short = np.flatnonzero(lower <= 1e-12)
    return dict(helped=int((values > 1e-12).sum()), hurt=int((values < -1e-12).sum()),
                neutral=int((np.abs(values) <= 1e-12).sum()), sum_gain=total,
                min_omitted_for_nonpositive=int(n - short[-1] - 1) if short.size else n,
                subset_bounds={str(k): [float(lower[k-1]), float(upper[k-1])]
                               for k in sorted({ceil(n*f) for f in (.5, .9, .95, .99, 1)})})


def fixed(y, ref, candidate, weight, scale, seeds, threshold):
    old, new = ref >= threshold, candidate >= threshold
    added, cancelled = ~old & new, old & ~new
    def loss(action):
        return np.where(action, threshold * (1-y), (1-threshold)*y)
    a, b = loss(old), loss(new)
    changes = int(np.sum(added | cancelled))
    row_gain = float((a-b).sum() / seeds)
    return dict(ref_loss=float((weight*a).sum()/scale), candidate_loss=float((weight*b).sum()/scale),
                gain=float((weight*(a-b)).sum()/scale), per_seed_added=float(added.sum()/seeds),
                per_seed_cancelled=float(cancelled.sum()/seeds), per_seed_row_gain=row_gain,
                fee_per_switch=row_gain * seeds / changes if changes else None)


def report(y, ids, ref, candidate, detail=True):
    seeds = len(ref)
    check(ref.shape == candidate.shape == (seeds, len(y)), "shapes")
    target = np.tile(y.astype(float), seeds)
    weight, scale = weights(ids, seeds)
    old, new = ref.ravel(), candidate.ravel()
    curve = scan(target, old, new, weight, scale)
    if not detail:
        return dict(brier_sum_gain=curve["brier_sum_gain"], worst=curve["worst"],
                    best=curve["best"], hurt_width=curve["hurt_width"],
                    negative_area=curve["negative_area"], identity_error=curve["identity_error"],
                    intervals=curve["intervals"], half=fixed(target, old, new, weight, scale, seeds, .5))
    _, index, counts = np.unique(ids, return_inverse=True, return_counts=True)
    def by_dialogue(d):
        return selection(np.bincount(index, weights=d.mean(axis=0)) / counts)
    return dict(dialogues=curve, steps=scan(target, old, new, *weights(ids, seeds, False)),
                brier_selection=by_dialogue((ref-y)**2 - (candidate-y)**2),
                half_selection=by_dialogue(.5*((ref >= .5) != y).astype(float)
                                           - .5*((candidate >= .5) != y).astype(float)),
                fixed={str(t): fixed(target, old, new, weight, scale, seeds, t)
                       for t in (.1, .25, .5, .75, .9)})


def policies(ref, corrected):
    # Taking only new actions or only cancellations is equivalent to max or min score.
    return dict(replace=corrected, add_only=np.maximum(ref, corrected),
                cancel_only=np.minimum(ref, corrected),
                gap=np.where(np.abs(corrected - ref) >= .1, corrected, ref))
