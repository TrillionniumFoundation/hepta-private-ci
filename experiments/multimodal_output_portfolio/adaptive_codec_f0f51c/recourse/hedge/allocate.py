"""Exchange probability cuts and price missing causal asset columns until the bounds meet."""

import numpy as np
from scipy.optimize import linprog

from market_joint import CAP, STOP, UNIT, Asset, design, record, reference, worst

SCALE = 4096.0


def round_lottery(book, assets, x):
    # An undershoot at each root is assigned to the no-payment reference asset.
    weights = np.zeros(len(x), np.int64)
    root = np.array([a.root for a in assets])
    for b in range(4):
        hit = root == b
        vals = np.maximum(x[hit], 0)
        weights[hit] = np.floor(UNIT * vals / vals.sum()).astype(np.int64)
        idx = assets.index(Asset(b, "S", STOP))
        weights[idx] += UNIT - weights[hit].sum()

    def allocation():
        return {a: int(k) for a, k in zip(assets, weights, strict=True) if k > 0}

    # LP feasibility tolerances can leave a tiny excess. Remove only paid mass.
    for _ in range(len(assets) + 1):
        diff = book.exact_cost(allocation()) - CAP
        if diff <= 0:
            return allocation()
        rates = [
            book.prob[a.root] * book.feature(a)[9] if k > 0 else 0
            for k, a in zip(weights, assets, strict=True)
        ]
        j = int(np.argmax(rates))
        remove = min(
            weights[j], max(1, int(np.ceil(float(diff) * UNIT / rates[j])) + 1)
        )
        weights[j] -= remove
        weights[assets.index(Asset(assets[j].root, "S", STOP))] += remove
    raise ArithmeticError("unrepairable credit excess")


def restricted(book, assets, cuts):
    roots = np.array([a.root for a in assets])
    x = np.stack([book.feature(a) for a in assets])
    fees = x[:, 9] * book.prob[roots]
    c = np.array([v[0] for v in cuts])
    g = np.stack([v[1] for v in cuts])
    rates = np.einsum("ijd,jd->ij", g[:, roots], x)
    # Center on stopping in S before scaling to preserve the small economic differences.
    ref = np.array([assets.index(Asset(b, "S", STOP)) for b in range(4)])
    intercept = rates[:, ref]
    rhs = np.r_[SCALE * (c + intercept.sum(1)), CAP]
    aub = np.vstack(
        [
            np.c_[SCALE * (intercept[:, roots] - rates), np.ones(len(c))],
            np.r_[fees, 0.0],
        ]
    )
    aeq = np.c_[np.eye(4)[roots].T, np.zeros(4)]
    out = linprog(
        np.r_[np.zeros(len(assets)), -1.0],
        A_ub=aub,
        b_ub=rhs,
        A_eq=aeq,
        b_eq=np.ones(4),
        bounds=[(0, None)] * len(assets) + [(None, None)],
        method="highs-ds",
        options={
            "primal_feasibility_tolerance": 1e-9,
            "dual_feasibility_tolerance": 1e-9,
        },
    )
    if not out.success:
        raise ArithmeticError(out.message)
    prices = np.maximum(0.0, -out.ineqlin.marginals)
    alpha = prices[:-1] / prices[:-1].sum()
    mu = prices[-1] / SCALE
    return out.x[:-1], alpha, mu


def optimize(book, task, tol=5e-10, maxiter=256):
    _, _, p = design(task)
    alloc = reference()
    assets = list(alloc)
    baseline = book.aggregate(alloc)
    cuts = [book.cut(baseline, t) for t in ([0.0, 0.5, 1.0] if p is None else [p])]
    lower, upper = 0.0, float("inf")
    gap_history = []
    best = alloc
    for _ in range(maxiter):
        x, alpha, mu = restricted(book, assets, cuts)
        curr = round_lottery(book, assets, x)
        y = book.aggregate(curr)
        value, t = worst(book.value(curr) - book.base, p)
        if value > lower + 1e-14:
            best = curr
            lower = value
        g = np.einsum("i,ijk->jk", alpha, np.stack([v[1] for v in cuts]))
        columns = book.price(task, g, mu)
        bound = float(
            sum(a * v[0] for a, v in zip(alpha, cuts, strict=True))
            + mu * CAP
            + sum(v for v, _ in columns)
        )
        if bound < upper:
            upper = bound
            dual = {
                "mu": float(mu),
                "cuts": [
                    {**item[2], "alpha": float(a)}
                    for a, item in zip(alpha, cuts, strict=True)
                    if a > 0
                ],
            }
        gap_history.append([lower, upper])
        if upper < lower - 2e-13:
            raise ArithmeticError("inverted bound")
        if upper <= lower + tol:
            return {
                "task": task,
                "lottery": record(best),
                "dual": dual,
                "iterations": len(gap_history),
                "columns": len(assets),
                "numeric": [lower, upper],
                "gap_path": gap_history,
            }
        for _, a in columns:
            if a not in assets:
                assets.append(a)
        cuts.append(book.cut(y, t))
    raise ArithmeticError(f"unclosed {task} {lower} {upper} {len(assets)}")
