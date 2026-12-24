"""Select actions without any access to reference decisions or test labels."""
from dataclasses import dataclass
from time import perf_counter_ns

import numpy as np

from ... import algebra
from ...factor import triangular as t
from .. import bound as b, low, study as old
from . import guard as g

MODES = ("control_f32", "control_i8", "query_f32", "query_i8")
STAGES = ("endpoint", "rescore", "direction", "second", "full")


@dataclass
class Output:
    scores: np.ndarray
    radius: np.ndarray
    gap: np.ndarray
    action: np.ndarray
    stage: np.ndarray
    attempts: dict

    @classmethod
    def empty(cls, n, k):
        return cls(np.empty((n, k)), np.empty(n), np.empty(n), np.full(n, -1, dtype=int),
                   np.full(n, -1, dtype=np.int8), {})

    def consider(self, tag, ids, scores, radius):
        if (not np.isfinite(scores).all() or not np.isfinite(radius).all()
                or np.any(radius < 0.) or len(ids) != len(radius)
                or (self.action[ids] >= 0).any() or tag in self.attempts):
            raise ValueError("invalid or repeated decision")
        top = np.partition(scores, -2, axis=1)[:, -2:].astype(np.float64)
        gap = top[:, 1]-top[:, 0]
        choice = scores.argmax(axis=1)
        done = gap > 2.*radius
        selected = ids[done]
        self.scores[ids] = scores
        self.radius[ids], self.gap[ids] = radius, gap
        self.action[selected] = choice[done]
        self.stage[selected] = STAGES.index(tag)
        self.attempts[tag] = dict(rows=len(ids), served=int(len(selected)),
                                  attempted_max_radius=float(radius.max()))
        return ~done


def score_batch(state, gram, rhs, budget, z, endpoint, meta, packed, times):
    """The query branch has no full solve, including on unresolved requests."""
    start = perf_counter_ns()
    local = g.refine(state, gram, rhs, budget)
    anchor = local if budget is None else local.audit
    times["audit"] += old.elapsed(start)
    start = perf_counter_ns()
    deployed = low.decode(*low.quantize(state.w)) if packed else state.w
    out = Output.empty(len(meta.nnz), state.w.shape[1])
    scores = endpoint @ deployed
    low.float32(scores)
    if budget is None:
        radius = b.threshold(meta, anchor, deployed)*0.5
    else:
        radius = g.fast_radius(z, meta, anchor, deployed)
    ids = np.arange(len(radius))
    ids = ids[out.consider("endpoint", ids, scores, radius)]
    times["endpoint"] += old.elapsed(start)
    if not len(ids):
        return out

    start = perf_counter_ns()
    query = z[ids]
    radius = b.threshold(b.Rows.prepare(query), anchor, anchor.weights)*0.5
    ids = ids[out.consider("rescore", ids, query @ anchor.weights, radius)]
    times["rescore"] += old.elapsed(start)
    if not len(ids):
        return out

    start = perf_counter_ns()
    if budget is None:
        rebuilt = b.audit(gram, rhs, t.solve(gram, rhs).w)
        query = z[ids]
        radius = b.threshold(b.Rows.prepare(query), rebuilt, rebuilt.weights)*0.5
        out.consider("full", ids, query @ rebuilt.weights, radius)
    else:
        x = z[ids].toarray().T
        scores, radius, direction = g.correct(gram, state.r, local, x)
        pending = out.consider("direction", ids, scores, radius)
        if pending.any():
            scores, radius, _ = g.correct(gram, state.r, local, x[:, pending],
                                          direction.subset(pending))
            out.consider("second", ids[pending], scores, radius)
    times["last"] += old.elapsed(start)
    return out


def replay(mode, fn, x, target, z, pool):
    if mode not in MODES:
        raise ValueError("unknown replay")
    start = perf_counter_ns()
    b.check_input(x, target, z)
    if len(pool) > b.MAX_DELETIONS or len(np.unique(pool)) != len(pool):
        raise ValueError("invalid pool")
    low_x, low_y, endpoint = (m.astype(np.float32) for m in (x, target, z))
    meta = b.Rows.prepare(z)
    state = low.initialize(low_x, low_y)
    gram, rhs = algebra.moments(x, target, 1.)
    budget = g.Budget.initial(gram, rhs) if mode.startswith("query") else None
    u, v, u32, v32 = x[pool].toarray(), target[pool], low_x[pool].toarray(), low_y[pool]
    times = dict(setup=old.elapsed(start), edit=0., cache=0., audit=0.,
                 endpoint=0., rescore=0., last=0.)
    results = {}
    for n in range(len(pool)+1):
        if n:
            tick = perf_counter_ns()
            state = low.remove(fn, state, u32[n-1:n], v32[n-1:n])
            times["edit"] += old.elapsed(tick)
            tick = perf_counter_ns()
            old.cache_remove(gram, rhs, u[n-1:n], v[n-1:n])
            times["cache"] += old.elapsed(tick)
        if n in old.STEPS:
            results[n] = score_batch(state, gram, rhs, budget, z, endpoint, meta,
                                     mode.endswith("i8"), times)
    times["wall"] = old.elapsed(start)
    return results, times
