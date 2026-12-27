"""Affine envelopes for general positive risk schedules, including declines along a path."""
import numpy as np
from av_opt import ETA
from exit_tree import POLICY
from nested_game import BLOCK, WIDTHS, Tree, coefficients, mixture
from resource_opt import require


def moments_bounds(tree):
    """Per-history joint transport extrema with one global residual allowance per side and date."""
    law = tree.law
    def bound(sign):
        result = []
        for t, n in enumerate(WIDTHS):
            c = sign*tree.at[:, t]
            r, prob = law.maximize(c)
            value = np.bincount(tree.path[:, t], law.w[law.parent]*prob*c, minlength=n)
            result.append((value+r["gap"]+1.e-13)/tree.weight[t])
        return np.concatenate(result)
    a, b = -bound(-1.), bound(1.)
    z = tree.moments(law.means)
    require((a > 0.).all() and (a <= z+1.e-11).all() and (z <= b+1.e-11).all(), "positive rectangle")
    return a, b


def power(r, x, lower, upper, side):
    """Value and slope of the chosen bounding line, evaluated at x."""
    tangent = x**r
    slope = r*tangent/x
    if side == 0:
        return tangent, slope
    require(side in (-1, 1) and lower.min() > 0 and np.all(upper >= lower), "interval")
    # Widen the interval slightly to keep the divided difference stable on point intervals.
    lo = lower*(1.-1.e-12)
    hi = upper*(1.+1.e-12)
    chord = lo**r*np.expm1(r*np.log1p((hi-lo)/lo))/(hi-lo)
    use = r > 1. if side == 1 else r < 1.
    return np.where(use, lo**r+chord*(x-lo), tangent), np.where(use, chord, slope)


def combine(tree, rate, box, x, ids, side=0):
    """True values or global affine planes [bias, slopes] for the indicated root policies."""
    a, b = box
    require(x.shape == (30,) and (x >= a-1.e-9).all() and (x <= b+1.e-9).all(), "expansion point")
    lows, highs, val, intercept = 0., 0., 0., 0.
    hooks = [None]*4
    for t in reversed(range(4)):
        prob = tree.stop[t][ids]
        w = tree.chance[t]
        parent = np.array([ETA]) if t == 0 else rate[t-1]
        r = np.repeat(parent, 2)/rate[t]
        require(r.min() > 0 and np.isfinite(r).all(), "positive risk")
        here = prob*x[BLOCK[t]]+(1.-prob)*val
        low = prob*a[BLOCK[t]]+(1.-prob)*lows
        high = prob*b[BLOCK[t]]+(1.-prob)*highs
        y, g = power(r, here, low, high, side)
        hooks[t] = g*w
        def pool(z):
            return (z*w).reshape(len(ids), -1, 2).sum(2)
        lows, highs, val = pool(low**r), pool(high**r), pool(here**r)
        intercept = pool(y-g*here+g*(1.-prob)*intercept)
    if side == 0:
        return val[:, 0]
    adj = np.ones_like(val)
    gradients = []
    for t in range(4):
        a1 = np.repeat(adj, 2, 1)*hooks[t]
        gradients.append(a1*tree.stop[t][ids])
        adj = a1*(1.-tree.stop[t][ids])
    planes = np.column_stack([intercept, *gradients])
    require((((planes[:, 0]+planes[:, 1:] @ x)-val[:, 0])*side >= -1.e-11).all() and
            planes[:, 1:].min() >= 0., "envelope at origin")
    return planes


class Band:
    def __init__(self, law, history, runs, fee, rate):
        power_by_row = np.column_stack([rate[t][history[law.parent, t]]/ETA for t in range(4)])
        extra = np.exp(np.arange(4)*ETA*fee/256.)
        at = np.mean([(z*extra)**power_by_row for z in runs], 0)
        self.tree = Tree(law, history, at, coefficients(False))
        self.origin = self.tree.moments(law.means)
        self.rate = rate
        self.box = moments_bounds(self.tree)

    def evaluate(self, x, pi, side=0):
        ids = np.flatnonzero(pi)
        return pi[ids] @ combine(self.tree, self.rate, self.box, x, ids, side)

    def ratio(self, pi, ref, steps=6):
        def calc(y):
            return float(self.evaluate(y, pi)/self.evaluate(y, ref))
        x = self.origin
        lower = calc(x)
        upper = np.inf
        trace = []
        for _ in range(steps):
            a = self.evaluate(x, pi, 1)
            b = self.evaluate(x, ref, -1)
            floor = float(b[0]+b[1:] @ self.box[0])
            require(floor > 0., "affine denominator")
            g = a-lower*b
            y, row = self.tree.price(g[1:])
            cap = lower+max(0., float(g[0]+row["upper"]))/floor
            upper = min(upper, cap)
            trial = calc(y)
            last = lower
            lower = max(lower, trial)
            require(upper >= lower-1.e-10, "quotient")
            trace.append([lower, upper, trial, row["gap"], row["error"]])
            if upper-lower < 1.e-10 or len(trace) > 1 and lower-last < 1.e-11:
                break
            x = y
        return dict(value=lower, upper=upper, gap=max(0., upper-lower), trace=trace)

    def compare(self, a, b):
        pi, ref = mixture(a), mixture(b)
        if np.array_equal(pi, ref):
            return dict(lower=0., upper=0., independent=0., exact_tie=True)
        ab, ba = self.ratio(pi, ref), self.ratio(ref, pi)
        lower, upper = -float(np.log(ab["upper"]))/ETA, float(np.log(ba["upper"]))/ETA
        mid = float(np.log(self.evaluate(self.origin, ref)/self.evaluate(self.origin, pi)))/ETA
        require(lower-1.e-10 <= mid <= upper+1.e-10, "paired interval")
        return dict(lower=lower, upper=upper, independent=mid, exact_tie=False, ab=ab, ba=ba)
