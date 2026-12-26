"""Matched-grid estimators of conditional gains and a diagonal quadratic surrogate."""

import itertools
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from curves import EDITS, FULL, MENU, VERTICES, WEIGHTS

RIDGE = (16.0, 4.0, 1.0, 0.25, 0.0625)
SPECS = tuple(itertools.product(("risk", "quadratic"), ("r", "f"), ("corners", "grid")))
ACTIONS = {"corners": VERTICES, "grid": np.arange(len(MENU))}
SEEDS = (17, 71, 131)


def sample_weights(actor):
    if not len(actor):
        raise ValueError("empty panel")
    ids, index, counts = np.unique(actor, return_inverse=True, return_counts=True)
    return 1 / (len(ids) * counts[index])


def pack(folder, name, part, seed):
    with np.load(Path(folder) / f"{name}-{part}-{seed}.npz", allow_pickle=False) as f:
        a = {
            k: f[k]
            for k in ("r", "f", "actor", "first", "base", "risk", "prior", "mu", "nu")
        }
    n = len(a["actor"])
    if (
        not all(len(x) == n and np.isfinite(x).all() for x in a.values())
        or not np.isin(a["first"], [0, 1, 2]).all()
        or a["r"].shape != (n, 26)
        or a["f"].shape != (n, 75)
        or a["risk"].shape != (n, 81)
        or a["nu"].shape != (n, 2)
        or a["mu"].shape != (n, 2)
        or a["nu"].min() < 0
        or a["risk"].min() <= 0
    ):
        raise ValueError("shape or data")
    np.testing.assert_array_equal(a["r"], a["f"][:, :26])
    return a


def target(tr, mode):
    if mode == "risk":
        return tr["risk"][:, [FULL]] - tr["risk"]
    if mode != "quadratic":
        raise ValueError("invalid criterion")
    return np.column_stack((tr["mu"], tr["nu"]))


def surrogate(mu, nu):
    # The sunk observation fee is common to all candidate directions.
    return (2 * mu @ WEIGHTS.T - nu @ (WEIGHTS**2).T) / 8 - EDITS / 128


def select(values, menu):
    choices = ACTIONS[menu]
    if not np.isfinite(values).all() or values.shape[1] != len(MENU):
        raise ValueError("invalid scores")
    return choices[np.argmax(values[:, choices], 1)]


@dataclass(frozen=True)
class Rule:
    mode: str
    inputs: str
    menu: str
    center: np.ndarray
    sd: np.ndarray
    weights: np.ndarray
    bias: np.ndarray

    def values(self, features, observed=None):
        if (
            features.shape != (len(features), len(self.center))
            or not np.isfinite(features).all()
        ):
            raise ValueError("inconsistent information")
        if (observed is not None) != (self.mode == "quadratic" and self.inputs == "f"):
            raise ValueError("wrong evidence for curvature")
        z = np.clip((features - self.center) / self.sd, -5, 5)
        pred = z @ self.weights + self.bias
        if self.mode == "risk":
            return pred
        nu = pred[:, 2:].clip(min=0) if observed is None else observed
        if nu.shape != (len(features), 2) or nu.min() < 0 or not np.isfinite(nu).all():
            raise ValueError("invalid direction")
        return surrogate(pred[:, :2], nu)

    def __call__(self, features, observed=None):
        return select(self.values(features, observed), self.menu)


def train(tr, spec, penalty):
    mode, inputs, menu = spec
    if spec not in SPECS or penalty not in RIDGE:
        raise ValueError("unsupported law")
    x = tr[inputs]
    y = target(tr, mode)
    w = sample_weights(tr["actor"])[:, None]
    center = (w * x).sum(0)
    sd = np.sqrt((w * (x - center) ** 2).sum(0)).clip(min=1e-7)
    z = np.clip((x - center) / sd, -5, 5)
    origin = (w * z).sum(0)
    intercept = (w * y).sum(0)
    z = z - origin
    gram = z.T @ (z * w)
    weights = np.linalg.solve(
        gram + penalty * np.eye(gram.shape[0]), z.T @ (w * (y - intercept))
    )
    return Rule(mode, inputs, menu, center, sd, weights, intercept - origin @ weights)


def execute(rule, batch):
    used = batch["first"] == 2
    coeff = np.zeros(len(used), dtype=int)
    if used.any():
        observed = (
            batch["nu"][used]
            if rule.inputs == "f" and rule.mode == "quadratic"
            else None
        )
        coeff[used] = rule(batch[rule.inputs][used], observed)
    return coeff


def rewards(batch, actions):
    if (
        len(actions) != len(batch["base"])
        or not np.isin(actions, np.arange(len(MENU))).all()
    ):
        raise ValueError("wrong actions")
    return np.where(
        batch["first"] == 2,
        batch["risk"][np.arange(len(actions)), actions],
        batch["base"],
    )


def static(batch):
    return np.where(
        (batch["first"] == 2)[:, None], batch["risk"], batch["base"][:, None]
    )
