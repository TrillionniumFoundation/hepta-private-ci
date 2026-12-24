"""Exact Q24 equality classes, one per gate. The changing dense columns are never cached across edits."""
from dataclasses import dataclass

import numpy as np
from scipy.sparse import csr_matrix
from scipy.special import expit

from ..amplitude import optimizer as opt
from ..amplitude.signals import Q, check

MASK = (1 << 25)-1


@dataclass
class Bucket:
    rows: np.ndarray
    lookup: np.ndarray
    count: np.ndarray
    label: np.ndarray
    design: np.ndarray
    gather: csr_matrix

    def evaluate(self, options):
        values = self.design @ options.T
        prob = expit(values, out=values)
        return self.design[:, [0]]+prob*(self.design[:, [3]]-self.design[:, [0]])

    def moments(self, context, values, gram, b, j):
        delta = values-values[:, [0]]
        cross = gram[:, [j]]+context.T @ delta
        diagonal = gram[j, j]+self.count @ (delta*(values+values[:, [0]]))
        rhs = b[j]+self.label @ delta
        return cross, diagonal, rhs


class Groups:
    def __init__(self, batch, y):
        x, previous, ema, state = batch.channels()
        n, d = x.shape
        check(1 <= d <= 64 and all(a.shape == (n, d) for a in batch.channels()) and y.shape == (n,))
        i, r = np.nonzero((x != state).T)
        xb, lag, e, s = [v[r, i] for v in batch.channels()]
        check(np.all((xb == 0) | (xb == 1)) and np.all((lag == 0) | (lag == 1)))
        check(np.all((0 <= e) & (e <= 1)) and np.all((0 <= s) & (s <= 1)))
        qe, qs = np.rint(e*Q).astype(np.int64), np.rint(s*Q).astype(np.int64)
        check(np.array_equal(qe/Q, e) and np.array_equal(qs/Q, s))
        key = (i << 52) | (xb.astype(np.int64) << 51) | (lag.astype(np.int64) << 50) | (qe << 25) | qs
        codes, membership, count = np.unique(key, return_inverse=True, return_counts=True)
        self.n, self.d = n, d
        self.group_col = codes >> 52
        self.rows = r
        self.flat = r*(d+1)+i
        self.member = membership
        self.features = np.column_stack(((codes >> 51) & 1, (codes >> 50) & 1,
                                         ((codes >> 25) & MASK)/Q, (codes & MASK)/Q, np.ones(len(codes))))
        self.diff = self.features[:, 3]-self.features[:, 0]
        self.base = opt.augment(x)
        self.buckets = []
        samples = np.searchsorted(i, np.arange(d+1))
        offsets = np.searchsorted(self.group_col, np.arange(d+1))
        self.count = count.astype(float)
        self.label = np.bincount(membership, weights=y[r], minlength=len(codes))
        extra = 0
        for j in range(d):
            l, u = offsets[j:j+2]
            part = slice(samples[j], samples[j+1])
            rows = r[part]
            lookup = membership[part]-l
            gather = csr_matrix((np.ones(len(rows)), (lookup, rows)), shape=(u-l, n))
            self.buckets.append(Bucket(rows, lookup, self.count[l:u], self.label[l:u],
                                       self.features[l:u], gather))
            extra += lookup.nbytes+gather.indices.nbytes+gather.indptr.nbytes+gather.data.nbytes
        self.array_bytes = extra+sum(a.nbytes for a in vars(self).values() if isinstance(a, np.ndarray))

    def description(self):
        return dict(groups=len(self.features), active_rows=len(self.flat), possible_rows=self.n*self.d,
                    buffers=self.array_bytes, largest=max(len(g.count) for g in self.buckets),
                    empty=sum(not len(g.count) for g in self.buckets))

    def transform(self, gate):
        flat = np.einsum("ij,ij->i", self.features, gate[self.group_col])
        prob = expit(flat, out=flat)
        values = self.features[:, 0]+prob*self.diff
        z = self.base.copy(order="C")
        z.ravel()[self.flat] = values[self.member]
        return z, prob

    def backprop(self, y, vector, eliminate):
        d = self.d
        gate = vector[:d*5].reshape(d, 5)
        z, prob = self.transform(gate)
        w = opt.ridge(z, y) if eliminate else vector[d*5:]
        residual = z @ w-y
        loss = residual@residual+opt.RIDGE*(w@w)+opt.GATE*np.sum(gate*gate)
        summed = np.bincount(self.member, weights=residual[self.rows], minlength=len(prob))
        adjoint = prob*(1.-prob)*self.diff*w[self.group_col]*summed
        columns = [np.bincount(self.group_col, weights=adjoint*column, minlength=d)
                   for column in self.features.T]
        grad = 2.*(np.column_stack(columns)+opt.GATE*gate).ravel()
        if not eliminate:
            grad = np.r_[grad, 2.*(z.T @ residual+opt.RIDGE*w)]
        return float(loss), grad, w
