"""Two-level conditional NDU and exact terminal adjoint on the empirical observation tree."""

from dataclasses import dataclass

import numpy as np
from blend_rule import sample_weights
from market import median
from media import bands

from policy_tree import MENU, PRICE, SCALE, STATES, lookup, optimize

ROOTS = 4
K = len(STATES)
TAU = 1 / 8
# q >= -0.072, chi <= 1, and up to two bits at price <= 0.10.
ERROR = 1.56 * 12 / SCALE


def movement(prefix):
    if prefix.shape != (len(prefix), 12, 32, 32, 3):
        raise ValueError("initial segment")
    speed = np.diff(prefix[:, -4:].astype(float), axis=1)
    return np.mean(speed**2, axis=(1, 2, 3, 4))


def novelty(old, new):
    if old.shape != (len(old), 4, 800) or old.shape != new.shape:
        raise ValueError("audio grant")
    return np.mean((bands(new)[1] - bands(old)[1]) ** 2, axis=(1, 2))


def displacement(last, new):
    if last.shape != (len(new), 32, 32, 3) or new.shape != (len(last), 4, 32, 32, 3):
        raise ValueError("visual grant")
    return np.mean((new[:, -1].astype(float) - last) ** 2, axis=(1, 2, 3))


def physical(data):
    f, w = data["frames"], data["wav"]
    out = np.column_stack(
        (
            movement(f[:, :12]),
            novelty(w[:, 8:12], w[:, 12:16]),
            displacement(f[:, 11], f[:, 12:16]),
        )
    )
    if not np.isfinite(out).all():
        raise ValueError("invalid signal")
    return out


def thresholds(train):
    return [median(x, sample_weights(train["actor"])) for x in physical(train).T]


def history(raw, cut):
    high = (physical(raw) >= np.asarray(cut)).astype(int)
    root = high[:, 0]
    return Law(
        np.tile(raw["actor"], 2),
        np.r_[root, root + 2],
        np.tile(high[:, 1] + 2 * high[:, 2], 2),
    )


@dataclass(frozen=True)
class Law:
    actor: np.ndarray
    b: np.ndarray
    z: np.ndarray

    def __post_init__(self):
        if self.actor.ndim != 1 or not len(self.actor):
            raise ValueError("need actors")
        for a, n in ((self.b, ROOTS), (self.z, K)):
            if (
                a.shape != self.actor.shape
                or a.dtype.kind not in "iu"
                or a.min() < 0
                or a.max() >= n
            ):
                raise ValueError("history range")


@dataclass(frozen=True)
class Table:
    mass: np.ndarray
    q: np.ndarray

    @property
    def p(self):
        return self.mass.sum(1)

    @property
    def conditional(self):
        p = self.p[:, None]
        return np.divide(self.mass, p, out=np.zeros_like(self.mass), where=p > 0)


def estimate(law, u, tau=TAU):
    if (
        u.shape != (len(law.b), len(MENU))
        or u.dtype != np.float64
        or not np.isfinite(u).all()
        or u.min() < -0.072
        or u.max() > 0.25
        or not 0 <= tau <= 8
    ):
        raise ValueError("utility or smoothing")
    p = sample_weights(law.actor)
    key = law.b * K + law.z
    mass = np.bincount(key, weights=p, minlength=ROOTS * K).reshape(ROOTS, K)
    sums = np.zeros((ROOTS, K, len(MENU)))
    np.add.at(sums, (law.b, law.z), p[:, None] * u)
    if tau:
        mass = (mass + tau * mass.mean(1, keepdims=True)) / (1 + tau)
        sums = (sums + tau * sums.mean(1, keepdims=True)) / (1 + tau)
    denom = mass[:, :, None]
    return Table(mass, np.divide(sums, denom, out=np.zeros_like(sums), where=denom > 0))


def transform(q, chi):
    if chi not in (0.0, 1.0):
        raise ValueError("curvature")
    return q - chi * q * q


def routing(plan):
    if len(plan) != ROOTS:
        raise ValueError("missing root")
    table = np.stack([lookup(tree) for tree in plan])
    return table[:, 0], table[:, 1]


def branch(table, plan, chi=1.0, price=PRICE):
    action, bits = routing(plan)
    choice = np.take_along_axis(table.q, action[:, :, None], axis=2)[:, :, 0]
    h = (table.conditional * (transform(choice, chi) - price * bits)).sum(1)
    return float(table.p @ transform(h, chi)), h, choice


def solve(table, mode="flex", chi=1.0, price=PRICE):
    if np.min(table.p) <= 0:
        raise ValueError("no support at a root")
    cond = table.conditional
    values = cond[:, :, None] * transform(table.q, chi)
    answer = [optimize(x, p, mode, price) for x, p in zip(values, cond, strict=True)]
    score = np.array([v for v, t in answer])
    plan = tuple(t for v, t in answer)
    actual, h, _ = branch(table, plan, chi, price)
    if np.max(np.abs(h - score)) > 6 / SCALE + 2e-15:
        raise ArithmeticError("reported rule differs from integer solver")
    return actual, plan


def adjoint(law, table, plan, chi=1.0, tau=TAU, price=PRICE):
    """Use the same smoothing as the table. Derivative is sparse in terminal actions."""
    value, h, choice = branch(table, plan, chi, price)
    action, _ = routing(plan)
    p = sample_weights(law.actor)
    weights = np.zeros((len(p), len(MENU)))
    rows = np.arange(len(p))
    expected = np.zeros_like(table.mass)
    for z in STATES:
        m = p * ((law.z == z) + tau / K) / (1 + tau)
        expected[:, z] = np.bincount(law.b, weights=m, minlength=ROOTS)
        derivative = (1 - 2 * chi * h) * (1 - 2 * chi * choice[:, z])
        weights[rows, action[law.b, z]] += m * derivative[law.b]
    np.testing.assert_allclose(expected, table.mass, rtol=0, atol=2e-14)
    if weights.min() < 0 or np.max(np.count_nonzero(weights, axis=1)) > K:
        raise ArithmeticError("invalid adjoint")
    return value, weights


def trace(law, u, plan, chi=1.0, price=PRICE):
    table = estimate(law, u, 0.0)
    J, _, _ = branch(table, plan, chi, price)
    a, k = routing(plan)
    actions = a[law.b, law.z]
    bits = k[law.b, law.z]
    picked = u[np.arange(len(u)), actions]
    prob = sample_weights(law.actor)
    moment = 1 - 4 * (prob @ picked)
    buys = np.array([len(MENU[i].path) for i in actions])
    return (
        {
            "J": J,
            "ce": float(-np.log(moment) / 4),
            "mean_bits": float(prob @ bits),
            "mean_purchases": float(prob @ buys),
            "mean_credits": float(prob @ np.array([MENU[i].cost for i in actions])),
            "counts": np.bincount(buys, minlength=3).tolist(),
            "empty": int(np.sum(table.mass == 0)),
        },
        actions,
        bits,
    )
