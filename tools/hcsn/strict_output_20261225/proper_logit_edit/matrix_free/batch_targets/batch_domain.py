"""Batched exact-piecewise oracles for the original paired probability geometry.

The domain is not a componentwise box in original class coordinates. Projection
uses the same finite breakpoints as RowWedge; binary search indexes that finite
list and never stops on a numerical root tolerance. No optimization query labels
are inputs. Arithmetic checks are floating-point residuals, not interval bounds.
"""
import math

import numpy as np


def matrix(value, shape=None):
    value = np.asarray(value, dtype=np.float64)
    if value.ndim != 2 or (shape is not None and value.shape != shape) or not np.isfinite(value).all():
        raise ValueError("finite matrix with matching dimensions required")
    return value


def paired(value):
    left, right = np.split(value, 2, axis=1)
    out = np.concatenate((left+right, left-right), axis=1)/math.sqrt(2.)
    if not np.isfinite(out).all():
        raise ArithmeticError("unrepresentable paired transform")
    return out


def row_sum(value):
    # Wider accumulation limits cancellation while all saved coordinates remain
    # float64. The constructor's endpoint feasibility uses original math.fsum.
    return np.sum(value, axis=1, dtype=np.longdouble).astype(np.float64)


class BatchPairedTargets:
    """C={p in simplex: lo <= paired(p) <= hi}, for 1..32 pairs."""
    def __init__(self, lower, upper):
        lo = matrix(lower).copy()
        hi = matrix(upper, lo.shape).copy()
        if not len(lo) or lo.shape[1] % 2 or not 2 <= lo.shape[1] <= 64:
            raise ValueError("nonempty batch with 1..32 pairs required")
        if np.any(lo > hi):
            raise ValueError("invalid interval order")
        self.lo, self.hi, self.shape = lo, hi, lo.shape
        self.k = k = lo.shape[1]//2
        self.mass = 1/math.sqrt(2.)
        self.lower = np.maximum.reduce((lo[:, :k], np.zeros_like(lo[:, :k]), lo[:, k:], -hi[:, k:]))
        self.upper = np.minimum(hi[:, :k], self.mass)
        self.low_mass = np.array([math.fsum(row) for row in self.lower])
        self.high_mass = np.array([math.fsum(row) for row in self.upper])
        if (np.any(self.lower > self.upper) or np.any(self.low_mass > self.mass)
                or np.any(self.high_mass < self.mass)):
            raise ValueError("empty probability polytope")
        self.allowance = 256*np.finfo(np.float64).eps*k
        self.rows = np.arange(len(lo))

    def _check_paired(self, value):
        k = self.k
        error = max(float(np.max(abs(row_sum(value[:, :k])-self.mass))),
                    float(np.max(self.lo-value)), float(np.max(value-self.hi)),
                    float(np.max(abs(value[:, k:])-value[:, :k])), 0.)
        if error > self.allowance:
            raise ArithmeticError("probability constraint residual")
        return error

    def check(self, probability):
        return self._check_paired(paired(matrix(probability, self.shape)))

    def _repair(self, a):
        a = np.clip(a, self.lower, self.upper)
        for _ in range(3):
            residual = self.mass-row_sum(a)
            room = np.where(residual[:, None] > 0, self.upper-a, a-self.lower)
            index = np.argmax(room, axis=1)
            a[self.rows, index] = np.clip(a[self.rows, index]+residual,
                                          self.lower[self.rows, index], self.upper[self.rows, index])
        return a

    def _finish(self, a, d):
        value = np.concatenate((a, d), axis=1)
        self._check_paired(value)
        out = paired(value)
        self.check(out)
        return out

    def project(self, probability):
        value = paired(matrix(probability, self.shape))
        k = self.k
        u, v = value[:, :k], value[:, k:]
        z = np.clip(v, self.lo[:, k:], self.hi[:, k:])
        c = abs(z)
        b = np.where(z > 0, v, np.where(z < 0, -v, 0.))
        fixed = self.lower == self.upper
        simple = c <= self.lower
        half = c >= self.upper
        middle = ~(simple | half)
        left_kink = u-c
        right_kink = left_kink+(b-c)
        if np.any(middle & (b < c)):
            raise ArithmeticError("invalid kink ordering")
        first = np.where(simple | middle, u-self.upper, u+b-2*self.upper)
        last = np.where(simple, u-self.lower, u+b-2*self.lower)
        events = np.stack((first, np.where(middle, left_kink, last),
                           np.where(middle, right_kink, last), last), axis=2)
        events[fixed] = 0.
        events = np.sort(events.reshape(len(value), 4*k), axis=1, kind="stable")
        if not np.isfinite(events).all():
            raise ArithmeticError("unrepresentable projection breakpoints")

        def response(nu):
            nu = nu[:, None]
            one = simple | (middle & (nu < left_kink))
            two = half | (middle & (nu > right_kink))
            a = np.where(one, u-nu, np.where(two, (u+b-nu)/2, c))
            return np.clip(np.where(fixed, self.lower, a), self.lower, self.upper)

        left = np.zeros(len(value), dtype=np.int64)
        right = np.full(len(value), events.shape[1]-1, dtype=np.int64)
        while np.any(right-left > 1):
            active = right-left > 1
            midpoint = (left+right)//2
            above = row_sum(response(events[self.rows, midpoint])) > self.mass
            left = np.where(active & above, midpoint, left)
            right = np.where(active & ~above, midpoint, right)
        tleft, tright = events[self.rows, left], events[self.rows, right]
        ml, mr = row_sum(response(tleft)), row_sum(response(tright))
        interior = (self.low_mass < self.mass) & (self.mass < self.high_mass)
        bracket = (ml > self.mass) & (self.mass > mr)
        if np.any(interior & ~(bracket | (ml == self.mass) | (mr == self.mass))):
            raise ArithmeticError("projection mass not bracketed")
        fraction = np.divide(ml-self.mass, ml-mr, out=np.zeros_like(ml), where=bracket)
        nu = tleft+fraction*(tright-tleft)
        nu = np.where(mr == self.mass, tright, nu)
        nu = np.where(ml == self.mass, tleft, nu)
        a = response(nu)
        a = np.where((self.low_mass == self.mass)[:, None], self.lower, a)
        a = np.where((self.high_mass == self.mass)[:, None], self.upper, a)
        a = self._repair(a)
        d = np.clip(z, -a, a)
        return self._finish(a, d)

    def linear(self, cost):
        value = paired(matrix(cost, self.shape))
        k = self.k
        ca, cd = value[:, :k], value[:, k:]
        kink = np.where(cd > 0, -self.lo[:, k:], self.hi[:, k:])
        split = np.where(cd != 0, np.clip(kink, self.lower, self.upper), self.lower)
        slopes = np.stack((ca-abs(cd), ca), axis=2).reshape(len(value), 2*k)
        if not np.isfinite(slopes).all():
            raise ArithmeticError("unrepresentable segment slope")
        capacity = np.stack((split-self.lower, self.upper-split), axis=2).reshape(len(value), 2*k)
        # Flattening order is pair then phase; stable sort reproduces RowWedge's
        # lexicographic slope/pair/phase tie rule, including zero-size segments.
        order = np.argsort(slopes, axis=1, kind="stable")
        ordered_capacity = np.take_along_axis(capacity, order, axis=1)
        before = np.cumsum(ordered_capacity, axis=1, dtype=np.longdouble)-ordered_capacity
        remainder = (self.mass-self.low_mass)[:, None]-before
        filled = np.clip(remainder, 0, ordered_capacity).astype(np.float64)
        unsorted = np.empty_like(filled)
        np.put_along_axis(unsorted, order, filled, axis=1)
        a = self._repair(self.lower+unsorted.reshape(len(value), k, 2).sum(axis=2))
        low = np.maximum(self.lo[:, k:], -a)
        high = np.minimum(self.hi[:, k:], a)
        d = np.where(cd > 0, low, np.where(cd < 0, high, np.clip(0., low, high)))
        return self._finish(a, d)
