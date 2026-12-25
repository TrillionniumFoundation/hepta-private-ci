"""Nested CE prices and integer supporting planes for terminal code corrections."""
import numpy as np

from saved import charge, check, PRICE


FEE = np.array([float(charge(i)) for i in range(73)])
RISK = 1.+(8.+np.repeat(PRICE, 2))/40.


def read_index():
    # Column is head. First-revision proposals carry feedback and cannot be changed.
    # Zero indexes drafts, -1 the immutable revisions and [1,16] the last proposals.
    index = np.zeros((73, 4), np.int64)
    for j in range(8):
        i = 1+j
        index[i, j//2] = -1
        for u in range(8):
            p = 8*i+1+u
            index[p] = index[i]
            index[p, u//2] = 1+2*j+u%2
    return index


SRC = read_index()


def root(q, law, mode):
    """Return group CE and one supergradient over all four quality surfaces."""
    check(q.ndim == 3 and q.shape[1:] == (73,4) and law.shape == (len(q),9,5)
          and (law > 0).all() and abs(law.sum(2)-1.).max() < 1.e-12, "law")
    check(mode in ("fixed", "budget"), "risk")
    p = np.concatenate([law[..., 4:], np.repeat(law[..., :4]/2, 2, 2)], 2)
    y = q.sum(-1)/8.+q.min(-1)/2.-FEE
    child = np.concatenate([y[:, 1:9, None], y[:, 9:].reshape(-1, 8, 8)], 2)
    eta = RISK if mode == "budget" else np.ones(8)
    c = p[:, 1:]*np.exp(-child*eta[:, None])
    cv = -np.log(c.sum(2))/eta
    z = p[:, 0]*np.exp(-np.column_stack((y[:, 0], cv)))
    w = z/z.sum()
    s = w[:, 1:, None]*c/c.sum(2, keepdims=True)
    leaf = np.column_stack((w[:, 0], s[:, :, 0], s[:, :, 1:].reshape(len(q), 64)))
    weak = q == q.min(-1, keepdims=True)
    price = leaf[:, :, None]*(1./8.+.5*weak/weak.sum(-1, keepdims=True))
    check(abs(price.sum()-1.) < 2.e-12 and (price > 0).all(), "derivative")
    return float(-np.log(z.sum()/len(q))), price


class Surface:
    """All losses are computed from integer residuals. No payload writer."""
    def __init__(self, mode, error, target, lo, hi):
        check(mode in (1, 2, 3) and error.ndim == 3 and error.shape[1] == 17
              and target.shape == (len(error), error.shape[2]), "residual axes")
        check(error.dtype == target.dtype == np.int64 and lo < hi, "integer data")
        self.mode, self.index = mode, SRC[:, mode]
        self.active = self.index >= 0
        self.e, self.target = error, target
        self.n, _, self.d = error.shape
        self.a, self.b = lo-target[:, None, :], hi-target[:, None, :]
        self.low = (self.a-error).max((0, 1))
        self.high = (self.b-error).min((0, 1))
        self.unit = float((65535 if mode == 2 else 255)**2*self.d)
        check(self.d <= 16000 and np.all(self.low <= 0) and np.all(self.high >= 0)
              and np.all((target >= lo) & (target <= hi)), "base range")
        self.flat = error.reshape(-1, self.d).astype(float)
        self.initial = np.square(error).sum(2)

    def feasible(self, x):
        return x.shape == (self.d,) and x.dtype == np.int64 and np.all(x >= self.low) and np.all(x <= self.high)

    def loss(self, x, clip):
        check(x.shape == (self.d,) and x.dtype == np.int64 and np.abs(x).max() <= 65535, "bounded edit")
        if clip:
            r = self.e+x
            clipped = np.clip(r, self.a, self.b)
            ss = np.square(clipped).sum(2)
            changes = int((r != clipped).sum())
        else:
            check(self.feasible(x), "training interval")
            # The unreduced expression at this size is exact in binary64.
            prod = (self.flat @ x).reshape(self.n, 17)
            ss = self.initial+2*prod+(x @ x)
            changes = 0
        return ss/self.unit, changes

    def update(self, q, x, clip):
        loss, changes = self.loss(x, clip)
        q[:, self.active, self.mode] = 1.-loss[:, self.index[self.active]]
        return changes

    def minimize(self, a):
        # Unrestricted without the box, complete the square separately per coordinate.
        check(a.shape == (self.n, 17) and a.min() >= 0. and a.sum() > 0., "active weights")
        center = -(a.ravel() @ self.flat)/a.sum()
        return np.clip(np.rint(center).astype(np.int64), self.low, self.high)

    def exposure(self, price):
        w = price[:, :, self.mode]
        return np.stack([w[:, self.index == j].sum(1) for j in range(17)], 1)


class Market:
    def __init__(self, law, base, heads):
        self.law, self.base, self.heads = law, base, heads
        self.empty = tuple(np.zeros(h.d, np.int64) for h in heads)
        check([h.mode for h in heads] == [1, 2, 3] and abs(self.apply(self.empty)[0]-base).max() < 2.e-15,
              "path alignment")

    def apply(self, x, clip=False):
        q = self.base.copy()
        hits = [h.update(q, d, clip) for h, d in zip(self.heads, x, strict=True)]
        return q, hits

    def plain(self):
        return tuple(h.minimize(np.ones((h.n, 17))) for h in self.heads)

    def solve(self, mode, limit=64):
        x = best = self.empty
        lower, upper = -np.inf, np.inf
        dual = None
        trace = []
        for k in range(1, limit+1):
            q, _ = self.apply(x)
            v, p = root(q, self.law, mode)
            if v > lower:
                best, lower = x, v
            if k == limit:
                break
            r = 2./(k+1.)
            plane = v-(p*q).sum()
            if dual is None:
                dual, offset = p, plane
            else:
                dual, offset = dual*(1.-r)+r*p, offset*(1.-r)+r*plane
            x = tuple(h.minimize(h.exposure(dual)) for h in self.heads)
            nxt, _ = self.apply(x)
            bound = float(offset+(nxt*dual).sum())
            upper = min(upper, bound)
            check(lower < upper+2.e-12, "support")
            if k <= 3 or k % 8 == 0:
                trace.append([k, lower, upper])
            probe = root(nxt, self.law, mode)[0]
            if probe > lower:
                best, lower = x, probe
            if upper-lower < 2.e-12:
                break
        check(np.isfinite(upper) and lower <= upper+2.e-12, "upper attained")
        return best, dict(iterations=k, lower=lower, upper=upper, gap=upper-lower, trace=trace)
