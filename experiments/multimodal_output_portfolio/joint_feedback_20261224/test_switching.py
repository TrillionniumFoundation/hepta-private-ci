"""Independent prices, exact lots, prefix consistency, joint supports and rounding bounds."""
from itertools import product
import numpy as np
from scipy.optimize import linprog
import torch

from debit import UNIT
from exchange import Program
from filtered_data import opening
from resource_opt import require
from switching import DIM, ERROR, equalities, vertex, feasible, settle, linear, normalize, receive
from switching_market import Risk, Terms, paths
from syntax_data import prepare
from test_filtered import fixture


def test_linear():
    rng = np.random.default_rng(311)
    gap = 0.
    for shared in (True, False):
        a, b = equalities(shared)
        for _ in range(128):
            cost = rng.normal(size=DIM)
            q = linprog(cost, A_eq=a, b_eq=b, method="highs-ds")
            require(q.success and feasible(q.x, shared), "linear price")
            gap = max(gap, abs(linear(cost, shared)-q.fun))
            require(np.array_equal(q.x, normalize(q.x, shared, UNIT)), "integral vertex")
            v = normalize(np.abs(cost), shared)
            r = normalize(v, shared, UNIT)
            require(abs(v-r).max() <= 1.5/UNIT+1.e-12 and feasible(r, shared, 0.), "depth error")
    require(gap < 1.e-11, "tree dual")
    return gap


def test_lots():
    rng = np.random.default_rng(512)
    n = 2048
    # Each row is a mixture of feasible integer plans of cyclic type.
    cases = np.stack([np.roll(np.eye(4, dtype=np.int64), j, 1) for j in range(4)])
    weights = rng.integers(1, 100, size=(n, 4))
    q = np.floor(weights/weights.sum(1, keepdims=True)*UNIT).astype(np.int64)
    q[:, 3] += UNIT-q.sum(1)
    cap = rng.integers(1, 3200000, n)
    target = np.einsum("rjk,nr,n->njk", cases, q, cap)
    past = np.zeros((n, 4), np.int64)
    highest = []
    for j in range(4):
        goal = target[:, :j+1].sum(1)
        x = settle(goal, past, cap)
        past += x
        delta = np.maximum(past*UNIT-goal, 0).sum(1)
        require(delta.max() <= UNIT*ERROR[j] and (past <= cap[:, None]).all(), "online rounding")
        highest.append(float(delta.max()/UNIT))
    require(np.array_equal(past, np.broadcast_to(cap[:, None], past.shape)), "finished")
    return highest


def test_support():
    torch.set_num_threads(1)
    d, _, _, design, _ = fixture()
    rng = np.random.default_rng(2435)
    stats = prepare(d)
    start = opening(d["x"], stats["prior"])
    terms = []
    for seed in (21, 33):
        model = Program("centered", seed, stats, design)
        with torch.no_grad():
            model.feedback.weight.normal_(0., .17)
            model.calendar.normal_(0., .4)
        terms.append(Terms(d, design, start, *paths(model, d["x"], d["colors"])))
    m = Risk(d, design, terms)
    err = 0.
    for mode, protection in product((True, False), repeat=2):
        x = normalize(rng.random(DIM), mode, UNIT)
        d0 = normalize(rng.random(DIM), mode)-x
        y = x+d0
        p, c, a, b = m(x, protection)
        p1, c1, _, _ = m(y, protection)
        require(np.max(np.r_[p+a @ d0-p1, c+b @ d0-c1]) < 1.e-11, "valid plane")
        z0 = m.raw(x, False)
        for j in (0, 7):
            ideal = m.raw(vertex(j), False)
            direct = np.mean([t.direct(t.amount[:, j], m.p) for t in terms], 0)
            require(abs(ideal-direct).max() <= 1.e-12, "reprice")
        q = x.reshape(8, 8)[m.leaf]
        other = np.mean([t.direct(np.einsum("na,natk->ntk", q, t.amount), m.p) for t in terms], 0)
        err = max(err, np.max(abs(z0-other)))
        h = 1.e-5
        high, low = m(x+h*d0, protection), m(x-h*d0, protection)
        numerical = np.r_[high[0]-low[0], high[1]-low[1]]/(2.*h)
        err = max(err, np.max(abs(numerical-np.r_[a @ d0, b @ d0])))
        for t in terms:
            final, _ = receive(x, t.lots, t.base, m.h)
            for j in (1, 2):
                changed = m.h.copy()
                for u in range(j, 3):
                    changed[:, u] = 2*changed[:, u-1]
                alt, _ = receive(x, t.lots, t.base, changed)
                require(np.array_equal(final[:, :j], alt[:, :j]), "independent prefix")
    require(err < 5.e-8, "derivative")
    return err


if __name__ == "__main__":
    print(test_linear(), test_lots(), test_support())
