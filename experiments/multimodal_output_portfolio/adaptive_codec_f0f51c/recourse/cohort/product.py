"""A joint-price oracle for observable groups facing a shared conditional risk evaluation."""

import numpy as np
from blend_rule import sample_weights
from exact import ONE, ZERO, Column, Market, optimize, rational
from market import median
from nine_data import LETTER, WHITELIST
from policy_tree import MENU, PRICE, STATES
from recursive_value import TAU

GROUPS = {"count": (1, 3, 4, 9), "loud": (2, 3, 6, 7, 8, 9, 18, 19)}


def energy(w):
    if w.ndim != 3 or w.shape[1] < 12 or w.shape[2] != 800:
        raise ValueError("incorrect audio window")
    return (w[:, 8:12].astype(np.float64) ** 2).mean(axis=(1, 2))


def threshold(raw):
    return median(energy(raw["wav"]), sample_weights(raw["actor"]))


def classify(allowed, loud):
    if (
        allowed.ndim != 2
        or allowed.shape[1] != 9
        or allowed.dtype != np.bool_
        or loud.shape != (len(allowed),)
        or loud.dtype != np.bool_
    ):
        raise ValueError("unexpected public information")
    count = allowed.sum(1)
    if not np.isin(count, GROUPS["count"]).all():
        raise ValueError("unrecognized choice set")
    return {"count": count, "loud": count * 2 + loud}


def observed(raw, cut):
    loud = energy(raw["wav"]) >= cut
    disclosed = WHITELIST[LETTER[raw["script"]]]
    return classify(np.vstack([np.ones_like(disclosed), disclosed]), np.tile(loud, 2))


def split(law, u, group):
    if (
        u.shape != (len(law.b), len(MENU))
        or group.shape != law.b.shape
        or not np.isfinite(u).all()
    ):
        raise ValueError("unpaired observations")
    p = sample_weights(law.actor)
    # Apply signal smoothing within public groups without reweighting actors.
    result = []
    for b in range(4):
        tab = {}
        for g in sorted(set(group[law.b == b])):
            sel = (law.b == b) & (group == g)
            w = (
                p[sel, None]
                * ((law.z[sel, None] == np.arange(4)[None, :]) + TAU / 4)
                / (1 + TAU)
            )
            mass = w.sum(0)
            if mass.min() <= 0:
                raise ArithmeticError("empty conditional cell")
            mean = w.T @ u[sel] / mass[:, None]
            tab[int(g)] = mass, mean
        if not tab:
            raise ValueError("no root support")
        result.append(tab)
    return result


class Product(Market):
    def __init__(self, tab, mode, chi=1, price=PRICE):
        self.labels = tuple(sorted(tab))
        if not self.labels:
            raise ValueError("no group")
        self.groups = tuple(Market(*tab[g], mode, chi, price) for g in self.labels)
        self.chi = rational(chi)
        self.price = rational(price)
        self.mode = mode
        joint = [tuple(map(rational, tab[g][0])) for g in self.labels]
        mass = tuple(map(sum, zip(*joint, strict=True)))
        if min(mass) <= 0:
            raise ValueError("unsupported risk stratum")
        self.p = tuple(v / sum(mass) for v in mass)
        self.share = tuple(
            tuple(m / d for m, d in zip(row, mass, strict=True)) for row in joint
        )
        self.prior = tuple(sum(row) / sum(mass) for row in joint)
        self.visits = []

    def column(self, trees):
        cells = tuple(m.column(t) for m, t in zip(self.groups, trees, strict=True))
        q = tuple(
            sum(r[z] * a.q[z] for r, a in zip(self.share, cells, strict=True))
            for z in STATES
        )
        n = sum(p * v.n for p, v in zip(self.prior, cells, strict=True))
        return Column(trees, q, n)

    def linear(self, center=None):
        local = tuple(m.linear(center) for m in self.groups)
        col = self.column(tuple(r.tree for r in local))
        if center is not None:
            total = sum(
                t * m.tangent(center, a)
                for m, t, a in zip(self.groups, self.prior, local, strict=True)
            )
            if total != self.tangent(center, col):
                raise ArithmeticError("incorrect common prices")
        self.visits.append(col)
        return col


def decide(tab, baseline, mode):
    m = Product(tab, mode)
    group = m.column((baseline,) * len(m.groups))
    initial, upper, gaps = optimize(m)
    candidates = [m.mix((v,), (ONE,)) for v in (group, *m.visits)]
    best = max(candidates, key=lambda v: v.h)
    if best.h > upper.h or gaps[-1] != ZERO or initial.h != candidates[1].h:
        raise ArithmeticError("bad bounds")

    def record(col):
        return {
            str(g): tree.record() for g, tree in zip(m.labels, col.tree, strict=True)
        }

    return {
        "baseline": float(candidates[0].h),
        "independent": float(initial.h),
        "deploy": float(best.h),
        "upper": float(upper.h),
        "gap": str(upper.h - best.h),
        "exact": upper.h == best.h,
        "calls": len(gaps),
        "independent_plan": record(initial.support[0]),
        "deploy_plan": record(best.support[0]),
        "mixture": [
            [str(v), record(t)]
            for v, t in zip(upper.weight, upper.support, strict=True)
        ],
    }
