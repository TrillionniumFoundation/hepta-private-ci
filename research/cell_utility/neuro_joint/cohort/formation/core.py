"""No names or source labels enter the edge optimizer or scoring interventions."""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import cho_factor, cho_solve

from ..samples import check

SEED = 26122913
REG = .5
POOLS = (13, 26, 52)
EPS = 1e-9
DIRECT = ("pair", "random", "permuted", "greedy", "all_parents", "global_b",
          "global_full", "cool_b", "cool_full", "local", "same_half")
ARMS = DIRECT + ("pooled",)


@dataclass
class Design:
    x: np.ndarray
    offset: np.ndarray
    operator: np.ndarray
    y: np.ndarray
    w: np.ndarray
    clock: np.ndarray

    def predict(self, heads):
        """Heads have shape [condition, parent, dimension]."""
        raw = heads.reshape(-1, heads.shape[-1]) @ self.operator.T
        return np.clip(raw.reshape(*heads.shape[:-1], -1) + self.offset, 0., 1.)


def design(gram, rhs, sequence, online):
    """Cache the causal map from ANY fixed prior to each step. No outcomes from this block."""
    identity = np.eye(len(rhs))
    c = cho_solve(cho_factor(gram+REG*identity), identity)
    b = c @ rhs
    xs, offset, op, labels, weights, clock = [], [], [], [], [], []
    for t, (x, y) in enumerate(sequence):
        raw = x @ b
        z = x @ c
        xs.append(x)
        offset.append(raw)
        op.append(REG*z)
        # Now the entire dialogue has completed. Weights are for evaluation only.
        labels.append(y)
        weights.append(np.full(len(y), 1/(len(y)*len(sequence))))
        clock.append(np.full(len(y), 64/(64+t)))
        if online:
            k = cho_solve(cho_factor(len(y)*np.eye(len(y)) + z @ x.T), z)
            b = b+(y-raw) @ k
            c = c-z.T @ k
            c = (c+c.T)/2
    return Design(*(np.concatenate(items) for items in (xs, offset, op, labels, weights, clock)))


def select(prediction, y, weights):
    """Exhaustive two-parent search by residual Gram matrix. Tie order is lexicographic."""
    residual = prediction-y
    gram = (residual*weights) @ residual.transpose(0, 2, 1)
    left, right = np.triu_indices(prediction.shape[1], 1)
    diag = np.diagonal(gram, axis1=1, axis2=2)
    cost = (diag[:, left]+diag[:, right]+2*gram[:, left, right])/4
    pick = cost.argmin(axis=1)
    best = np.stack([left[pick], right[pick]], axis=1)
    naive = np.sort(np.argsort(diag, kind="stable")[:, :2], axis=1)
    expected = cost.mean(axis=1)
    rows = np.arange(len(best))
    return best, naive, expected-cost[rows, pick]


def gather(values, pair):
    run = np.arange(len(values))
    return .5*(values[run, pair[:, 0]]+values[run, pair[:, 1]])


def decompose(prediction, y, edges, own):
    """Return expected row-wise squared errors under each exact degree-two intervention."""
    size = prediction.shape[1]
    mean = prediction.mean(axis=1)
    var = ((prediction-mean[:, None])**2).mean(axis=1)
    flat = (mean-y)**2
    random = flat + ((size-2)/(2*(size-1)))*var
    pairs = .5*(prediction[np.arange(len(prediction))[:, None], edges[:, :, 0]]+
                prediction[np.arange(len(prediction))[:, None], edges[:, :, 1]])
    loss = (pairs-y)**2
    current = loss[:, own]
    wrong = (loss.sum(axis=1)-current)/(loss.shape[1]-1)
    return current, random, wrong, flat


def score_source(ds, candidates, common, pooled, pair, naive, own, online):
    """Orientation r uses A for discovery and r XOR 1 for fitting."""
    n = len(candidates)
    flip = np.arange(n)^1
    projected = ds.predict(candidates)
    same = gather(projected[:, 1:], pair[:, own])
    z = projected[flip]
    b, parents = z[:, 0], z[:, 1:]
    g = np.repeat(ds.predict(common), 2, axis=0)
    l = np.broadcast_to(np.clip(ds.offset, 0., 1.), b.shape)
    actual, random, wrong, flat = decompose(parents, ds.y, pair, own)
    def cost(p):
        return (p-ds.y)**2
    values = [actual, random, wrong, cost(gather(parents, naive[:, own])), flat, cost(b), cost(g),
              cost(l+ds.clock*(b-l)), cost(l+ds.clock*(g-l)), cost(l), cost(same)]
    if not online:
        direct = np.clip(pooled @ ds.x.T, 0., 1.)
        values.append(cost(np.repeat(direct, 2, axis=0)))
    # Reduce over feedback directions only after computing per-condition losses.
    losses = np.stack(values, axis=1)
    full = losses @ ds.w
    early = ds.w*(ds.clock >= 64/71)
    initial = losses @ (early/early.sum())
    check(np.isfinite(full).all() and np.all(full >= -EPS), "prediction")
    return full, initial
