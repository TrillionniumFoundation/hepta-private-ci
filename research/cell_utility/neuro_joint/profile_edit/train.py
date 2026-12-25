"""Process CPU and elapsed clocks plus actual work counters for all competitors."""
from dataclasses import dataclass
from time import perf_counter_ns, process_time_ns

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

from ..amplitude import optimizer as opt
from ..amplitude.signals import check
from .groups import Groups

OLD = 5407.748134030447
METHODS = ("raw_direct", "pooled_direct", "refine", "raw_bp", "raw_head", "pooled_bp",
           "pooled_head", "pooled_long", "join", "expand", "lag", "raw_tie", "pooled_tie")


def mark():
    return perf_counter_ns(), process_time_ns()


def duration(start):
    return dict(wall_ms=(perf_counter_ns()-start[0])/1e6, cpu_ms=(process_time_ns()-start[1])/1e6)


class Counter:
    def __init__(self):
        self.start = mark()
        self.count = dict(full_forward=0, backward=0, sigmoids=0, column_candidates=0,
                          ridge=0, gram_solves=0, refreshes=0, visits=0, refreshed_scalars=0)
        self.parts = {}
        self.curve = []

    def part(self, stage, start):
        t = duration(start)
        pair = self.parts.setdefault(stage, dict(wall_ms=0., cpu_ms=0.))
        for k in t:
            pair[k] += t[k]

    def step(self, loss):
        self.curve.append(dict(loss=float(loss), **duration(self.start), **self.count))

    def finish(self, gate, w, **extra):
        report = dict(total=duration(self.start), loss=self.curve[-1]["loss"], stages=self.parts,
                      work=self.count, **extra)
        return Fit(gate, w, report, self.curve)


@dataclass
class Fit:
    gate: object
    w: np.ndarray
    report: dict
    curve: list

    def first(self, target):
        return next((p for p in self.curve if p["loss"] <= target), None)


def menu(refined):
    base = opt.directions()
    if not refined:
        return base
    axis = np.eye(5)
    other = np.array([axis[2]-axis[3], np.ones(5), axis[1]+axis[2]+axis[3]])
    other /= np.linalg.norm(other, axis=1)[:, None]
    return np.vstack((base, other, -other))


def reward(gram, b, j, cross, diagonal, rhs):
    keep = np.arange(len(b)) != j
    correction = np.linalg.solve(gram[np.ix_(keep, keep)], cross[keep])
    scale = diagonal-np.einsum("ij,ij->j", cross[keep], correction)
    check(np.min(scale) >= opt.RIDGE-1e-7)
    numerator = rhs-b[keep] @ correction
    return numerator*numerator/scale


def direct(batch, y, pooled, refined, resolve=False, diagnostic=False):
    log = Counter()
    work = log.count
    if pooled or diagnostic:
        tick = mark()
        groups = Groups(batch, y)
        log.part("group", tick)
    gate, z, w, loss = opt.origin(batch, y)
    work.update(full_forward=1, ridge=1)
    log.step(loss)
    paths = menu(refined)
    visits, drift = [], []
    ties = 0
    discrepancy = dict(max_score_gap=0., differing_argmax=0, max_column_gap=0.)
    initial = float(loss)
    for step in ((2., 1., .5, .25, .125) if refined else (2., 1.)):
        tick = mark()
        gram = z.T @ z+opt.RIDGE*np.eye(z.shape[1])
        b = z.T @ y
        log.part("fresh_gram", tick)
        accepted = 0
        for j in range(len(gate)):
            options = gate[j]+step*paths
            if pooled:
                bucket = groups.buckets[j]
                if not len(bucket.rows):
                    continue
                tick = mark()
                # Exact design sums must reflect all accepted earlier edits in this sweep.
                context = bucket.gather @ z
                log.part("refresh", tick)
                work["refreshes"] += 1
                work["visits"] += len(bucket.rows)
                work["refreshed_scalars"] += context.size
                tick = mark()
                values = bucket.evaluate(options)
                cross, diag, rhs = bucket.moments(context, values, gram, b, j)
            else:
                tick = mark()
                values = batch.design(j) @ options.T
                prob = expit(values, out=values)
                values = batch.x[:, [j]]+prob*(batch.state[:, [j]]-batch.x[:, [j]])
                cross = z.T @ values
                diag = np.einsum("ij,ij->j", values, values)+opt.RIDGE
                rhs = y @ values
            log.part("candidates", tick)
            work["sigmoids"] += values.size
            work["column_candidates"] += len(options)
            tick = mark()
            scores = reward(gram, b, j, cross, diag, rhs)
            scores -= opt.GATE*np.einsum("ij,ij->i", options, options)
            best = int(np.argmax(scores))
            if diagnostic:
                bucket = groups.buckets[j]
                if len(bucket.rows):
                    cmp_values = bucket.evaluate(options)
                    matrices = bucket.moments(bucket.gather @ z, cmp_values, gram, b, j)
                    cmp_scores = reward(gram, b, j, *matrices)-opt.GATE*np.einsum("ij,ij->i", options, options)
                    other = int(np.argmax(cmp_scores))
                    discrepancy["max_score_gap"] = max(discrepancy["max_score_gap"],
                                                        float(np.max(np.abs(cmp_scores-scores))))
                    if other != best:
                        discrepancy["differing_argmax"] += 1
                        discrepancy["max_column_gap"] = max(discrepancy["max_column_gap"],
                                                             float(np.max(np.abs(values[:, best]-values[:, other]))))
            if resolve:
                tied = np.flatnonzero(scores[best]-scores <= 1e-8)
                ties += int(len(tied) > 1)
                best = int(tied[0])
            work["gram_solves"] += 1
            log.part("schur", tick)
            if scores[best] > scores[0]+1e-10:
                tick = mark()
                gate[j] = options[best]
                if pooled:
                    z[bucket.rows, j] = values[bucket.lookup, best]
                else:
                    z[:, j] = values[:, best]
                gram[:, j] = gram[j, :] = cross[:, best]
                gram[j, j] = diag[best]
                b[j] = rhs[best]
                # Include materializing the readout. Every accepted checkpoint is usable.
                w = np.linalg.solve(gram, b)
                work["ridge"] += 1
                loss -= float(scores[best]-scores[0])
                check(abs(loss-(y@y-w@b+opt.GATE*np.sum(gate*gate))) < 1e-6)
                accepted += 1
                log.part("replace", tick)
                log.step(loss)
        tick = mark()
        w, exact = opt.fixed(z, y)
        work["ridge"] += 1
        exact += opt.GATE*float(np.sum(gate*gate))
        drift.append(abs(exact-loss))
        check(drift[-1] < 1e-6)
        loss = float(exact)
        log.part("resolve", tick)
        log.step(loss)
        visits.append(dict(log.curve[-1], updates=accepted))
    return log.finish(gate, w, initial=initial, rounds=visits, max_drift=max(drift),
                      ties=ties if resolve else None, diagnostic=discrepancy if diagnostic else None)


def bp(batch, y, pooled, reduced, steps):
    log = Counter()
    work = log.count
    if pooled:
        tick = mark()
        groups = Groups(batch, y)
        log.part("group", tick)
    gate, _, w, initial = opt.origin(batch, y)
    work.update(full_forward=1, ridge=1)
    log.step(initial)
    flat = gate.ravel() if reduced else np.r_[gate.ravel(), w]
    last = {}

    def fn(point):
        if pooled:
            loss, grad, weights = groups.backprop(y, point, reduced)
            work["sigmoids"] += len(groups.features)
        else:
            loss, grad, weights = opt.backprop(batch, y, point, reduced)
            work["sigmoids"] += batch.x.size
        work["full_forward"] += 1
        work["backward"] += 1
        work["ridge"] += int(reduced)
        last.update(weights=weights.copy(), x=point.copy(), loss=loss)
        return loss, grad

    def accepted(point):
        check(np.array_equal(last["x"], point))
        log.step(last["loss"])

    result = minimize(fn, flat, method="L-BFGS-B", jac=True, callback=accepted,
                      options=dict(maxiter=steps, ftol=1e-11, gtol=1e-8))
    if not np.array_equal(result.x, last["x"]):
        fn(result.x)
    log.step(last["loss"])
    return log.finish(result.x[:gate.size].reshape(gate.shape), last["weights"], initial=initial,
                      iterations=int(result.nit), converged=bool(result.success),
                      first_step=log.curve[1], gradient_max=float(np.max(np.abs(result.jac))))


def linear(batch, y, method):
    log = Counter()
    z = opt.augment(batch.previous) if method == "lag" else batch.wide(method == "expand")
    w, loss = opt.fixed(z, y)
    log.count.update(full_forward=1, ridge=1)
    log.step(loss)
    return log.finish(None, w)


def train(batch, y, name):
    if name in ("raw_direct", "pooled_direct", "refine"):
        return direct(batch, y, name != "raw_direct", name == "refine")
    if name in ("raw_tie", "pooled_tie"):
        return direct(batch, y, name == "pooled_tie", False, resolve=True)
    if name in ("join", "expand", "lag"):
        return linear(batch, y, name)
    check(name in METHODS)
    return bp(batch, y, name.startswith("pooled"), not name.endswith("_bp"),
              200 if name == "pooled_long" else 50)
