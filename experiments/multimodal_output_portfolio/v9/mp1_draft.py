"""Use a public four-bit draft and at most two distinct MP1 refinements.

The prior and observation model are known. Before evidence each episode picks
a draft and an action tree on a public menu. Neither the preference realization
nor the four target bits are given to the policy. No production MACs are timed.
"""
from functools import lru_cache
import itertools
import json
import math
import numpy as np

from law_control import BITS, COST, ETA, Model, law, losses, solve

CAP = .03
SENSORS = ((88, 91, 86, 89), (89, 96, 89, 80))
WORDS = tuple(range(16))


@lru_cache(None)
def trees(mask=0):
    plans = [()]
    if mask.bit_count() < 2:
        for j in range(4):
            if mask >> j & 1:
                continue
            plans.extend((j, left, right) for left, right in
                         itertools.product(trees(mask | (1 << j)), repeat=2))
    return tuple(plans)


def leaves(tree, m=0, y=0):
    if not tree:
        yield m, y
        return
    j, left, right = tree
    bit = 1 << j
    yield from leaves(left, m | bit, y)
    yield from leaves(right, m | bit, y | bit)


class Menu:
    squared_mmd = Model.squared_mmd

    def __init__(self, accuracy):
        a = np.array(accuracy) / 100.
        prior, loss = law(), losses()
        self.target = prior.sum(axis=0)
        self.fixed = tuple(i for i in WORDS if i.bit_count() <= 2)
        stop = {}
        for m in self.fixed:
            for y in WORDS:
                if y & ~m:
                    continue
                channel = np.where(BITS[y] == BITS, a, 1 - a)
                mass = prior * np.where(BITS[m], channel, 1.).prod(axis=-1)
                prob, cost = mass.sum(), int(BITS[m] @ COST)
                v = np.zeros((16, 20))
                output = (np.arange(16) & ~m) | y
                v[:, 0] = (mass * np.exp(ETA * (loss[output] + .025 * cost))).sum((1, 2))
                v[WORDS, output + 1] = prob
                v[:, 17] = prob * cost
                v[:, 18] = prob - mass.sum(0)[output]
                v[:, 19] = prob * (m.bit_count() < 2)
                stop[m, y] = v
        self.tables = {
            False: np.stack([sum(stop[m, y] for y in WORDS if not y & ~m)
                             for m in self.fixed], axis=1),
            True: np.stack([sum(stop[s] for s in leaves(t)) for t in trees()], axis=1),
        }
        self.draft = "joint"

    def oracle(self, gradient, feedback):
        table = self.tables[feedback]
        scores = np.einsum("ijk,k->ij", table, gradient)
        if self.draft == "prior":
            # Draw d from the target prior, then select a d-dependent strategy.
            indices = scores.argmin(axis=1)
            return tuple(map(int, indices)), self.target @ table[WORDS, indices]
        if self.draft == "joint":
            i, j = np.unravel_index(scores.argmin(), scores.shape)
        else:
            i = self.draft
            j = scores[i].argmin()
        return (int(i), int(j)), table[i, j]

    def optimize(self, feedback, draft):
        self.draft = draft
        return solve(self, feedback, CAP)


def budget_control(menu, draft):
    """One common work price. Score the returned policy at the original loss."""
    price = .12
    rows = menu.tables[True]
    initial = rows[..., 0].copy()
    try:
        rows[..., 0] += price * rows[..., 17]
        result = menu.optimize(True, draft)
    finally:
        rows[..., 0] = initial
    result["work_price"] = price
    # Dual bound on the original moment at the achieved expected work cap.
    for field in ("moment", "lower"):
        result[field] -= price * result["expected_work"]
    result["loss_ce"] = math.log(result["moment"]) / ETA
    return result


def experiment():
    results = []
    for a in SENSORS:
        menu = Menu(a)
        for feedback in (False, True):
            singles = [menu.optimize(feedback, d) for d in WORDS]
            if any(x["feasible"] for x in singles):
                raise ValueError("expected infeasible single drafts")
            witness = [[[p["policy"][1], float(p["weight"])] for p in x["mixture"]]
                       for x in singles]
            results.append(dict(accuracy_pct=a, feedback=feedback,
                                single_witnesses=witness,
                                zero_floor=singles[0]["mmd2_lower"],
                                best_single_floor=min(v["mmd2_lower"] for v in singles),
                                prior=menu.optimize(feedback, "prior"),
                                joint=menu.optimize(feedback, "joint")))
            if feedback:
                for key in ("joint", "prior"):
                    results[-1]["capped_" + key] = budget_control(menu, key)
    return dict(cap=CAP, max_refinements=2, fixed=len(menu.fixed),
                adaptive=len(trees()), cases=results)


if __name__ == "__main__":
    print(json.dumps(experiment(), indent=2, allow_nan=False))
