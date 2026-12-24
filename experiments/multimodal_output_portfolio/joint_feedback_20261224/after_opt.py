"""Joint content orders scaled by the actual unused head and total capacities at a fixed date."""
import numpy as np
from dates_opt import future
from debit import UNIT
from reserve_opt import Reserve, tasks as shared
from resource_opt import C, require


def tasks():
    for k in (1, 2, 3):
        for name, spec in shared():
            yield f"p{k}_{name}", (k, *spec)


def remaining(base, k, integer=False):
    a = base[:, :k]
    if integer:
        a = np.floor(a*UNIT)/UNIT
    held = a.sum(1)
    return np.minimum(1.-held, 1.-(held @ C)[:, None]/15.).clip(0., 1.)


class After(Reserve):
    def __init__(self, data, k, subset, anchor, mode, objective):
        self.k0 = None
        super().__init__(data, subset, anchor, mode, objective)
        require(k in (1, 2, 3), "prefix length")
        self.k0 = k
        self.scale_by = remaining(self.reference, k)
        prefix = k if mode == "single" else 2**(k+1)-2
        self.limit[:4*prefix] = 0.
        self.limit[4*self.size:4*self.size+prefix] = 0.
        self.upper[:12*prefix] = 0.
        self.upper[self.cut:self.cut+prefix] = 0.
        self.free = self.upper > 0.
        self.hold = self.hold*self.upper
        # After the fixed prefix, a previous gamma of zero is dominated by every future gamma.
        cols = self.limit > 0.
        _, ix = np.unique(np.column_stack((self.compact[:, cols], self.B)), axis=0, return_index=True)
        self.compact, self.A, self.B = self.compact[ix], self.A[ix], self.B[ix]
        require(self.violation(self.hold) <= 1.e-11 and
                np.array_equal(self.increments(self.hold).sum(3), self.reference), "baseline feasible")

    def increments(self, x, integer=False):
        if self.k0 is None:
            return super().increments(x)
        by_head = remaining(self.reference, self.k0, True) if integer else self.scale_by
        a = x[:self.cut].reshape(self.size, 4, 3)[self.nodes]*by_head[:, None, :, None]
        gamma = x[self.cut:][self.nodes].copy()
        gamma[:, :self.k0] = 1.
        a[:, :self.k0] = 0.
        a[:, :, :, self.slot] += gamma[:, :, None]*self.reference
        return a

    def gradient(self, w, g, alpha):
        z, prev = g
        u = future((w[:, None]*(.125+.5*alpha)).reshape(self.n, 4, 4)).transpose(0, 2, 1)
        u = np.repeat(u, self.k, 2)
        v = -2.*(u*prev+np.einsum("nmij,nmi->nmj", self.low, u*z))
        due = future(w.reshape(self.n, 4))[:, :, None]*C[None, None, :]/4096.
        m = v.reshape(self.n, 4, 4, self.k).transpose(0, 2, 1, 3)-due[:, :, :, None]
        m[:, :self.k0] = 0.
        phi = (m[:, :, :, self.slot]*self.reference).sum(2)
        scaled = m*self.scale_by[:, None, :, None]
        return np.r_[np.bincount(self.index, scaled.ravel(), minlength=self.cut),
                     np.bincount(self.nodes.ravel(), phi.ravel(), minlength=self.size)]
