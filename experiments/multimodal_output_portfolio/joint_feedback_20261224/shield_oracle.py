"""Supporting planes for simultaneous head-wise and actor-wise admissibility."""
from pathlib import Path
import numpy as np
from bounded_risk import PRIMARY, curve
from debit import UNIT, PRICES
from filtered_market import PREFIX
from rebalance_domain import Domain
from rebalance_live import Control
from resource_opt import require

EPS = 1./512.
DIM = 120
NPIECES = 17


def adaptive(spec):
    c = Control(spec)
    require((c.stop == 3).all() and (c.shares[..., 4] == 0).all(), "held to expiry")
    path = Domain("adaptive").address
    result = np.zeros((30, 4))
    result[path] = c.shares[..., :4]/UNIT
    require(np.array_equal(result[path]*UNIT, c.shares[..., :4]), "observable baseline")
    return result.ravel()


def export(x):
    result = np.zeros((30, 6))
    result[:, :4] = x.reshape(30, 4)
    result[:, 5] = 1.
    Domain("adaptive").validate(result.ravel())
    return dict(mode="adaptive", x=result.tolist())


def capacity():
    index = Domain("adaptive").address
    eye = np.eye(DIM).reshape(30, 4, DIM)
    total = eye[index].sum(1)
    cost = np.einsum("k,lkd->ld", PRICES, total)/15.
    return np.vstack((total.reshape(-1, DIM), cost))


def rounded(x):
    position = np.clip(x, 0., 1.)
    top = (capacity() @ position).max()
    if top > 1.:
        position = position/top
    out = np.floor(position*UNIT)/UNIT
    export(out)
    return out


def robust(delta, w):
    return (1.-EPS)*(w @ delta)+EPS*delta.max(0)


def pack(leaf, g, path):
    # g[record, time, asset]. Rows with the same public node share the coordinate.
    result = np.zeros((30, 4))
    np.add.at(result, path[leaf], g)
    return result.ravel()


class Oracle:
    def __init__(self, market, reference):
        self.m = market
        self.reference = reference
        self.path = Domain("adaptive").address
        self.people = [np.flatnonzero(market.groups == i) for i in np.unique(market.groups)]
        self.ancestors = self.path[market.leaf]
        self.eye = np.eye(DIM).reshape(30, 4, DIM)[self.path]
        self.base = self.raw(reference, False)
        self.calls = 0

    def raw(self, x, need):
        m = self.m
        orders = x.reshape(30, 4)[self.ancestors]
        loss, fee, y, jac = m.losses(orders)
        level, slope, _ = curve(y, m.p[:, None, :], PRIMARY)
        z = np.column_stack((level.mean((1, 2)), loss.mean((1, 2))))
        if not need:
            return z
        # jac is the derivative of minus payoff. Remove its linear fee and divide
        # by the positive multiplier of each loss to recover the four diagonal maps.
        s, t = y.shape[1:]
        v = np.einsum("nst,nstij->nij", slope, jac)/(s*t)
        at = loss == loss.max(3, keepdims=True)
        price = .125+.5*at/at.sum(3, keepdims=True)
        q = jac-PREFIX[..., None]*np.array(PRICES)/4096.
        each = np.einsum("nstj,nstij->nij", 1./price, q)/(s*t)
        return z, v, each

    def __call__(self, x, need=True):
        self.calls += 1
        m = self.m
        if need:
            z, v, each = self.raw(x, True)
        else:
            z = self.raw(x, False)
        d = z-self.base
        pieces = np.r_[np.bincount(m.leaf, d[:, 0]*m.w*(1.-EPS), minlength=16), EPS*d[:, 0].max()]
        tests = np.r_[robust(d[:, 1:], m.w), [d[g, 0].mean() for g in self.people]]
        require(abs(pieces.sum()-robust(d[:, 0], m.w)) < 1.e-11, "objective")
        if not need:
            return pieces, tests
        # One support for each of 16 weighted mean terms, plus one worst-record term.
        slope = np.zeros((NPIECES, DIM))
        for leaf, ids in enumerate(m.members):
            if not len(ids):
                continue
            k = np.einsum("n,nij->ij", m.w[ids], v[ids])*(1.-EPS)
            slope[leaf] = np.einsum("ij,ijk->k", k, self.eye[leaf])
        who = d.argmax(0)
        slope[-1] = EPS*np.einsum("ij,ijk->k", v[who[0]], self.eye[m.leaf[who[0]]])
        policy = np.zeros((len(tests), DIM))
        average = pack(m.leaf, each*m.w[:, None, None], self.path).reshape(30, 4)
        for i, worst in enumerate(who[1:]):
            p = policy[i].reshape(30, 4)
            p[:, i] = average[:, i]*(1.-EPS)
            p[self.ancestors[worst], i] += EPS*each[worst, :, i]
        for i, ids in enumerate(self.people, 4):
            policy[i] = pack(m.leaf[ids], v[ids], self.path)/len(ids)
        return pieces, tests, slope, policy

    def full(self, x):
        f, g = self(x, False)
        diff = self.raw(x, False)-self.base
        return dict(criterion=float(f.sum()), constraints=g.tolist(), nominal=(self.m.w @ diff).tolist(),
                    worst=diff.max(0).tolist(), minimum=diff.min(0).tolist())
