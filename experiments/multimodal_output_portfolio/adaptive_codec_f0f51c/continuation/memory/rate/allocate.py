"""Empirical orthogonal transform coding with exact integer multiple-choice optimization."""

from dataclasses import dataclass

import numpy as np
from scipy.fft import dctn, idctn

SCALE = 1 << 32
LIMIT = np.iinfo(np.int64).max
COLOR = (
    np.array([[1, 1, 1], [1, -1, 0], [1, 1, -2]], float) / np.sqrt([3, 2, 6])[:, None]
)
GRID = (1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 6.0)
SHAPE = (32, 32, 3)
SIZE = int(np.prod(SHAPE))
CODES = ("D", "P", "G")


def solve(cost, budget):
    if (
        cost.ndim != 2
        or min(cost.shape) < 1
        or cost.dtype != np.int64
        or cost.min() < 0
        or not 0 <= budget <= 512
    ):
        raise ValueError("bad integer problem")
    n, m = cost.shape
    if m > 256 or sum(map(int, cost.max(axis=1))) >= LIMIT:
        raise ValueError("cost envelope")
    value = np.zeros(budget + 1, dtype=np.int64)
    decision = np.zeros((n, budget + 1), dtype=np.uint8)
    for i, row in enumerate(cost):
        best = value + row[0]
        for b in range(1, min(budget + 1, m)):
            v = value[:-b] + row[b]
            pick = v < best[b:]
            np.minimum(best[b:], v, out=best[b:])
            decision[i, b:][pick] = b
        value = best
    if (np.diff(value) > 0).any():
        raise ArithmeticError("budget monotonicity")
    return value, decision


def route(cost, result, budget):
    value, decision = result
    bits = np.empty(len(cost), dtype="u1")
    rest = budget
    for i in range(len(cost) - 1, -1, -1):
        b = int(decision[i, rest])
        bits[i] = b
        rest -= b
    if rest < 0 or cost[np.arange(len(cost)), bits].sum() != value[budget]:
        raise ArithmeticError("allocation witness")
    return bits


def quant(v, step, limit, top):
    return np.rint((v + limit) / step).clip(0, top)


def options(v, weights):
    if (
        not np.isfinite(v).all()
        or v.shape[0] != len(weights)
        or np.min(weights) <= 0
        or abs(weights.sum() - 1) > 1e-12
    ):
        raise ValueError("training population")
    loss = np.empty((v.shape[1], 11))
    edge = np.zeros_like(loss)
    loss[:, 0] = weights @ (v * v)
    rms = np.sqrt(loss[:, 0])
    peak = np.abs(v).max(0)
    for b in range(1, 11):
        top = 2**b - 1
        loss[:, b] = np.inf
        for g in (*GRID, None):
            clip = np.maximum(g * rms if g is not None else peak, 1e-14)
            step = 2 * clip / top
            e = quant(v, step, clip, top) * step - clip - v
            d = weights @ (e * e)
            better = d < loss[:, b]
            loss[better, b] = d[better]
            edge[better, b] = clip[better]
    if not np.isfinite(loss).all() or loss.max() * SCALE >= LIMIT:
        raise ArithmeticError("cost overflow")
    return np.rint(loss * SCALE).astype(np.int64), edge


def remove_mean(a):
    return a - a.mean((1, 2), keepdims=True)


def learn_basis(frames, weights):
    x = frames.astype(float)
    fixed = (weights @ x.reshape(len(x), -1)).reshape(SHAPE)
    rows = (x - fixed).reshape(len(x), -1) * np.sqrt(weights[:, None])
    _, s, basis = np.linalg.svd(rows, full_matrices=False)
    basis = basis[s > s.max() * max(rows.shape) * np.finfo(float).eps]
    anchors = basis[np.arange(len(basis)), np.abs(basis).argmax(1)]
    basis = basis * np.sign(anchors[:, None])
    np.testing.assert_allclose(basis @ basis.T, np.eye(len(basis)), rtol=0, atol=2e-13)
    return fixed, basis


def transform(frames, kind, fixed, basis):
    x = frames.astype(float) - fixed
    if kind == "P":
        return x.reshape(len(x), -1) @ basis.T
    skip = 3 if kind == "G" else 0
    return dctn(x @ COLOR.T, axes=(1, 2), norm="ortho").reshape(len(x), -1)[:, skip:]


def synthesize(values, kind, fixed, basis, dc):
    n = len(values)
    if kind == "P":
        return fixed + (values @ basis).reshape(n, *SHAPE)
    if kind == "G":
        values = np.hstack((np.zeros((n, 3)), values))
        fixed = remove_mean(fixed[None])[0] + dc[:, None, None, :]
    return fixed + (idctn(values.reshape(n, *SHAPE), axes=(1, 2), norm="ortho") @ COLOR)


@dataclass
class Plan:
    kind: str
    budget: int
    fixed: np.ndarray
    basis: np.ndarray
    index: np.ndarray
    widths: np.ndarray
    clip: np.ndarray

    def __post_init__(self):
        self.used = int(self.widths.sum()) + (24 if self.kind == "G" else 0)
        if (
            self.used > self.budget
            or self.kind not in CODES
            or np.min(self.widths) < 1
            or np.max(self.widths) > 10
            or np.min(self.clip) <= 0
        ):
            raise ValueError("invalid plan")
        self.top = (1 << self.widths.astype(np.int32)) - 1
        self.step = 2 * self.clip / self.top
        self.slots = np.repeat(np.arange(len(self.index)), self.widths)
        self.shifts = np.arange(len(self.slots)) - np.repeat(
            self.widths.cumsum(dtype=int) - self.widths, self.widths
        )

    def features(self, frames):
        v = transform(frames, self.kind, self.fixed, self.basis)
        return v if self.kind == "P" else v[:, self.index]

    def codes(self, frames):
        if frames.dtype != np.uint8 or frames.shape[1:] != SHAPE:
            raise ValueError("invalid frame")
        return quant(self.features(frames), self.step, self.clip, self.top).astype(
            np.uint16
        )

    def image(self, codes, dc):
        if (
            codes.shape != (len(codes), len(self.index))
            or (codes > self.top).any()
            or (codes < 0).any()
        ):
            raise ValueError("codes")
        x = codes * self.step - self.clip
        if self.kind != "P":
            v = np.zeros((len(x), SIZE - (3 if self.kind == "G" else 0)))
            v[:, self.index] = x
            x = v
        return synthesize(x, self.kind, self.fixed, self.basis, dc)


def fit(frames, weights, kind, fixed, basis, budgets=(382, 384)):
    data = transform(frames, kind, fixed, basis)
    cost, edge = options(data, weights)
    n = len(frames)
    if kind == "G":
        dc = frames.mean((1, 2))
        residual = 1024 * (weights @ np.square(dc - np.rint(dc)).sum(1))
    elif kind == "P":
        e = (frames - fixed).reshape(n, -1) - data @ basis
        residual = weights @ (e * e).sum(1)
    else:
        residual = 0.0
    forced = 24 if kind == "G" else 0
    result = solve(cost, max(budgets) - forced)
    curve = result[0]
    for budget in budgets:
        b = budget - forced
        bit = route(cost, result, b)
        index = np.flatnonzero(bit)
        plan = Plan(
            kind,
            budget,
            fixed,
            basis[index] if kind == "P" else np.empty((0, SIZE)),
            index,
            bit[index],
            edge[index, bit[index]],
        )
        dc = np.rint(frames.mean((1, 2)))
        raw = plan.image(plan.codes(frames), dc)
        estimate = (curve[b] / SCALE + residual) / SIZE
        error = float(weights @ np.square(raw - frames).mean((1, 2, 3)))
        if abs(estimate - error) > 1.5e-9:
            raise ArithmeticError((kind, estimate, error))
        rgb = np.rint(raw).clip(0, 255)
        details = {
            "bits": int(bit.sum()) + forced,
            "active": len(index),
            "widths": np.bincount(bit, minlength=11).tolist(),
            "objective": int(curve[b]),
            "unclipped_mse": error,
            "rounded_mse": float(weights @ np.square(rgb - frames).mean((1, 2, 3))),
            "marginal": [int(x) for x in -np.diff(curve)[-8:]],
            "rising": int((np.diff(curve, 2) < 0).sum()),
            "off_basis": float(residual / SIZE),
            "directions": len(data.T),
        }
        yield plan, details
