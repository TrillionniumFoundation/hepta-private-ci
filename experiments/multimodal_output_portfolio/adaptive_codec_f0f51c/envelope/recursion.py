"""Finite-rule envelope. Group membership is fixed before optimizing content."""

from dataclasses import dataclass

import numpy as np
import torch
from blend_rule import sample_weights
from curves import normalized_inner
from encoder import LEVELS, PRICE, ROOTS, SCALE, STATES
from market import Market, counts, median, smooth
from validate_rules import train

TAU = 0.125
GAP = STATES / SCALE


def initial(prefix):
    if prefix.ndim != 5 or prefix.shape[1:] != (16, 32, 32, 3):
        raise ValueError("initial history")
    velocity = np.diff(prefix[:, -4:].astype(float), axis=1)
    return np.log1p(normalized_inner(velocity, velocity))


def evidence(last, paid):
    if last.shape != (len(paid), 32, 32, 3) or paid.shape != (len(last), 4, 32, 32, 3):
        raise ValueError("purchased history")
    shift = paid[:, -1].astype(float) - last
    velocity = np.diff(paid.astype(float), axis=1)
    accel = np.diff(velocity, axis=1)
    norm = normalized_inner(shift, shift)
    slope = normalized_inner(velocity[:, -1], shift) / (0.01 + norm)
    return np.column_stack(
        (np.log1p(norm), slope, np.log1p(normalized_inner(accel, accel)))
    )


def signal(data):
    f = data["frames"]
    early = initial(f[:, :16])
    late = evidence(f[:, 15], f[:, 16:20])
    if not np.isfinite(early).all() or not np.isfinite(late).all():
        raise ValueError("invalid sensor")
    return early, late


def fit_cuts(data):
    x, z = signal(data)
    prob = sample_weights(data["actor"])
    return [median(col, prob) for col in (x, *z.T)]


@dataclass(frozen=True)
class History:
    actor: np.ndarray
    b: np.ndarray
    z: np.ndarray

    def __post_init__(self):
        n = len(self.actor)
        for x, count in ((self.b, ROOTS), (self.z, STATES)):
            if (
                x.shape != (n,)
                or x.dtype.kind not in "iu"
                or x.min() < 0
                or x.max() >= count
            ):
                raise ValueError("invalid history")

    def panel(self, u):
        if (
            u.shape != (len(self.actor), 1 + LEVELS)
            or not np.isfinite(u).all()
            or u.max() > 0.25
            or u.min() < -0.06
        ):
            raise ValueError("invalid utility")
        return Market(self.actor, self.b, self.z, u)


def record(data, cut):
    x, z = signal(data)
    b = (x >= cut[0]).astype(np.int64)
    state = (z >= cut[1:]).astype(np.int64) @ np.array([1, 2, 4])
    return History(np.tile(data["actor"], 2), np.r_[b, b + 2], np.tile(state, 2))


def policy(hist, u, chi=1.0, mode="flex", price=PRICE):
    return train(hist.panel(u), TAU, price, chi)[mode]


def matrix(plan):
    if len(plan) != ROOTS:
        raise ValueError("incomplete plan")
    action = np.array([[r.execute(lambda v=z: v) for z in range(STATES)] for r in plan])
    return action, np.asarray([r.width for r in plan])


def branch(hist, u, plan, chi=1.0, price=PRICE):
    """Value and derivative of a given plan including imputation of potential signals."""
    data = hist.panel(u)
    p, s = counts(data)
    mass, conditional = smooth(p, s, TAU)
    action, width = matrix(plan)
    q = np.take_along_axis(conditional, action[:, :, None], axis=2)[:, :, 0]
    value = (mass * (q - chi * q * q - price * width[:, None])).sum()
    prob = sample_weights(data.actor)
    adj = np.zeros_like(u)
    row = np.arange(len(u))
    for z in range(STATES):
        w = prob * ((data.z == z) + TAU / STATES) / (1 + TAU)
        adj[row, action[data.b, z]] += w * (1 - 2 * chi * q[data.b, z])
    if np.min(adj) < 0 or np.max(np.count_nonzero(adj, axis=1)) > STATES:
        raise ArithmeticError("adjoint range")
    return float(value), adj


def direct(hist, u, plan, chi=1.0, price=PRICE):
    """Independent differentiable oracle. No grouped-mean or scatter code shared."""
    w = u.new_tensor(sample_weights(hist.actor))
    out = u.new_zeros(())
    for b, code in enumerate(plan):
        rows = np.where(hist.b == b)[0]
        if not len(rows):
            raise ValueError("empty root")
        for z in range(STATES):
            weight = (
                w[rows] * (u.new_tensor(hist.z[rows] == z) + TAU / STATES) / (1 + TAU)
            )
            a = code.execute(lambda v=z: v)
            q = torch.dot(weight, u[rows, a]) / weight.sum()
            out = out + weight.sum() * (q - chi * q.square() - price * code.width)
    return out
