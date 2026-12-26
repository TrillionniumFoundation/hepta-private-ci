"""Finite joint vote laws. A single response triple is shared across policies and delivery dates."""
from itertools import product
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import block_diag

from av_opt import ETA
from resource_opt import require


def matrix(shape):
    pts = np.array(list(product(*(range(n) for n in shape))), int)
    return np.vstack([np.eye(n)[x].T for n, x in zip(shape, pts.T)])


def independent(law):
    a, b, c = law
    return a[:, None, None]*b[None, :, None]*c[None, None, :]


def repair(x, law):
    """Remove surplus without introducing new excess, then couple all three deficits."""
    a = np.asarray(x).reshape(tuple(map(len, law))).clip(0.)
    for i, marginal in enumerate(law):
        u = np.moveaxis(a, i, 0)
        mass = u.sum((1, 2))
        u *= (marginal/np.maximum(mass, marginal))[:, None, None]
    residual = [(p-np.moveaxis(a, i, 0).sum((1, 2))).clip(0.) for i, p in enumerate(law)]
    deficit = residual[0].sum()
    if deficit > 1.e-14:
        a += independent([v/v.sum() for v in residual])*deficit
    return a.ravel()


class Coupling:
    """A product of transportation polytopes, with each person's total mass fixed by the caller."""
    def __init__(self, votes, w, block=80):
        require(votes.ndim == 3 and votes.shape[1] == 3 and len(votes) == len(w)
                and np.isfinite(votes).all() and votes.min() >= 0. and (votes.sum(2) > 0).all()
                and w.min() > 0. and abs(w.sum()-1.) < 1.e-10, "marginal laws")
        self.w = w.copy()
        self.laws, self.index, self.means, self.groups = [], [], [], []
        self.offset = [0]
        self.constraints = [0]
        data = []
        for i, row in enumerate(votes):
            support = [np.flatnonzero(u) for u in row]
            cols = np.ravel_multi_index(np.ix_(*support), row.shape[1:]*3).ravel()
            self.index.append(i*row.shape[1]**3+cols)
            law = [u[k]/u.sum() for u, k in zip(row, support)]
            self.laws.append(law)
            data.append(matrix(tuple(map(len, law))))
            self.means.append(independent(law).ravel())
            self.offset.append(self.offset[-1]+len(cols))
            self.constraints.append(self.constraints[-1]+sum(map(len, law)))
            if len(data) == block or i == len(w)-1:
                self.groups.append((i+1-len(data), i+1, block_diag(data, format="csr")))
                data = []
        self.index = np.concatenate(self.index)
        self.means = np.concatenate(self.means)
        self.rhs = np.concatenate([np.concatenate(p) for p in self.laws])
        self.parent = np.repeat(np.arange(len(w)), np.diff(self.offset))
        self.origin = np.array(self.offset[:-1])

    def select(self, x):
        return x.ravel()[self.index]

    def expected(self, x, p=None):
        return float(self.w @ np.add.reduceat(x*(self.means if p is None else p), self.origin))

    def maximize(self, c):
        require(len(c) == len(self.index) and np.isfinite(c).all(), "cost")
        # Remove the per-record additive constant and normalize range before LP tolerances apply.
        lo = np.minimum.reduceat(c, self.origin)
        span = np.maximum.reduceat(c, self.origin)-lo
        normalized = (c-lo[self.parent])/np.maximum(span[self.parent], 1.e-14)
        primal = np.empty(len(c))
        bound = np.empty_like(self.w)
        peak, violation = 0., 0.
        for first, last, m in self.groups:
            j = slice(self.offset[first], self.offset[last])
            rows = slice(self.constraints[first], self.constraints[last])
            rhs = self.rhs[rows]
            y = normalized[j]
            result = linprog(-y, A_eq=m, b_eq=rhs, bounds=(0., None), method="highs-ds",
                        options=dict(primal_feasibility_tolerance=1.e-10, dual_feasibility_tolerance=1.e-10))
            require(result.success, "transport LP")
            x = result.x
            for i in range(first, last):
                a = slice(self.offset[i], self.offset[i+1])
                primal[a] = repair(x[a.start-j.start:a.stop-j.start], self.laws[i])
            peak = max(peak, float(abs(m @ primal[j]-rhs).max()))
            # Any dual prices become feasible by adding the largest uncovered cost in each record.
            u = -result.eqlin.marginals
            slack = y-m.T @ u
            correction = np.maximum.reduceat(slack, self.origin[first:last]-j.start).clip(0.)
            violation = max(violation, float(correction.max()))
            cap = np.add.reduceat(rhs*u, np.array(self.constraints[first:last])-rows.start)+correction
            bound[first:last] = lo[first:last]+np.maximum(span[first:last], 1.e-14)*cap
        value = self.expected(c, primal)
        upper = float(bound @ self.w)
        require(peak < 1.e-11 and primal.min() >= 0. and upper >= value-1.e-11, "marginal check")
        return dict(value=value, upper=upper, gap=max(0., upper-value), error=peak,
                    violation=violation), primal

    def ratio(self, a, b):
        require(a.min() > 0. and b.min() > 0., "exponential moments")
        floor = float(self.w @ np.minimum.reduceat(b, self.origin))
        r = self.expected(a)/self.expected(b)
        best, upper, history = r, np.inf, []
        for _ in range(24):
            row, p = self.maximize(a-r*b)
            num, den = self.expected(a, p), self.expected(b, p)
            best = max(best, num/den)
            upper = min(upper, r+max(0., row["upper"])/floor)
            history.append(dict(**row, trial=r, numerator=num, denominator=den))
            require(den >= floor-1.e-11 and best <= upper+1.e-11, "quotient")
            if upper-best <= 5.e-12:
                break
            r = best
        require(upper-best <= 1.e-10, "ratio interval")
        return dict(value=best, upper=upper, gap=max(0., upper-best), floor=floor, history=history)

    def contrast(self, a, b):
        ab, ba = self.ratio(a, b), self.ratio(b, a)
        lower = float(-np.log(ab["upper"])/ETA)
        upper = float(np.log(ba["upper"])/ETA)
        independent_value = float(np.log(self.expected(b)/self.expected(a))/ETA)
        require(lower-1.e-10 <= independent_value <= upper+1.e-10, "independence")
        return dict(lower=lower, upper=upper, independent=independent_value, ab=ab, ba=ba)
