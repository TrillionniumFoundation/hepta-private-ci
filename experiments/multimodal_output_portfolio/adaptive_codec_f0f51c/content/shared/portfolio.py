"""Whole-package decisions with one charge per distinct authorized data source."""

import itertools
from dataclasses import dataclass

import numpy as np

BUDGETS = (5, 6, 8, 10)
ARMS = ("supervised", "qvi", "direct")
SEEDS = (17, 71, 131)
GRANTS = (1, 2)
ROUNDING = 64 * np.finfo(float).eps
ACTORS = {
    "train": range(1, 13),
    "validation": range(13, 17),
    "diagnostic": range(17, 25),
}


@dataclass(frozen=True, order=True)
class Action:
    cost: int
    mask: int
    source: tuple


def make_menu():
    actions = []
    for mask in range(4):
        choices = [0] + [g for g in GRANTS if g & mask]
        for assignment in itertools.product(choices, repeat=4):
            cost = 2 * mask + sum(v > 0 for v in assignment)
            actions.append(Action(cost, mask, assignment))
    return tuple(sorted(actions))


MENU = make_menu()
SOURCE = np.array([a.source for a in MENU])
MASK = np.array([a.mask for a in MENU])
COST = np.array([a.cost for a in MENU])
CHANGED = (SOURCE > 0).sum(1)
FEE = COST / 128.0
IV = MENU.index(Action(6, 2, (0, 2, 0, 2)))
I = MENU.index(Action(5, 2, (0, 2, 0, 0)))
V = MENU.index(Action(5, 2, (0, 0, 0, 2)))


def columns(b, mask=None):
    if type(b) is not int or b not in BUDGETS:
        raise ValueError("budget")
    return np.flatnonzero((COST <= b) & ((MASK == mask) if mask is not None else True))


def endpoints(q):
    if (
        q.ndim != 3
        or q.shape[1:] != (3, 4)
        or not np.isfinite(q).all()
        or q.min() < 0
        or q.max() > 1
    ):
        raise ValueError("bad quality table")
    z = q[:, SOURCE, np.arange(4)]
    if z.shape != (len(q), len(MENU), 4):
        raise ArithmeticError("bad output order")
    gross = z.sum(2) / 8 + z.min(2) / 2
    return np.exp(-4 * (gross - FEE))


def select(s, allowed):
    if len(allowed) == 0:
        raise ValueError("no feasible action")
    return allowed[np.argmax(s[:, allowed], 1)]


def at(matrix, j):
    return matrix[np.arange(len(j)), j]


@dataclass(frozen=True)
class Set:
    x: np.ndarray
    d: np.ndarray
    group: np.ndarray

    def subset(self, take):
        return Set(self.x[take], self.d[take], self.group[take])


def read(folder, stage, key, ref):
    with np.load(folder / (stage + "-" + key + ".npz"), allow_pickle=False) as p:
        x = p["z"]
        group = p["actor"]
        q = p["q"]
        if str(p["digest"]) != ref["fits"][key]["weight"]:
            raise ValueError("wrong model")
    actors = np.tile(np.repeat(ACTORS[stage], 60), 2)
    if (
        not np.array_equal(group, actors)
        or x.shape != (len(group), 3, 26)
        or not np.isfinite(x).all()
        or len(q) != len(group)
    ):
        raise ValueError("wrong observations")
    m = endpoints(q)
    if stage != "train":
        baseline = -np.log(m[:, 0].mean()) / 4
        if abs(baseline - ref[stage][key]["base"]["ce"]) > 1e-13:
            raise ValueError("different initial output")
    return Set(x, m[:, [0]] - m, group), m, q


def interaction(q):
    # The score increment from changing both visual items minus both single increments.
    x, y = q[:, 0, 1], q[:, 0, 3]
    u, v = q[:, 2, 1], q[:, 2, 3]
    limit = np.minimum(q[:, 0, 0], q[:, 0, 2])
    lo = np.maximum(np.minimum(x, u), np.minimum(y, v))
    hi = np.minimum(np.minimum(np.maximum(x, u), np.maximum(y, v)), limit)
    cross = np.maximum(0.0, hi - lo) * np.sign(u - x) * np.sign(v - y) / 2
    m = endpoints(q)
    gross = -np.log(m) / 4 + FEE
    actual = gross[:, IV] - gross[:, I] - gross[:, V] + gross[:, 0]
    np.testing.assert_allclose(actual, cross, atol=1e-15, rtol=0)
    extra = (m[:, IV] < m[:, 0]) & (m[:, I] >= m[:, 0]) & (m[:, V] >= m[:, 0])
    return cross, extra


def summarize_interactions(q):
    cross, extra = interaction(q)
    return {
        "n": len(q),
        "positive": int((cross > 0).sum()),
        "negative": int((cross < 0).sum()),
        "both_profitable_neither_single_profitable": int(extra.sum()),
        "mean_gross_interaction": float(cross.mean()),
        "mean_price_saving_vs_two_separate": 4 / 128.0,
    }
