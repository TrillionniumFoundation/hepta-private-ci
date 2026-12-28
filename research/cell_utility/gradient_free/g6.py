"""Nearest feasible vote constraints, followed by exact weighted regression."""
import numpy as np

import hybrid as h
from . import g1, g4, g5

VARIANTS = ("union", "two", "intersection")
VOTES = dict(zip(VARIANTS, (1, 2, 4), strict=True))
WIDTH = 4


def project(scores, y, votes):
    """The subset needing the fewest squared moves is sorted independently per row."""
    if not 1 <= votes <= WIDTH or scores.shape != (*y.shape, WIDTH):
        raise ValueError("bad voting dimensions")
    order = np.argsort(scores, axis=2, kind="stable")
    ranks = np.empty_like(order)
    np.put_along_axis(ranks, order, np.arange(WIDTH), axis=2)
    positive = y[:, :, None] == 1.
    keep = (positive & (ranks >= WIDTH-votes)) | (~positive & (ranks < WIDTH-votes+1))
    return np.where(keep, np.where(positive, np.maximum(scores, 1.), np.minimum(scores, -1.)), scores)


def balance(y, votes):
    count = y.sum(axis=0)
    if np.any(count <= 0.) or np.any(count >= len(y)):
        raise ValueError("each output needs both labels")
    ratio = (len(y)-count)*(WIDTH-votes+1)/(count*votes)
    weights = np.where(y == 1., ratio, 1.)
    return weights / weights.mean(axis=0)


def directions(x, y, seed, variant, steps=24, history=None):
    votes = VOTES[variant]
    n, k = y.shape
    d = x.shape[1]
    weights = balance(y, votes)
    gram = np.stack([x.T @ (x*w[:, None])+h.RIDGE*np.eye(d) for w in weights.T])
    rng = g1.init(x, y, seed)[0]
    b = rng.normal(scale=1/np.sqrt(d), size=(d, k*WIDTH))
    signal = (x @ b).reshape(n, k, WIDTH)
    target = project(signal, y, votes)
    for t in range(steps):
        rhs = x.T @ (weights[:, :, None]*target).reshape(n, k*WIDTH)
        solved = np.linalg.solve(gram, rhs.reshape(d, k, WIDTH).transpose(1, 0, 2))
        b = solved.transpose(1, 0, 2).reshape(d, k*WIDTH)
        if t+1 < steps or history is not None:
            signal = (x @ b).reshape(n, k, WIDTH)
            target = project(signal, y, votes)
            if history is not None:
                history.append(float(np.sum(weights[:, :, None]*(signal-target)**2)
                                     + h.RIDGE*np.sum(b*b)))
    return b


def dictionary(x, y, seed, variant):
    base = g4.dictionary(x, y, seed, "P")
    global_code = g5.projection(x, 2*y-1)
    local_code = directions(x, y, seed, variant)
    combined = np.column_stack((global_code, local_code))
    return np.column_stack((base, .7*combined, 1.5*combined, 3.*combined))
