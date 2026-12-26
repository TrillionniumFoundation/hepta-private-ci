"""Fit an empirical transition law and evaluate rules at a common exogenous filtration."""

from dataclasses import dataclass

import numpy as np
from blend_rule import SEEDS, pack, sample_weights

from encoder import LEVELS, PRICE, ROOTS, STATES, Code

TAUS = (8.0, 2.0, 0.5, 0.125, 0.0)
CELL = ROOTS * STATES


def arrays(folder, corpus, stage):
    parts = [pack(folder, corpus, stage, seed) for seed in SEEDS]
    for v in parts[1:]:
        np.testing.assert_array_equal(v["actor"], parts[0]["actor"])
    return {
        k: np.concatenate([v[k] for v in parts])
        for k in ("actor", "r", "f", "base", "risk")
    }


def median(x, w):
    order = np.argsort(x, kind="stable")
    return float(x[order[np.searchsorted(np.cumsum(w[order]), 0.5, side="left")]])


def thresholds(train):
    weight = sample_weights(train["actor"])
    return [
        median(train["r"][:, 1], weight),
        *(median(train["f"][:, k], weight) for k in (66, 70, 56)),
    ]


def root(r, cut):
    if r.shape != (26,) or not np.isfinite(r).all() or r[20] not in (0, 1):
        raise ValueError("invalid initial observation")
    return 2 * int(r[20]) + int(r[1] >= cut[0])


def symbol(f, cut):
    if f.shape != (75,) or not np.isfinite(f).all():
        raise ValueError("invalid purchase")
    return sum(
        int(f[col] >= t) << i
        for i, (col, t) in enumerate(zip((66, 70, 56), cut[1:], strict=True))
    )


@dataclass(frozen=True)
class Market:
    actor: np.ndarray
    b: np.ndarray
    z: np.ndarray
    util: np.ndarray

    @property
    def key(self):
        return self.b * STATES + self.z


def market(raw, cut):
    b = np.fromiter((root(x, cut) for x in raw["r"]), dtype=int)
    z = np.fromiter((symbol(x, cut) for x in raw["f"]), dtype=int)
    u = (1 - np.column_stack((raw["base"], raw["risk"]))) / 4
    if (
        u.shape != (len(b), LEVELS + 1)
        or not np.isfinite(u).all()
        or u.min() < (1 - np.exp(4 * 6 / 128)) / 4 - 1e-13
        or u.max() > 0.25
    ):
        raise ValueError("invalid utility")
    return Market(raw["actor"], b, z, u)


def counts(data):
    prob = sample_weights(data.actor)
    p = np.bincount(data.key, weights=prob, minlength=CELL)
    s = np.zeros((CELL, LEVELS + 1))
    np.add.at(s, data.key, prob[:, None] * data.util)
    return p.reshape(ROOTS, STATES), s.reshape(ROOTS, STATES, -1)


def smooth(p, s, tau):
    if tau not in TAUS or np.any(p.sum(1) <= 0):
        raise ValueError("unseen root or unregistered smoothing")
    ps = (p + tau * p.mean(1, keepdims=True)) / (1 + tau)
    ss = (s + tau * s.mean(1, keepdims=True)) / (1 + tau)
    np.testing.assert_allclose(ps.sum(1), p.sum(1), rtol=0, atol=1e-14)
    np.testing.assert_allclose(ss.sum(1), s.sum(1), rtol=0, atol=1e-14)
    q = np.divide(ss, ps[:, :, None], out=np.zeros_like(ss), where=ps[:, :, None] > 0)
    return ps, q


def curves(p, s, tau, chi=1.0):
    if chi not in (0.0, 1.0):
        raise ValueError("unsupported curvature")
    ps, q = smooth(p, s, tau)
    conditional = ps / ps.sum(1, keepdims=True)
    return conditional[:, :, None] * (q - chi * q * q)


def policies(records):
    return tuple(
        Code(r["width"], tuple(r["blocks"]), tuple(r["choices"])) for r in records
    )


def route(plan, obs):
    if len(plan) != ROOTS:
        raise ValueError("invalid plan")
    table = np.array(
        [[rule.execute(lambda t=state: t) for state in range(STATES)] for rule in plan]
    )
    steps = table[obs.b, obs.z]
    widths = np.asarray([r.width for r in plan])[obs.b]
    audit = np.asarray(
        [
            plan[int(b)].execute(lambda v=int(z): v)
            for b, z in zip(obs.b, obs.z, strict=True)
        ]
    )
    np.testing.assert_array_equal(steps, audit)
    if not np.array_equal(steps != 0, np.asarray([r.purchase for r in plan])[obs.b]):
        raise ValueError("purchase changed after new evidence")
    return steps, widths


def judge(data, plan, price=PRICE, chi=1.0):
    prob = sample_weights(data.actor)
    action, width = route(plan, data)
    y = data.util[np.arange(len(action)), action]
    mass = np.bincount(data.key, weights=prob, minlength=CELL)
    mean = np.bincount(data.key, weights=prob * y, minlength=CELL)
    q = np.divide(mean, mass, out=np.zeros_like(mean), where=mass > 0)
    linear = prob @ y
    spread = mass @ (q * q)
    bill = prob @ width
    value = linear - chi * spread - price * bill
    return {
        "J": float(value),
        "ce": float(-np.log1p(-4 * linear) / 4),
        "mean_u": float(linear),
        "square_of_conditionals": float(spread),
        "mean_square_minus_correct": float(prob @ (y * y) - spread),
        "mean_width": float(bill),
        "purchase_rate": float(prob @ (action > 0)),
        "purchases": int((action > 0).sum()),
        "distinct_actions": len(np.unique(action)),
        "zero_mass": int((mass == 0).sum()),
    }


def by_person(data, plan):
    ids, index, n = np.unique(data.actor, return_inverse=True, return_counts=True)
    action, width = route(plan, data)
    u = data.util[np.arange(len(index)), action]
    key = index * CELL + data.key
    weight = 1 / n[index]
    stats = []
    for values in (np.ones(len(index)), u, width):
        stats.append(
            np.bincount(
                key, weights=weight * values, minlength=len(ids) * CELL
            ).reshape(len(ids), CELL)
        )
    return stats


def rescore(parts, weights, price=PRICE, chi=1.0):
    # Recompute the common cell means in every paired resample.
    p, s, b = (weights @ a for a in parts)
    square = np.divide(s * s, p, out=np.zeros_like(s), where=p > 0)
    return np.sum(s - chi * square - price * b, axis=1)
