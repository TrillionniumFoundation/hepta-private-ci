"""Nonanticipative flow, linear pricing and online rounding of capital with two fixed margins."""
from functools import lru_cache
import numpy as np
from debit import UNIT
from resource_opt import require

H = 8
DIM = H*H
ERROR = (1., 4./3., 14./9., 0.)


def vertex(k):
    return np.broadcast_to(np.eye(H)[k], (H, H)).copy().ravel()


def interval(prefix, t):
    return slice(prefix << (3-t), (prefix+1) << (3-t))


@lru_cache(maxsize=None)
def equalities(shared):
    eye = np.eye(DIM).reshape(H, H, DIM)
    same = []
    if shared:
        for i in range(1, H):
            same.extend(eye[i, :-1]-eye[0, :-1])
    else:
        # One child per parent suffices since both children sum to the parent's flow.
        for t in (1, 2):
            for h in range(1 << t):
                for a in range(0, 1 << t, 2):
                    cols = eye[interval(h, t), interval(a, t)].sum(1)
                    same.extend(cols[1:]-cols[0])
    a = np.vstack((eye.sum(1), np.stack(same)))
    target = np.r_[np.ones(H), np.zeros(len(same))]
    require(np.linalg.matrix_rank(a) == len(a) == (57 if shared else 22), "flow rank")
    return a, target


def feasible(x, shared, tol=1.e-10):
    a, b = equalities(shared)
    return x.shape == (DIM,) and x.min() >= -tol and np.max(abs(a @ x-b)) <= tol


def linear(g, shared):
    """Minimize a linear price on nonanticipative distributions by backwards induction."""
    price = g.reshape(H, H)
    if shared:
        return float(price.sum(0).min())
    for width in (8, 4, 2):
        # At each observed bit and past gate sequence choose next gate, then sum over
        # the two possible latest public observations at its parent.
        price = price.reshape(width, width//2, 2).min(2)
        price = price.reshape(width//2, 2, width//2).sum(1)
    return float(price[0, 0])


def normalize(x, shared, lattice=0):
    """Project tiny primal residuals back into the tree, or split integer flow recursively."""
    tab = np.maximum(x.reshape(H, H), 0.)
    if shared:
        tab = np.broadcast_to(tab.mean(0), tab.shape)
    result = np.full((H, H), lattice or 1., dtype=np.int64 if lattice else float)
    for t in (1, 2, 3):
        for h in range(1 << t):
            rows = interval(h, t)
            for a in range(0, 1 << t, 2):
                left, right = interval(a, t), interval(a+1, t)
                total = result[rows.start, left.start].item()
                p = tab[rows, left].sum()
                q = tab[rows, right].sum()
                amount = min(total, total*(p/(p+q))) if p+q > 0. else total
                if lattice:
                    amount = int(np.floor(amount+.5))
                result[rows, left] = amount
                result[rows, right] = total-amount
    z = result.ravel()/(lattice or 1.)
    require(feasible(z, shared), "feasible rounding")
    return z


def settle(target, paid, daily):
    """Cumulative target in 1/UNIT of a capital lot, already paid lots, today's lot total."""
    require(target.dtype == paid.dtype == np.int64 and target.shape == paid.shape and
            np.all(target.sum(1) == (paid.sum(1)+daily)*UNIT), "nominal units")
    request = target-paid*UNIT
    lots = np.maximum(request//UNIT, 0)
    surplus = lots.sum(1)-daily
    trim = np.maximum(surplus, 0)
    for k in range(4):
        cut = np.minimum(trim, lots[:, k])
        lots[:, k] -= cut
        trim -= cut
    extra = np.maximum(-surplus, 0)
    rem = np.where(request > 0, request%UNIT, 0)
    order = np.argsort(-rem, axis=1, kind="stable")
    for j in range(3):
        take = np.flatnonzero(extra > j)
        idx = order[take, j]
        require((rem[take, idx] > 0).all(), "rounding support")
        lots[take, idx] += 1
    require((lots >= 0).all() and (lots.sum(1) == daily).all(), "row paid")
    return lots


def receive(flow, orders, base, codes):
    """Only the current bit prefix and orders are used for each update. Batch implementation."""
    n = len(codes)
    require(codes.shape == (n, 3) and codes.min() >= 0 and codes[:, 2].max() < 8 and
            np.array_equal(codes[:, 1:] // 2, codes[:, :-1]), "public history")
    c = np.rint(flow.reshape(8, 8)*UNIT).astype(np.int64)
    require(feasible(flow, False, 0.) and np.array_equal(flow*UNIT, c.ravel()), "dyadic flow")
    require(orders.shape == (n, 8, 4, 4) and orders.dtype == base.dtype == np.int64, "lot shape")
    prior = np.zeros((n, 4), np.int64)
    target = prior.copy()
    paid, errors = [], []
    for t in range(4):
        address = codes[:, min(t, 2)] << max(2-t, 0)
        weight = c[address]
        target += (weight[:, :, None]*orders[:, :, t]).sum(1)
        lots = settle(target, prior, base[t].sum())
        prior = prior+lots
        gap = np.maximum(prior*UNIT-target, 0).sum(1)
        require((prior <= base.sum(0)).all() and gap.max() <= ERROR[t]*UNIT, "cumulative error")
        paid.append(lots)
        errors.append(float(gap.max()/UNIT))
    require((prior == base.sum(0)).all(), "terminal units")
    return np.stack(paid, 1), errors
