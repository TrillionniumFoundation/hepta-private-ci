"""One global tail threshold per solve. Keep terminal counts to audit local reoptimization."""
from collections import Counter
from dataclasses import dataclass
import numpy as np

from mixture_bound import Law
from table_dp import geometry, SPLITS
from flex_data import STOP
from teachers import require

TICKS = tuple(range(-9, -3)) + tuple(range(1, 7))


@dataclass
class RiskPolicy:
    cut: int | None
    eta_tick: int | None
    action: np.ndarray
    total200: int
    hits: int

    @property
    def radix(self):
        return 3 if self.cut is None else 4


def length(x):
    return (x if x > 0 else x+10)+1


# Each entry multiplies a terminal sample count. Includes every past call exactly once.
SURFACES = np.array([[-20*x-100*max(x-e,0)-5*e-2*length(x) for x in TICKS]
                     for e in TICKS], dtype=np.int64)


def law(histogram):
    require(len(histogram) == len(TICKS) and all(
            type(v) is int and v >= 0 for v in histogram) and histogram[-1] == 0,
            "outcomes")
    return Law(tuple((x,n) for x,n in zip(TICKS,histogram) if n),
               sum(n*length(x) for n,x in zip(histogram,TICKS)))


def record(net):
    tally = Counter(int(-x) for x in net)
    require(set(tally) <= set(TICKS), "tick")
    return [tally[x] for x in TICKS]


def certify(stats, cut):
    require(cut in SPLITS, "cut")
    radix = 3 if cut is None else 4
    place, z, d = geometry(radix)
    valid = (z >= 2).any(axis=1) | (d == 6)
    require(stats.shape == (len(z), 2) and stats.dtype == np.int64
            and 0 < stats[0,0] <= 65535 and np.all((stats >= 0) & (stats <= stats[0,0])),
            "statistics")
    n, h = stats.T
    require((h <= n).all() and (h[~valid] == 0).all() and (h[d == 6] == n[d == 6]).all(),
            "stop count")
    moves = []
    for k in reversed(range(6)):
        for i, w in enumerate(place):
            active = np.flatnonzero((d == k) & (z[:,i] == 0))
            next_states = active[:,None] + w*np.arange(1,radix)
            require(np.array_equal(n[active], n[next_states].sum(axis=1)), "branch mass")
            moves.append((active, i, next_states))
    return valid, d, moves


def run(stats, cut, structure, threshold):
    valid, d, moves = structure
    n, h = stats.T
    # Stop immediately (unless invalid) then compare legal queries in numerical order.
    hist = np.zeros((len(n), len(TICKS)), dtype=np.int64)
    ids = np.flatnonzero(valid)
    hist[ids,d[ids]-1] = h[ids]
    hist[ids,d[ids]+5] = n[ids]-h[ids]
    coeff = SURFACES if threshold is None else SURFACES[[TICKS.index(threshold)]]
    def evaluate(matrix):
        return np.max(matrix@coeff.T, axis=1)
    score = evaluate(hist)
    score[~valid | ((n == 0) & (d < 6))] = -(1 << 50)
    hits = h.copy()
    action = np.full(len(n), STOP, dtype=np.uint8)
    for src, i, destinations in moves:
        offered = hist[destinations].sum(axis=1)
        v = evaluate(offered)
        correct = offered[:,:6].sum(axis=1)
        replace = (v > score[src]) | ((v == score[src]) & (correct > hits[src]))
        rows = src[replace]
        score[rows] = v[replace]
        action[rows] = i
        hits[rows] = correct[replace]
        hist[rows] = offered[replace]
    require(np.array_equal(hist.sum(axis=1), n) and np.array_equal(hist[:,:6].sum(axis=1), hits)
            and np.array_equal(score, evaluate(hist)), "terminal conservation")
    root = law(hist[0].tolist())
    optimum = root.j()*200*root.n if threshold is None else root.line(threshold)
    require(optimum == score[0], "root arithmetic")
    return RiskPolicy(cut, threshold, action, int(score[0]), int(hits[0])), hist[0].tolist()


def optimize(stats, cut):
    structure = certify(stats, cut)
    paths = [run(stats, cut, structure, e) for e in TICKS]
    chosen, counts = max(paths, key=lambda p:(p[0].total200, p[0].hits, -p[0].eta_tick))
    nested, local = run(stats, cut, structure, None)
    best = law(counts)
    require(chosen.total200 == best.j()*200*best.n and chosen.total200 >= nested.total200,
            "global upper envelope")
    return (chosen, counts), (nested, local), [[t.eta_tick, t.total200, t.hits] for t,hist in paths]
