"""Exact conditional ridge, discrete Schur edits, and backpropagation for the identical gate."""
from dataclasses import dataclass
from time import perf_counter_ns

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

from .signals import Q, check, ms

RIDGE = 4.
GATE = .25
METHODS = ("direct", "full_bp", "head_bp")


def augment(x):
    return np.column_stack((x, np.ones(len(x))))


def ridge(z, y):
    gram = z.T @ z
    gram.flat[::len(gram)+1] += RIDGE
    return np.linalg.solve(gram, z.T @ y)


def fixed(z, y):
    w = ridge(z, y)
    error = z @ w-y
    loss = error@error+RIDGE*(w@w)
    return w, float(loss)


def verify_integer(ticks, y, spans, reference):
    """For each feature map the four sources need only supply their integer cross moments."""
    n = len(y)
    check(n == sum(spans) and n*Q*Q < 2**63 and np.abs(ticks).max() <= Q and np.abs(y).max() <= 1)
    matrix = np.column_stack((ticks, np.full(n, Q), y.astype(np.int64)*Q)).astype(np.int64)
    blocks = np.split(matrix, np.cumsum(spans)[:-1])
    moments = [sub[:, :-1].T @ sub for sub in blocks]
    total = sum(moments)
    check(np.array_equal(total, matrix[:, :-1].T @ matrix) and np.array_equal(total, sum(reversed(moments))))
    for i, item in enumerate(moments):
        check(np.array_equal(total-item, sum(moments[:i]+moments[i+1:])))
    a = total.astype(float)/(Q*Q)
    gram = a[:, :-1]+RIDGE*np.eye(len(a))
    w = np.linalg.solve(gram, a[:, -1])
    gap = np.max(np.abs(w-reference))
    check(gap < 1e-8)
    return dict(max_abs_weight_difference=float(gap), bytes_per_source=total.nbytes,
                normal_residual=float(np.max(np.abs(gram @ reference-a[:, -1]))),
                max_int=int(np.abs(total).max()), exact_reversal=True)


@dataclass
class Inputs:
    x: np.ndarray
    previous: np.ndarray
    ema: np.ndarray
    state: np.ndarray

    @classmethod
    def from_views(cls, views, name):
        return cls(*(np.ascontiguousarray(views[k]/Q) for k in ("raw", "lag", "ema", name)))

    def channels(self):
        return self.x, self.previous, self.ema, self.state

    def wide(self, expand):
        return augment(np.column_stack((*self.channels(), self.x*self.state, self.x*self.previous)
                                       if expand else self.channels()))

    def design(self, index):
        return np.column_stack([a[:, index] for a in self.channels()]+[np.ones(len(self.x))])

    def transform(self, gate):
        score = self.x*gate[:, 0]
        for j, v in enumerate((self.previous, self.ema, self.state), 1):
            score += v*gate[:, j]
        score += gate[:, 4]
        p = expit(score, out=score)
        return self.x+p*(self.state-self.x), p


@dataclass
class Fit:
    gate: np.ndarray
    weights: np.ndarray
    curve: list
    report: dict


def origin(batch, y):
    gate = np.zeros((batch.x.shape[1], 5))
    z = augment(.5*(batch.x+batch.state))
    weights, loss = fixed(z, y)
    return gate, z, weights, loss


def objective(batch, y, gate, weights):
    h, _ = batch.transform(gate)
    e = h @ weights[:-1]+weights[-1]-y
    return float(e@e+RIDGE*(weights@weights)+GATE*np.sum(gate*gate))


def directions():
    axes = np.eye(5)
    pairs = np.vstack((axes, axes[0]-axes[1], axes[0]-axes[3]))
    return np.vstack((np.zeros(5), pairs, -pairs))


def schur(z, gram, b, y, j, candidates):
    """Unnormalized ridge gain of a replacement column after eliminating the others."""
    rest = np.arange(len(b)) != j
    cross = z.T @ candidates
    diagonal = np.einsum("ij,ij->j", candidates, candidates)+RIDGE
    rhs = y @ candidates
    residual = np.linalg.solve(gram[np.ix_(rest, rest)], cross[rest])
    scale = diagonal-np.einsum("ij,ij->j", cross[rest], residual)
    check(np.min(scale) >= RIDGE-1e-7)
    numerator = rhs-b[rest] @ residual
    return numerator*numerator/scale, cross, diagonal, rhs


def direct(batch, y):
    start = perf_counter_ns()
    gate, z, w, loss = origin(batch, y)
    curve = [(loss, ms(start))]
    paths = directions()
    changes, drift = [], []
    for step in (2., 1.):
        count = 0
        gram = z.T @ z+RIDGE*np.eye(z.shape[1])
        b = z.T @ y
        for j in range(len(gate)):
            options = gate[j]+step*paths
            values = batch.design(j) @ options.T
            prob = expit(values, out=values)
            candidates = batch.x[:, [j]]+prob*(batch.state[:, [j]]-batch.x[:, [j]])
            reward, cross, diagonal, rhs = schur(z, gram, b, y, j, candidates)
            reward -= GATE*np.einsum("ij,ij->i", options, options)
            best = int(np.argmax(reward))
            if reward[best] > reward[0]+1e-10:
                count += 1
                gate[j] = options[best]
                z[:, j] = candidates[:, best]
                gram[j, :] = gram[:, j] = cross[:, best]
                gram[j, j] = diagonal[best]
                b[j] = rhs[best]
                loss -= float(reward[best]-reward[0])
            curve.append((loss, ms(start)))
        w, exact = fixed(z, y)
        exact += GATE*float(np.sum(gate*gate))
        changes.append(count)
        drift.append(abs(float(exact)-loss))
        check(drift[-1] < 1e-6)
        loss = float(exact)
        curve.append((loss, ms(start)))
    return Fit(gate, w, curve, dict(ms=ms(start), updates=changes, error=max(drift),
                                    evaluated=2*len(gate)*len(paths)))


def backprop(batch, y, flat, eliminate):
    d = batch.x.shape[1]
    gate = flat[:5*d].reshape(d, 5)
    h, p = batch.transform(gate)
    z = augment(h)
    weights = ridge(z, y) if eliminate else flat[5*d:]
    e = z @ weights-y
    loss = (e@e+RIDGE*(weights@weights)+GATE*np.sum(gate*gate))
    # Backpropagate through the hidden sigmoid. At an exact ridge solution dL/dw = 0.
    adj = p*(1-p)*(batch.state-batch.x)*weights[:-1]*e[:, None]
    derivative = np.column_stack([np.einsum("ij,ij->j", adj, v) for v in batch.channels()]
                                 +[adj.sum(axis=0)])
    derivative = 2.*(derivative+GATE*gate).ravel()
    if not eliminate:
        derivative = np.r_[derivative, 2.*(z.T @ e+RIDGE*weights)]
    return float(loss), derivative, weights


def bp(batch, y, eliminate):
    start = perf_counter_ns()
    gate, _, w, initial = origin(batch, y)
    curve = [(initial, ms(start))]
    x0 = gate.ravel() if eliminate else np.r_[gate.ravel(), w]
    last = {}

    def fun(v):
        loss, grad, weights = backprop(batch, y, v, eliminate)
        last.update(x=v.copy(), weights=weights.copy(), loss=loss)
        return loss, grad

    def progress(v):
        check(np.array_equal(last["x"], v))
        curve.append((last["loss"], ms(start)))

    result = minimize(fun, x0, method="L-BFGS-B", jac=True, callback=progress,
                      options=dict(maxiter=50, ftol=1e-11, gtol=1e-8))
    if not np.array_equal(last["x"], result.x):
        fun(result.x)
    gate = result.x[:gate.size].reshape(gate.shape)
    cost = ms(start)
    curve.append((last["loss"], cost))
    return Fit(gate, last["weights"], curve, dict(ms=cost, converged=bool(result.success),
                                                 iterations=result.nit, evaluations=result.nfev,
                                                 terminal=int(result.status),
                                                 gradient_max=float(np.max(np.abs(result.jac)))))


def timed(batch, y):
    methods = dict(direct=lambda: direct(batch, y), full_bp=lambda: bp(batch, y, False),
                   head_bp=lambda: bp(batch, y, True))
    trials = {k: [] for k in METHODS}
    for i in range(3):
        for k in METHODS[i:]+METHODS[:i]:
            fit = methods[k]()
            score = objective(batch, y, fit.gate, fit.weights)
            check(abs(score-fit.curve[-1][0]) < 1e-6)
            if trials[k]:
                head = trials[k][0]
                check(np.allclose(head.weights, fit.weights, rtol=0., atol=1e-8))
            trials[k].append(fit)
    ranks = {k: sorted(fits, key=lambda f: f.report["ms"]) for k, fits in trials.items()}
    initial = ranks["direct"][0].curve[0][0]
    best = min(values[1].curve[-1][0] for values in ranks.values())
    threshold = initial-.9*(initial-best)
    info = dict(initial=initial, target=threshold)
    final = {}
    for k, values in ranks.items():
        result = final[k] = values[1]
        when = [next((t for loss, t in v.curve if loss <= threshold), None) for v in values]
        info[k] = dict(result.report, loss=result.curve[-1][0], timing_ms=[v.report["ms"] for v in values],
                       comparable_ms=float(np.median(when)) if all(t is not None for t in when) else None)
    return final, info
