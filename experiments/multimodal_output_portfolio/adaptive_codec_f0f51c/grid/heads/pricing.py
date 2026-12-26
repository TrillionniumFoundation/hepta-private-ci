"""Optimize randomized hard-budget integer histograms for the joint head menu."""

from fractions import Fraction as F

import certificate
import exact_budget
import numpy as np
import pooled

import menu


def vertex(n, budget, gradient, active):
    """Reuse the integer parity solver after reducing each root/cost separately."""
    groups = [[j for j in active if menu.COST[j] == k] for k in range(3)]
    best = [
        [max(q, key=lambda j: row[j]) for q in groups]
        for row in gradient
    ]
    lift = [[row[ids[k]] for k in exact_budget.COST]
            for row, ids in zip(gradient, best, strict=True)]
    old = exact_budget.linear(n, budget, lift)
    out = np.zeros((4, len(menu.RULES)), dtype=np.int64)
    for b in range(4):
        for j, k in enumerate(exact_budget.COST):
            out[b, best[b][k]] += old[b, j]
    return out


def mix(record):
    check = certificate.checked
    counts = list(map(check, record["counts"]))
    weights = list(map(check, record["tickets"]))
    cap = check(record["budget"])
    allowed = menu.MENUS[record["scope"]]
    if (
        len(counts) != 4 or not cap or sum(counts) != cap
        or not weights or min(weights) <= 0 or sum(weights) != certificate.D
    ):
        raise ValueError("budget or ticket law")
    sums = [[0] * len(menu.RULES) for _ in range(4)]
    for w, mat in zip(weights, record["histograms"], strict=True):
        cost = 0
        for b, (nb, row) in enumerate(zip(counts, mat, strict=True)):
            if len(row) != len(menu.RULES) or sum(map(check, row)) != nb:
                raise ValueError("invalid assignment")
            for j, k in enumerate(row):
                if k and j not in allowed:
                    raise ValueError("forbidden rule")
                cost += menu.COST[j] * k
                sums[b][j] += w * k
        if cost > cap:
            raise ValueError("overbooked")
    return [[F(x, certificate.D) for x in row] for row in sums]


def marginal(record):
    count = np.array(record["counts"])
    pi = np.array(mix(record), dtype=float) / np.maximum(1, count[:, None])
    pi[count == 0, 0] = 1
    return pi


def bound(record, prior, utility):
    """Tangent support of the quartic objective evaluated with exact rationals."""
    mat = mix(record)
    n = record["counts"]
    total = sum(n)
    scope = menu.MENUS[record["scope"]]
    value = F()
    rates = []
    for b, nb in enumerate(n):
        prob = list(map(certificate.exact, prior[b]))
        if len(prob) != 4 or min(prob) < 0 or abs(sum(prob) - 1) > F(1, 10**12):
            raise ValueError("bad conditional mass")
        prob = [x / sum(prob) for x in prob]
        u = [list(map(certificate.exact, q)) for q in utility[b]]
        if len(u) != 4 or not all(
            len(r) == len(menu.RULES) and min(r) >= -F(1, 10) and max(r) <= F(1, 4)
            for r in u
        ):
            raise ValueError("pricing domain")
        q = [
            sum((row[j] * mat[b][j] for j in scope if mat[b][j]), F()) / max(nb, 1)
            for row in u
        ]
        h = sum(prob[z] * v * (1 - v) for z, v in enumerate(q))
        value += F(nb, total) * h * (1 - h)
        rates.append([
            (1 - 2 * h) * sum(
                prob[z] * (1 - 2 * v) * u[z][j] for z, v in enumerate(q)
            ) / total for j in range(len(menu.RULES))
        ])
    best = vertex(n, total, rates, scope)
    gap = sum(
        rates[b][j] * (int(best[b, j]) - mat[b][j])
        for b in range(4) for j in scope
    )
    if gap < 0:
        raise ArithmeticError("negative support gap")
    scale = 10**16
    return [int((scale * value) // 1), int(-(-scale * (value + gap) // 1))]


def solve(n, prior, utility, scope="full"):
    n = np.asarray(n)
    if (
        n.dtype.kind not in "iu" or n.shape != (4,)
        or max(n) > 2**24 or min(n) < 0 or n.sum() == 0
        or prior.shape != (4, 4) or not np.all(prior >= 0)
        or not np.allclose(prior.sum(1), 1, rtol=0, atol=1e-13)
        or utility.shape != (4, 4, len(menu.RULES))
        or not np.all((-0.1 <= utility) & (utility <= 0.25))
    ):
        raise ValueError("inputs")
    n = n.astype(np.int64)
    budget = int(n.sum())
    allowed = menu.MENUS[scope]
    start = np.zeros((4, len(menu.RULES)), dtype=np.int64)
    start[:, 0] = n
    points = start[None]
    p = np.ones(1)
    for turn in range(100):
        w = np.einsum("i,ibj->bj", p, points)
        _, _, g = pooled.envelope(n, prior, utility, w)
        proposal = vertex(n.tolist(), budget, g.tolist(), allowed)
        gap = float((g * (proposal - w)).sum())
        if gap < -2e-14:
            raise ArithmeticError("maximum")
        if gap < 1e-11:
            break
        if not (points == proposal).all((1, 2)).any():
            points = np.concatenate((points, proposal[None]))
            p = np.r_[p, 0.]
        q = np.einsum("ibj,bzj->ibz", points, utility)
        q /= np.maximum(n, 1)[None, :, None]
        p = pooled.correct(q, p, n / budget, prior)
    tickets = pooled.allocate(p)
    keep = tickets > 0
    record = {
        "scope": scope, "counts": n.tolist(), "budget": budget,
        "histograms": points[keep].tolist(), "tickets": tickets[keep].tolist(),
        "iterations": turn + 1,
    }
    lo, hi = bound(record, prior.tolist(), utility.tolist())
    if hi - lo > 10**7:
        raise ArithmeticError(("unclosed tangent", hi - lo, len(tickets)))
    record["limits"] = [lo, hi]
    return record
