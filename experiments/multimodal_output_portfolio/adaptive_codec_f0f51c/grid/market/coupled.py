"""Moment adjoint for a frozen integer-budget menu and exact nested curvature."""

from dataclasses import dataclass

import numpy as np

import contracts
import pooled

TAU = 1 / 8


def moment(quality):
    if (
        quality.ndim != 3
        or quality.shape[1:] != (4, 4)
        or not ((quality >= 0) & (quality <= 1)).all()
    ):
        raise ValueError("quality")
    # Only the text draw is stochastic given the request and acquired evidence.
    probability = quality[:, :, 0]
    sound_image_video = quality[:, :, 1:]
    low = np.exp(-0.5 * sound_image_video.sum(2))
    high = low * np.exp(-0.5 - 2 * sound_image_video.min(2))
    return low + probability * (high - low)


def table_adjoint(dv, b, z, tau):
    cell = np.bincount(4 * b + z, minlength=16).reshape(4, 4)
    size = cell + tau * cell.mean(1, keepdims=True)
    # First integrate paid failures at their actual price, then undo the shrinkage.
    g = -np.einsum("bzj,zjd->bzd", dv, contracts.KERNEL) / 4
    raw = g / size[:, :, None]
    adjoint = raw + tau * raw.mean(1, keepdims=True)
    if not np.isfinite(adjoint).all() or (adjoint > 1.0e-15).any():
        raise ArithmeticError("positive derivative of exponential loss")
    return adjoint[b, z]


@dataclass(frozen=True)
class Book:
    root: np.ndarray
    signal: np.ndarray
    tau: float
    group: np.ndarray
    table: np.ndarray
    moment: np.ndarray
    solution: pooled.Solution
    derivative: np.ndarray

    @property
    def price(self):
        return self.solution.value

    def scenario(self, m):
        if m.shape != self.moment.shape:
            raise ValueError("scenario rows")
        group, table = contracts.estimate(self.root, self.signal, m, self.tau)
        if not np.array_equal(group, self.group):
            raise ArithmeticError("conditioning drift")
        return table

    def fixed(self, m):
        s = self.solution
        return pooled.envelope(s.counts, self.group, self.scenario(m), s.mix())[0]

    def certificate(self, m):
        table = self.scenario(m)
        s = self.solution
        pi = s.mix() / s.counts[:, None]
        p = s.counts / s.counts.sum()
        q = np.einsum("bzj,bj->bz", self.table, pi)
        moved = np.einsum("bzj,bj->bz", table, pi)
        h = (self.group * pooled.transform(q)).sum(1)
        v = (self.group * pooled.transform(moved)).sum(1)
        linear = float(np.sum(self.derivative * (m - self.moment)))
        inner = float(p @ ((1 - 2 * h) * (self.group * (moved - q) ** 2).sum(1)))
        outer = float(p @ (v - h) ** 2)
        direct = float(p @ pooled.transform(v) - self.price)
        if min(inner, outer) < 0 or abs((linear - inner - outer) - direct) > 1e-12:
            raise ArithmeticError("wrong improvement accounting")
        return {
            "linear": linear,
            "within": inner,
            "between": outer,
            "fixed_gain": direct,
            "lower_gain": direct - s.gap,
        }


def solve(b, z, m, tau=TAU):
    if (
        b.ndim != 1
        or b.shape != z.shape
        or b.dtype.kind not in "iu"
        or z.dtype.kind not in "iu"
        or not np.isfinite(m).all()
        or not ((m > 0) & (m <= 1)).all()
    ):
        raise ValueError("training market")
    b, z = b.astype(np.int64), z.astype(np.int64)
    a, u = contracts.estimate(b, z, m, tau)
    counts = np.bincount(b, minlength=4)
    s = pooled.solve(counts, a, u)
    g = table_adjoint(s.derivative, b, z, tau)
    return Book(b, z, tau, a, u, m.copy(), s, g)
