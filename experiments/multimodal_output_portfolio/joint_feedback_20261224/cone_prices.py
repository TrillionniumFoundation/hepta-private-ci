"""Integer lower prices on the tangent cone of the all-disabled causal gate."""
from fractions import Fraction
from hashlib import sha256
import math
from pathlib import Path

import numpy as np
from scipy.optimize import linprog
from resource_opt import require
from switching import H, DIM, equalities, vertex

S = 1 << 38
W = 1 << 42
F = 1 << 50
BLOCK = 1 << 25
DEN = 1 << 48


def product_floor(a, b):
    # Exact floor of signed A*B/2**52 with no signed overflowing multiply.
    # Bounds are |a| <= 2*2**50 and |b| <= 4*2**50.
    high, low = a >> 25, a & (BLOCK-1)
    top, tail = b >> 25, b & (BLOCK-1)
    cross = high*tail+top*low+((low*tail) >> 25)
    return (high*top+(cross >> 25)) >> 2


def physical(x):
    """Frozen residuals [record, gate, date, coordinate] -> lower inner products."""
    require(x.dtype == np.float64 and abs(x).max() <= 2., "residual range")
    # Binary scaling is exact. Each omitted fractional part is in [0,1).
    y = np.floor(x*F).astype(np.int64)
    a = y[:, :1]
    b = y-a
    z = product_floor(a, b)
    # |X_0*(X_a-X_0)-A*(Y_a-A)/F**2| <= 6/F < 2/DEN.
    return z.sum((2, 3))-2*x.shape[2]*x.shape[3]


def lang(x, y, scale):
    # Exact floor of S*(1-y/x)/scale, x and y positive frozen binary64.
    a, b = x.as_integer_ratio()
    c, d = y.as_integer_ratio()
    u, v = scale
    require(a > 0 and c > 0 and u > 0, "likelihood")
    return (S*v*(a*d-b*c))//(a*d*u)


def prices(m, batch=128):
    n = len(m.ref)
    result = np.zeros((n, 4, H), dtype=np.int64)
    count = 4*len(m.stats)
    for j, size in enumerate((0, 64, 16, 64)):
        u, v = float(m.stats[0].scale[j]).as_integer_ratio()
        if j == 0:
            rows = [obj.language.tolist() for obj in m.stats]
            for i in range(n):
                block = [p for row in rows for p in row[i]]
                for a in range(1, H):
                    result[i, 0, a] = sum(lang(z[0], z[a], (u, v)) for z in block)//count
            continue
        start = (0, 64, 80)[j-1]
        sl = slice(start, start+size)
        for i in range(0, n, batch):
            ids = slice(i, i+batch)
            total = 0
            for t in m.stats:
                purchases = t.amount[ids, :, :, j:j+1]*t.increments[ids, None, :, sl]
                x = purchases.cumsum(2)+(t.start[ids, None, None, sl]-t.y[ids, None, None, sl])
                total = total+physical(x)
            # Per entry, 3*4*64*8*2**48 < 2**61 before scaling in Python.
            for h, row in enumerate(total.tolist()):
                for a in range(1, H):
                    result[i+h, j, a] = (2*S*v*row[a])//(u*count*DEN*size)
    return result


def columns(m, price):
    # Independent tensor graph vs outward prices. The slope for no intervention is exactly 0.
    _, approx = m.raw(vertex(0), True)
    d = approx[:, 1:]-approx[:, 1:, :1]-price/S
    require(d.min() > -2.e-9 and d.max() < 2.e-8, "tangent audit")
    return float(d.min()), float(d.max())


def basis():
    a, _ = equalities(False)
    # Move mass from column zero. Normalize the total amount moved to one.
    raw = a.reshape(len(a), H, H)
    eq = (raw[:, :, 1:]-raw[:, :, :1]).reshape(len(a), H*(H-1))
    out = np.zeros((len(a)+1, H*(H-1)+1))
    out[:-1, :-1] = eq
    out[-1, :-1] = 1.
    return out


class Rows:
    def __init__(self, m, price):
        self.groups = m.groups
        self.leaf = m.leaf
        self.price = price
        require(len(m.groups) == 4 and price.shape == (len(m.leaf), 4, H), "sample")
        require(int(abs(price).max())*max(map(len, self.groups)) < 1 << 62, "sum range")
        sums = np.zeros((4, 4, H, H), dtype=np.int64)
        for k, ids in enumerate(m.groups):
            np.add.at(sums[k].swapaxes(0, 1), self.leaf[ids], price[ids])
        self.sum = sums
        self.avg = sums/S/np.array(list(map(len, self.groups)))[:, None, None, None]

    def law(self, key):
        k, j, i = key
        a = self.avg[k, j].copy()
        if i is not None:
            a *= 511./512.
            a[self.leaf[i]] += self.price[i, j]/S/512.
        return a[:, 1:].ravel()

    def exact(self, key, h, a):
        k, j, i = key
        avg = Fraction(int(self.sum[k, j, h, a]), len(self.groups[k]))
        if i is None:
            return avg
        obs = int(self.price[i, j, a]) if self.leaf[i] == h else 0
        return (511*avg+obs)/512

    def separate(self, direction):
        z = direction.reshape(H, H-1)
        r = np.einsum("nja,na->nj", self.price[:, :, 1:]/S, z[self.leaf])
        avg = np.stack([r[ids].mean(0) for ids in self.groups])
        keys = [(int(g), j, int(i)) for j, (g, i) in enumerate(zip(avg.argmax(0), r.argmax(0)))]
        return keys, float(max(.998046875*avg.max(0)+r.max(0)/512.))

    def mixed(self, dual, cuts):
        # Nonnegative integer mixing. Every seed, expiry and recording in each
        # component law is priced before the final downward rounding.
        terms = [(int(round(W*max(0., p))), k) for p, k in zip(dual, cuts, strict=True)]
        total = sum(w for w, _ in terms)
        require(abs(total-W) < 1000, "dual mass")
        result = []
        for j in range(4):
            here = [(w, k) for w, k in terms if w and k[1] == j]
            weight = sum(w for w, _ in here)
            stressed = sum(w for w, k in here if k[2] is not None)
            prices = [math.floor(sum((w*self.exact(key, h, a) for w, key in here), Fraction())/total)
                       for h in range(H) for a in range(H)]
            result.append(dict(weight=weight, stressed=stressed, lower=prices))
        return result

    def find(self):
        eq = basis()
        keys = [(k, j, None) for k in range(4) for j in range(4)]
        history = []
        for _ in range(64):
            c = np.stack([self.law(k) for k in keys])
            z = linprog(np.eye(c.shape[1]+1)[-1], A_eq=eq, b_eq=np.r_[np.zeros(len(eq)-1), 1.],
                        A_ub=np.column_stack((1.e6*c, -np.ones(len(c)))), b_ub=np.zeros(len(c)),
                        bounds=[(0, None)]*c.shape[1]+[(None, None)], method="highs-ds")
            require(z.success, "separation LP")
            lo = float(z.fun/1.e6)
            extra, hi = self.separate(z.x[:-1])
            history.append([lo, hi])
            if lo > 1.e-9:
                return history, self.mixed(-z.ineqlin.marginals, keys)
            if hi < 0.:
                break
            keys.extend(extra)
        raise ValueError("no strict separation obtained")
