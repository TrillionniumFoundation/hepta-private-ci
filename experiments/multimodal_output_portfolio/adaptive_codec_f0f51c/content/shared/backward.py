"""Nested grouped policy evaluation. Neither targets nor actor IDs enter deployed policies."""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from calibrate import Model, fit
from portfolio import BUDGETS, COST, GRANTS, MASK, MENU, ROUNDING, at, columns, select

N = len(MENU)
CAPS = tuple(b for b in BUDGETS if b >= 6)


def child_x(root, paid):
    return np.concatenate([root, paid], 1)


def both_x(root, g, first, second):
    if g not in GRANTS:
        raise ValueError("unknown first grant")
    return np.concatenate([root, first, second] if g == 1 else [root, second, first], 1)


def stage_two(law, root, g, first, second, b):
    return select(law(both_x(root, g, first, second)), columns(b, 3))


def stage_one(law, root, g, first, b):
    scores = law(child_x(root, first))
    j = select(scores, columns(b, g))
    more = np.zeros(len(j), dtype=bool)
    if b in CAPS:
        more = scores[:, N + CAPS.index(b)] > at(scores, j) + ROUNDING
    return j, more


def tail(one, two, root, g, first, read_other, b):
    decision, more = stage_one(one, root, g, first, b)
    if more.any():
        decision[more] = stage_two(two, root[more], g, first[more], read_other(more), b)
    return decision


@dataclass(frozen=True)
class Controller:
    start: Model
    one: dict
    two: Model

    def plan(self, initial, b, feedback):
        score = self.start(initial)
        if not feedback:
            choice = select(score, columns(b))
            return np.where(at(score, choice) > ROUNDING, choice, 0)
        slot = N + BUDGETS.index(b) * 2
        values = score[:, slot : slot + 2]
        g = values.argmax(1)
        return np.where(at(values, g) > ROUNDING, g + 1, 0)

    def execute(self, z, b):
        initial = z[:, 0]
        order = self.plan(initial, b, True)
        out = np.zeros(len(initial), dtype=int)
        for g in GRANTS:
            indices = np.flatnonzero(order == g)
            if not len(indices):
                continue

            def buy_other(which, selected=indices, channel=3 - g):
                return z[selected[which], channel]

            out[indices] = tail(
                self.one[g], self.two, initial[indices], g, z[indices, g], buy_other, b
            )
        if (
            np.any(COST[out] > b)
            or np.any((MASK[out] & order) != order)
            or np.any((order == 0) != (out == 0))
        ):
            raise ArithmeticError("illegal decision")
        return out, order


def learn(data, *, fold=None):
    if fold is None:
        fold = (data.group - 1) // 2
    if fold.shape != data.group.shape or any(
        np.unique(fold[data.group == g]).size != 1 for g in np.unique(data.group)
    ):
        raise ValueError("each speaker must belong to one fold")
    if not np.array_equal(np.unique(fold), np.arange(6)):
        raise ValueError("six training folds required")
    blocks = tuple(range(6))

    def rows(exclude):
        return ~np.isin(fold, list(exclude))

    @lru_cache(None)
    def pair(exclude):
        use = rows(exclude)
        return fit(data.x[use].reshape(use.sum(), -1), data.d[use], 1.0)

    @lru_cache(None)
    def realized(exclude):
        # All held predictions of the two-grant action, made without that fold
        # and without the outer evaluation fold. Paid order cannot alter the digits.
        y = np.full((len(fold), len(CAPS)), np.nan)
        for held in blocks:
            if held in exclude:
                continue
            take = fold == held
            omit = exclude | frozenset([held])
            s = pair(omit)(data.x[take].reshape(take.sum(), -1))
            for k, b in enumerate(CAPS):
                choice = select(s, columns(b, 3))
                y[take, k] = at(data.d[take], choice)
        if not np.isfinite(y[rows(exclude)]).all():
            raise ValueError("missing nested labels")
        return y

    @lru_cache(None)
    def single(exclude, g):
        use = rows(exclude)
        x = child_x(data.x[use, 0], data.x[use, g])
        y = np.column_stack((data.d[use], realized(exclude)[use]))
        return fit(x, y, 1.0)

    earned = np.full((len(fold), len(BUDGETS) * 2), np.nan)
    for held in blocks:
        omit = frozenset([held])
        take = fold == held
        x = data.x[take]
        for g in GRANTS:
            for bi, b in enumerate(BUDGETS):

                def buy(which, batch=x, channel=3 - g):
                    return batch[which, channel]

                act = tail(single(omit, g), pair(omit), x[:, 0], g, x[:, g], buy, b)
                earned[take, bi * 2 + g - 1] = at(data.d[take], act)
    if not np.isfinite(earned).all():
        raise ValueError("missing root labels")
    law = fit(data.x[:, 0], np.column_stack((data.d, earned)), 1.0)
    all_rows = frozenset()
    model = Controller(law, {g: single(all_rows, g) for g in GRANTS}, pair(all_rows))
    if (pair.cache_info().misses, single.cache_info().misses) != (22, 14):
        raise ValueError("fold coverage")
    return model
