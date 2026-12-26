"""Fully corrective optimization over hard-budget assignment histograms."""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize

from exact_budget import COST, linear

TICK = 2**32


def transform(q):
    return q * (1 - q)


def evaluate(weights, group, q):
    inner = (group * transform(q)).sum(-1)
    first = weights * (1 - 2 * inner)
    derivative = (1 - 2 * q) * group * first[..., None]
    return transform(inner) @ weights, derivative


def envelope(n, group, utility, matrix):
    root = n / n.sum()
    denom = np.maximum(1, n)
    probability = matrix / denom[:, None]
    q = np.einsum("bzj,bj->bz", utility, probability)
    value, grad = evaluate(root, group, q)
    return (
        value,
        grad[:, :, None] * probability[:, None, :],
        np.einsum("bzj,bz->bj", utility, grad) / denom[:, None],
    )


def prices(n, group, utility, policy, quota):
    value, dv, gradient = envelope(n, group, utility, policy)
    vertex = linear(n.tolist(), quota, gradient.tolist())
    gap = np.sum(gradient * (vertex - policy))
    if gap < -2e-14:
        raise ArithmeticError("missing linear solution")
    return value, max(0.0, float(gap)), dv, vertex


def repair(a):
    p = a.clip(0, 1)
    return p / p.sum()


def correct(pts, initial, root, group):
    """Minimize the negative quartic on the current simplex, then polish exchanges."""

    def objective(p):
        q = np.einsum("i,ibz->bz", p, pts)
        value, d = evaluate(root, group, q)
        return -1e4 * value, -1e4 * np.einsum("ibz,bz->i", pts, d)

    k = len(initial)
    sol = minimize(
        objective,
        initial,
        method="SLSQP",
        jac=True,
        bounds=[(0.0, 1.0)] * k,
        constraints={
            "type": "eq",
            "fun": lambda p: p.sum() - 1,
            "jac": lambda p: np.ones_like(p),
        },
        options={"ftol": 1e-13, "maxiter": 100},
    )
    p = repair(sol.x)
    if not np.isfinite(p).all() or objective(p)[0] > objective(initial)[0] + 1e-10:
        p = initial.copy()
    for _ in range(200):
        q = np.einsum("i,ibz->bz", p, pts)
        _, d = evaluate(root, group, q)
        g = np.einsum("ibz,bz->i", pts, d)
        i = int(g.argmax())
        if g[i] - p @ g < 5e-14:
            break
        j = int(np.where(p > 0, g, np.inf).argmin())
        if g[i] <= g[j]:
            break
        shift = pts[i] - pts[j]
        hi = p[j]

        def slope(t, q=q, shift=shift):
            return np.sum(evaluate(root, group, q + t * shift)[1] * shift)

        if slope(hi) < 0:
            lo = 0.0
            for _ in range(45):
                mid = (lo + hi) / 2
                if slope(mid) > 0:
                    lo = mid
                else:
                    hi = mid
        p[j] -= hi
        p[i] += hi
    return repair(p)


def allocate(p):
    r = p * TICK
    ticket = np.floor(r).astype(np.int64)
    left = TICK - int(ticket.sum())
    if not 0 <= left <= len(p):
        raise ArithmeticError("rounding")
    ticket[np.argsort(ticket - r, kind="stable")[:left]] += 1
    return ticket


@dataclass(frozen=True)
class Solution:
    counts: np.ndarray
    budget: int
    histograms: np.ndarray
    tickets: np.ndarray
    width: int
    value: float
    gap: float
    derivative: np.ndarray

    def mix(self):
        return np.einsum(
            "i,ibj->bj", self.tickets / self.tickets.sum(), self.histograms
        )

    def report(self):
        return {
            "counts": self.counts.tolist(),
            "budget": self.budget,
            "histograms": self.histograms.tolist(),
            "tickets": self.tickets.tolist(),
            "width": self.width,
            "value": self.value,
            "gap": self.gap,
        }


def solve(counts, group, utility, budget=None, tol=1e-11):
    n = np.asarray(counts)
    if (
        n.shape != (4,)
        or n.dtype.kind not in "iu"
        or min(n) < 0
        or n.sum() <= 0
        or n.max() > 2**26
    ):
        raise ValueError("counts")
    n = n.astype(np.int64)
    if budget is None:
        budget = int(n.sum()) // 2
    if type(budget) is not int or budget < 0:
        raise ValueError("capacity")
    if (
        group.shape != (4, 4)
        or np.min(group) < 0
        or not np.allclose(group.sum(1), 1, rtol=0, atol=1e-13)
    ):
        raise ValueError("probability")
    if utility.shape != (4, 4, 9) or not np.all((utility >= -0.1) & (utility <= 0.25)):
        raise ValueError("utility")
    root = n / n.sum()
    start = np.zeros((4, 9), dtype=np.int64)
    start[:, 0] = n
    verts = start[None]
    p = np.ones(1)
    for _ in range(60):
        matrix = np.einsum("i,ibj->bj", p, verts)
        _, gap, _, next_plan = prices(n, group, utility, matrix, budget)
        if gap <= tol:
            break
        if not (verts == next_plan).all((1, 2)).any():
            verts = np.concatenate([verts, next_plan[None]])
            p = np.r_[p, 0.0]
        pts = (
            np.einsum("ibj,bzj->ibz", verts, utility) / np.maximum(1, n)[None, :, None]
        )
        p = correct(pts, p, root, group)
    t = allocate(p)
    selected = t > 0
    columns = verts[selected]
    t = t[selected]
    if (
        not np.all(columns.sum(2) == n)
        or (columns @ COST).sum(1).max() > budget
        or t.sum() != TICK
    ):
        raise ArithmeticError("infeasible")
    matrix = np.einsum("i,ibj->bj", t / TICK, columns)
    value, gap, dv, _ = prices(n, group, utility, matrix, budget)
    if gap > max(1e-9, 2 * tol):
        raise ArithmeticError(("unresolved gap", gap, len(verts)))
    return Solution(n, budget, columns, t, len(verts), float(value), gap, dv)
