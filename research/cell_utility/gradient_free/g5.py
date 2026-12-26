"""Label margin interval targets. No residual from the output of the network."""
from itertools import combinations

import numpy as np

import hybrid as h
from . import g1, g4

VARIANTS = ("D", "E", "L")


def subgroups(x, ids, rng):
    parts = [ids]
    for _ in range(2):
        children = []
        for indices in parts:
            if len(indices) < 2:
                continue
            rows = x[indices]
            a = rows[rng.integers(len(rows))]
            b = rows[np.sum((rows-a)**2, axis=1).argmax()]
            for _ in range(5):
                left = (rows-.5*(a+b)) @ (a-b) >= 0
                if np.all(left) or not np.any(left):
                    break
                a, b = rows[left].mean(axis=0), rows[~left].mean(axis=0)
            if np.any(left) and not np.all(left):
                children.extend([indices[left], indices[~left]])
        parts = children
        yield from children


def codebook(x, y, seed, variant):
    rng = g1.init(x, y, seed)[0]
    k = y.shape[1]
    left, right = np.triu_indices(k, 1)
    codes = [2*y-1]
    if variant == "D":
        codes.append(y[:, left]-y[:, right])
    elif variant == "E":
        codes.append(2*(y[:, left]+y[:, right])-1)
        # Fix the sign of the first label to avoid opposite copies on ten classes.
        subsets = list(combinations(range(1, k), k//2-1))
        chosen = rng.choice(len(subsets), min(48, len(subsets)), replace=False)
        table = -np.ones((k, len(chosen)))
        for j, i in enumerate(chosen):
            table[[0, *subsets[i]], j] = 1.
        codes.append(y @ table)
    elif variant == "L":
        for j in range(k):
            rows = np.flatnonzero(y[:, j])
            for part in subgroups(x[:, :-1], rows, rng):
                target = y[:, j]-1
                target[part] = 1
                codes.append(target)
    else:
        raise ValueError("unknown variant")
    return np.column_stack(codes)


def projection(x, codes, steps=16, history=None):
    """Alternate nearest feasible intervals and exact ridge regression."""
    lower = np.where(codes > 0, 1., -np.inf)
    upper = np.where(codes < 0, -1., np.inf)
    gram = x.T @ x + h.RIDGE*np.eye(x.shape[1])
    target = codes
    for t in range(steps):
        b = np.linalg.solve(gram, x.T @ target)
        if t+1 < steps or history is not None:
            signal = x @ b
            target = np.clip(signal, lower, upper)
            if history is not None:
                history.append(float(np.sum((signal-target)**2)+h.RIDGE*np.sum(b*b)))
    return b


def dictionary(x, y, seed, variant):
    base = g4.dictionary(x, y, seed, "P")
    directions = projection(x, codebook(x, y, seed, variant))
    return np.column_stack((base, .7*directions, 1.5*directions, 3.*directions))
