"""Cross-fitting uses only the sixteen support dialogues; shrink on clipped probabilities."""
from dataclasses import dataclass

import numpy as np

from ..hierarchy.clusters import distances, finish, local_factors
from ..links import summaries
from ..samples import check
from .panels import G

GATES = ("sparse", "nearest_shrink", "hard", "fixed_group")
REG = .001
THRESHOLD = .001


@dataclass
class Fold:
    profile: np.ndarray
    rhs: np.ndarray
    factors: list
    holdout: list


def prepare(targets, training_columns, held_columns):
    own, rows = [], []
    for panel in targets.values():
        own.append(summaries(panel.local[:, training_columns], panel.data))
        for block in panel.local[:, held_columns]:
            samples = [panel.data[i] for i in block]
            x = np.vstack([a for a, _ in samples])
            y = np.concatenate([b for _, b in samples])
            weight = np.concatenate([np.full(len(b), 1/(16*len(b))) for _, b in samples])
            rows.append((x, y, weight))
    gram, rhs, profile = (np.concatenate([getattr(item, key) for item in own])
                          for key in ("gram", "rhs", "profile"))
    return Fold(profile, rhs, local_factors(gram), rows)


def folds(targets):
    partition = np.arange(16)
    return [prepare(targets, np.flatnonzero(partition//4 != i), np.flatnonzero(partition//4 == i))
            for i in range(4)]


def moments(p, q, y, weight):
    gap = q - p
    return gap @ (weight*(y-p)), (gap**2) @ weight


def decide(h, g, choice):
    """h and g contain thirteen fixed groups and one cross-fitted nearest-centroid route."""
    n = len(h)
    check(h.shape == g.shape == (n, G+1) and (g >= 0).all(), "moments")
    alpha = np.clip(h/(g + REG), 0., 1.)
    normal = 2*alpha*h - (g+REG)*alpha**2
    raw = 2*h - g
    identity = np.arange(n)
    best = np.argmax(normal[:, :G], axis=1)
    hard = np.argmax(raw[:, :G], axis=1)
    indices = np.stack([best, choice, hard, choice], axis=1)
    coeff = np.ones((n, len(GATES)))
    coeff[:, 0] = alpha[identity, best] * (normal[identity, best] > THRESHOLD)
    coeff[:, 1] = alpha[:, -1] * (normal[:, -1] > THRESHOLD)
    coeff[:, 2] = raw[identity, hard] > 0
    # Use the same held-out routing rule in both nearest-centroid variants.
    columns = np.stack([best, np.full(n, G), hard, np.full(n, G)], axis=1)
    predicted = 2*coeff*h[identity[:, None], columns] - coeff**2*g[identity[:, None], columns]
    return indices, coeff, predicted, raw[:, :G]


def calibrate(parts, parents, full_choice, route):
    n = len(full_choice)
    h = np.zeros((n, G+1))
    g = np.zeros_like(h)
    for fold in parts:
        heads = finish(fold.factors, fold.rhs, parents)
        nearest = route(fold.profile)
        for i, (x, y, w) in enumerate(fold.holdout):
            pred = np.clip(heads[:, i] @ x.T, 0, 1)
            u, v = moments(pred[0], pred[1:], y, w)
            h[i, :G] += u
            g[i, :G] += v
            h[i, -1] += u[nearest[i]]
            g[i, -1] += v[nearest[i]]
    return decide(h, g, full_choice)
