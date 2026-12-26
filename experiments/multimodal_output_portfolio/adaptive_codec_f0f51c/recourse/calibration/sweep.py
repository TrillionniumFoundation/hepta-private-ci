"""Optimize one dyadic score offset against actual discrete four-output decisions."""

from dataclasses import dataclass

import numpy as np
from blend_rule import sample_weights
from outcome import utility
from policy_tree import AT, FROM, MENU, PRICE, Tree
from recursive_value import TAU, estimate, routing, transform

DEN = 4096
TOL = 1e-12
GOALS = ("text", "fixed", "joint")


def classify(logits, allowed, c, k):
    if (
        logits.shape != (len(logits), 5, 9)
        or logits.dtype != np.float64
        or not np.isfinite(logits).all()
        or allowed.shape != (len(logits), 9)
        or allowed.dtype != np.bool_
        or not allowed.any(1).all()
        or type(c) is not int
        or not 0 <= c < 9
        or type(k) is not int
        or abs(k) > DEN
    ):
        raise ValueError("invalid scores")
    shifted = logits.copy()
    shifted[..., c] += k / DEN
    return np.where(allowed[:, None, :], shifted, -np.inf).argmax(-1)


def events(logits, allowed, target, c, bound=DEN):
    """First winning integer in the closed search interval. Sentinels have zero jump."""
    x = np.where(allowed[:, None, :], logits, -np.inf)
    x[..., c] = -np.inf
    rival = x.argmax(2)
    other = x.max(2)
    sign = (target[:, None] == c).astype(int) - (target[:, None] == rival).astype(int)
    lo = np.full_like(rival, -bound - 1)
    hi = np.full_like(rival, bound + 1)
    while np.max(hi - lo) > 1:
        mid = (hi + lo) // 2
        score = logits[..., c] + mid / DEN
        win = (score > other) | ((score == other) & (c < rival))
        active = hi - lo > 1
        lo = np.where(active & ~win, mid, lo)
        hi = np.where(active & win, mid, hi)
    sign *= allowed[:, c, None] & (hi > -bound) & (hi <= bound)
    return hi, sign


def optimal(grid, p):
    """Vectorized real-valued feedback envelope. Capture stop, no-read and both outcomes."""

    def solve(path, states):
        segment = grid[:, states, :]
        best = segment.sum(1)[:, AT[path]].max(1)
        for g in (1, 2):
            if g not in path:
                child = path + (g,)
                direct = solve(child, states)
                price = p[list(states)].sum() * PRICE
                a = tuple(z for z in states if not z & g)
                b = tuple(z for z in states if z & g)
                read = solve(child, a) + solve(child, b) - price
                best = np.maximum(best, np.maximum(read, direct))
        return best

    return solve((), tuple(range(4)))


def jump_panel(grades):
    fake = grades.copy()
    fake[..., 0] = 1.0
    up = utility(fake)
    fake[..., 0] = 0.0
    down = utility(fake)
    return up - down


@dataclass
class Problem:
    law: object
    logits: np.ndarray
    allowed: np.ndarray
    target: np.ndarray
    grades: np.ndarray
    original: tuple[Tree, ...]

    def __post_init__(self):
        n = len(self.law.actor)
        if (
            self.target.shape != (n,)
            or self.target.dtype.kind not in "ui"
            or self.target.min() < 0
            or self.target.max() >= 9
            or len(self.logits) != n
            or not self.allowed[np.arange(n), self.target].all()
        ):
            raise ValueError("target")
        np.testing.assert_array_equal(self.grades[..., 0], self.hits(0, 0))
        self.table = estimate(self.law, utility(self.grades))
        if self.table.mass.min() <= 0:
            raise ValueError("unsupported root")
        self.impact = jump_panel(self.grades)
        self.weight = sample_weights(self.law.actor)
        self.act, self.bits = routing(self.original)
        choose = self.act[self.law.b, self.law.z]
        self.source = FROM[choose, 0]
        self.base_acc = self.weight @ self.grades[np.arange(n), self.source, 0]

    def hits(self, c, k):
        return classify(self.logits, self.allowed, c, k) == self.target[:, None]

    def apply(self, c, k):
        out = self.grades.copy()
        out[..., 0] = self.hits(c, k)
        return out

    def curves(self, c, bound=DEN):
        if (
            type(c) is not int
            or not 0 <= c < 9
            or type(bound) is not int
            or not 1 <= bound <= DEN
        ):
            raise ValueError("search range")
        hi, sgn = events(self.logits, self.allowed, self.target, c, bound)
        rows = np.arange(len(hi))
        acc = np.zeros(2 * bound + 3)
        np.add.at(
            acc, hi[rows, self.source] + bound, self.weight * sgn[rows, self.source]
        )
        acc = np.cumsum(acc)[: 2 * bound + 1]
        result = np.zeros((3, 2 * bound + 1))
        result[0] = self.base_acc + (acc - acc[bound])
        cond = self.table.conditional
        for b in range(4):
            selected = (self.law.b == b)[:, None] & (sgn != 0)
            ix, node = np.nonzero(selected)
            points = np.unique(np.r_[-bound, hi[ix, node]])
            bins = np.searchsorted(points, hi[ix, node])
            delta = np.zeros((len(points), 4, len(MENU)))
            for t in range(5):
                subset = node == t
                i = ix[subset]
                actions = np.flatnonzero(FROM[:, 0] == t)
                change = (self.weight[i] * sgn[i, t])[:, None] * self.impact[
                    i[:, None], actions
                ]
                np.add.at(
                    delta, (bins[subset, None], self.law.z[i, None], actions), change
                )
            np.cumsum(delta, axis=0, out=delta)
            delta -= delta[np.searchsorted(points, 0, side="right") - 1].copy()
            delta = (delta + TAU * delta.mean(1, keepdims=True)) / (1 + TAU)
            q = self.table.q[b] + delta / self.table.mass[b, :, None]
            values = cond[b, :, None] * transform(q, 1)
            hold = values[:, np.arange(4), self.act[b]].sum(1) - PRICE * (
                cond[b] @ self.bits[b]
            )
            flex = optimal(values, cond[b])
            pos = (
                np.searchsorted(points, np.arange(-bound, bound + 1), side="right") - 1
            )
            result[1:] += self.table.p[b] * transform(np.stack((hold, flex))[:, pos], 1)
        return result

    def search(self, bound=DEN):
        lines = np.stack([self.curves(c, bound) for c in range(9)])
        if not np.isfinite(lines).all() or (lines[:, 2] < lines[:, 1] - 1e-14).any():
            raise ArithmeticError("invalid optimum")
        chosen = {}
        for j, goal in enumerate(GOALS):
            v = lines[:, j]
            best = float(v.max())
            c, t = np.nonzero(v >= best - TOL)
            k = t - bound
            a = np.lexsort((c, k, abs(k)))[0]
            chosen[goal] = {
                "class": int(c[a]),
                "k": int(k[a]),
                "max": best,
                "value": float(v[c[a], t[a]]),
                "near": len(k),
                "scores": lines[c[a], :, t[a]].tolist(),
            }
        return chosen, lines
