"""Minimum-energy frozen-head updates for full-vocabulary greedy margins.

The numerical solver works in the hard-preservation nullspace. Its diagnostics
are floating-point observations, not interval bounds or model-quality claims.
"""
from dataclasses import dataclass
import time

import numpy as np
from scipy import sparse


@dataclass
class MarginProblem:
    hidden: np.ndarray
    logits: np.ndarray
    targets: np.ndarray
    writable: np.ndarray
    protection: np.ndarray
    lift: np.ndarray
    constraint: sparse.csc_matrix
    lower: np.ndarray
    metric: np.ndarray
    margin: float
    rank: int
    labels: list


def _real(value, name, ndim):
    raw = np.asarray(value)
    if raw.dtype.kind not in "fiu" or raw.ndim != ndim:
        raise ValueError(f"{name}: finite real array of dimension {ndim} required")
    out = np.asarray(raw, dtype=np.float64)
    if not np.isfinite(out).all():
        raise ValueError(f"{name}: nonfinite values")
    return out


def _indices(value, name):
    out = np.asarray(value)
    if out.ndim != 1 or out.dtype.kind not in "iu":
        raise ValueError(f"{name}: integer vector required")
    return out.astype(np.int64)


def make_problem(hidden, logits, targets, writable, protection, *, margin=1.0,
                 metric=None, rank_rtol=1e-12):
    h = _real(hidden, "hidden", 2)
    z = _real(logits, "logits", 2)
    p = _real(protection, "protection", 2)
    y, s = _indices(targets, "targets"), _indices(writable, "writable")
    steps, width = h.shape
    if not steps or not width or z.shape[0] != steps or not z.shape[1]:
        raise ValueError("empty or inconsistent target observations")
    if p.shape[1] != width or y.shape != (steps,):
        raise ValueError("inconsistent protection or target shape")
    if len(s) == 0 or len(set(s.tolist())) != len(s):
        raise ValueError("writable set must be nonempty and unique")
    if np.any(s < 0) or np.any(s >= z.shape[1]) or not set(y).issubset(set(s)):
        raise ValueError("target or writable token outside its allowed range")
    if not np.isfinite(margin) or margin <= 0 or not 0 < rank_rtol < 1:
        raise ValueError("positive finite margin and rank tolerance required")
    q = np.ones(width) if metric is None else _real(metric, "metric", 1)
    if q.shape != (width,) or np.any(q <= 0):
        raise ValueError("diagonal metric must be strictly positive")
    scale = np.sqrt(q)
    if p.shape[0]:
        _, singular, vh = np.linalg.svd(p / scale, full_matrices=True)
        cutoff = rank_rtol * (singular[0] if len(singular) else 0.0)
        rank = int(np.sum(singular > cutoff))
        null = vh[rank:].T
    else:
        rank, null = 0, np.eye(width)
    lift = null / scale[:, None]
    reduced = h @ lift
    free = lift.shape[1]
    lookup = {int(token): i for i, token in enumerate(s)}
    outside = np.ones(z.shape[1], dtype=bool)
    outside[s] = False
    rows, cols, values, rhs, labels = [], [], [], [], []

    def add(step, target_column, rival_column, threshold, rival_token):
        row = len(rhs)
        indices = np.arange(free)
        rows.extend([row] * free)
        cols.extend((target_column * free + indices).tolist())
        values.extend(reduced[step].tolist())
        if rival_column is not None:
            rows.extend([row] * free)
            cols.extend((rival_column * free + indices).tolist())
            values.extend((-reduced[step]).tolist())
        rhs.append(float(threshold))
        labels.append({"step": step, "rival": rival_token,
                       "outside_group": rival_column is None})

    for t, target in enumerate(y):
        target = int(target)
        c = lookup[target]
        for token in s:
            token = int(token)
            if token != target:
                add(t, c, lookup[token], z[t, token] - z[t, target] + margin, token)
        if outside.any():
            indices = np.flatnonzero(outside)
            rival = int(indices[np.argmax(z[t, indices])])
            add(t, c, None, z[t, rival] - z[t, target] + margin, rival)
    matrix = sparse.csc_matrix((values, (rows, cols)),
                               shape=(len(rhs), free * len(s)))
    if not np.isfinite(matrix.data).all() or not np.isfinite(rhs).all():
        raise ValueError("overflow while constructing constraints")
    return MarginProblem(h, z, y, s, p, lift, matrix, np.array(rhs), q,
                         float(margin), rank, labels)


def evaluate(problem, update):
    u = _real(update, "update", 2)
    if u.shape != (problem.hidden.shape[1], len(problem.writable)):
        raise ValueError("update shape differs")
    candidate = problem.logits.copy()
    candidate[:, problem.writable] += problem.hidden @ u
    margins = []
    for row, target in zip(candidate, problem.targets):
        rivals = row.copy()
        rivals[target] = -np.inf
        margins.append(float(row[target] - np.max(rivals)))
    protected = problem.protection @ u
    energy = float(0.5 * np.sum(problem.metric[:, None] * u * u))
    return {"margins": margins, "minimum_margin": min(margins),
            "protection_residual_max": float(np.max(np.abs(protected), initial=0)),
            "energy": energy, "update_frobenius": float(np.linalg.norm(u))}


def solve_margin(problem, *, max_iter=100000, tolerance=1e-9):
    """Solve the constrained problem once; never replace an infeasible outcome."""
    import osqp

    started = time.monotonic()
    g, b = problem.constraint, problem.lower
    n = g.shape[1]
    result = {"schema": "pft.greedy-margin-qp.v1", "accepted": False,
              "constraints": g.shape[0], "variables": n,
              "protection_rank": problem.rank, "osqp_version": osqp.__version__,
              "numeric_evidence": "floating_point_diagnostics"}
    if n == 0:
        u = np.zeros((problem.hidden.shape[1], len(problem.writable)))
        diag = evaluate(problem, u)
        result.update(diag, status="no_free_parameters",
                      accepted=bool(np.all(b <= 0)), iterations=0,
                      wall_seconds=time.monotonic() - started)
        return u, result
    solver = osqp.OSQP()
    solver.setup(P=sparse.eye(n, format="csc"), q=np.zeros(n), A=g,
                 l=b, u=np.full(len(b), np.inf), verbose=False,
                 eps_abs=tolerance, eps_rel=tolerance, max_iter=max_iter,
                 polishing=True, adaptive_rho_interval=50, check_termination=25)
    raw = solver.solve(raise_error=False)
    result.update(status=raw.info.status, status_value=int(raw.info.status_val),
                  iterations=int(raw.info.iter), solve_seconds=float(raw.info.solve_time))
    if raw.info.status_val != 1 or not np.isfinite(raw.x).all():
        result["wall_seconds"] = time.monotonic() - started
        return None, result
    free = problem.lift.shape[1]
    reduced_update = raw.x.reshape((free, len(problem.writable)), order="F")
    update = problem.lift @ reduced_update
    diag = evaluate(problem, update)
    dual = np.maximum(-raw.y, 0.0)
    pullback = np.asarray(g.T @ dual)
    slack = np.asarray(g @ raw.x - b)
    primal = float(0.5 * raw.x @ raw.x)
    dual_value = float(b @ dual - 0.5 * pullback @ pullback)
    stationarity = float(np.linalg.norm(raw.x - pullback, ord=np.inf))
    gap = primal - dual_value
    result.update(diag, dual_value=dual_value, gap=gap,
                  stationarity_inf=stationarity,
                  constraint_violation=float(max(0.0, -np.min(slack, initial=0))),
                  complementarity_inf=float(np.max(np.abs(dual * slack), initial=0)))
    scale = max(1.0, primal)
    result["accepted"] = bool(
        diag["minimum_margin"] >= problem.margin - 1e-7
        and diag["protection_residual_max"] <= 1e-8
        and stationarity <= 1e-6 * max(1.0, np.linalg.norm(raw.x, ord=np.inf))
        and abs(gap) <= 1e-6 * scale)
    result["wall_seconds"] = time.monotonic() - started
    return update, result


def solve_cross_equalities(problem):
    """Generalized old cross-prefix equality construction, with the old rank gate."""
    started = time.monotonic()
    h, z, p = problem.hidden, problem.logits, problem.protection
    desired = np.zeros((len(h), len(problem.writable)))
    columns = {int(token): i for i, token in enumerate(problem.writable)}
    for t, target in enumerate(problem.targets):
        desired[t, columns[int(target)]] = np.max(z[t]) + problem.margin - z[t, target]
    a = np.vstack([h, p])
    b = np.vstack([desired, np.zeros((len(p), len(problem.writable)))])
    aq = a / np.sqrt(problem.metric)
    kernel = aq @ aq.T
    spectrum = np.linalg.eigvalsh(kernel)
    condition = float(spectrum[-1] / spectrum[0]) if spectrum[0] > 0 else None
    result = {"schema": "pft.cross-prefix-equality.v1", "accepted": False,
              "kernel_dimension": len(kernel), "condition": condition}
    if condition is None or condition > 1e8:
        result.update(status="rank_or_condition_rejected", wall_seconds=time.monotonic() - started)
        return None, result
    update = (a.T / problem.metric[:, None]) @ np.linalg.solve(kernel, b)
    residual = float(np.linalg.norm(a @ update - b))
    result.update(evaluate(problem, update), equality_residual=residual,
                  status="solved", wall_seconds=time.monotonic() - started)
    result["accepted"] = bool(residual <= 1e-8 * max(1.0, np.linalg.norm(b)))
    return update, result
