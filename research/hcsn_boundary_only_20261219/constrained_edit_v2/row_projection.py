"""Convex projection of one editable weight row onto affine and L1 constraints.

All claims concern the retained numerical equality system. Original unscaled
equalities are checked again. Solver failure is not a mathematical infeasibility
proof. A returned primal/dual gap is a computed floating-point diagnostic.
"""

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, minimize


class ProjectionRejected(ValueError):
    def __init__(self, code, message, diagnostics):
        super().__init__(message)
        self.code, self.diagnostics = code, diagnostics


def maximum(value):
    return float(np.max(np.abs(value), initial=0.))


def _record(result):
    return {"success": bool(result.success), "status": int(result.status),
            "message": str(result.message), "iterations": int(getattr(result, "nit", 0)),
            "crossover_iterations": int(getattr(result, "crossover_nit", 0)),
            "objective": None if result.fun is None else float(result.fun)}


def project(original, equalities, rhs, budget, *, rank_relative_tolerance=1e-12,
            rank_absolute_tolerance=1e-12, constraint_tolerance=1e-9,
            objective_tolerance=1e-9, budget_guard=1e-11, max_iterations=300):
    """Minimize half the squared row edit with equality and absolute-sum limits.

The caller validates real finite inputs and positive tolerances. The constrained
QP uses budget - budget_guard, leaving arithmetic room for the final hard gate.
Already-feasible equality projections do not spend that guard. All candidates
are checked against the requested budget, including its floating-point value.
"""
    w, A, h = np.asarray(original), np.asarray(equalities), np.asarray(rhs)
    d = {"original": w.copy(), "equalities": A.copy(), "rhs": h.copy(),
         "requested_editable_budget": float(budget), "all_feasible_edits_excluded": False,
         "counts": {"svd_calls": 0, "minimum_l1_lp_calls": 0, "qp_calls": 0,
                    "dual_lp_calls": 0, "optimizer_iterations": 0}}

    def reject(code, message):
        d["status"] = code
        raise ProjectionRejected(code, message, d)

    if budget < 0:
        reject("locked_entries_exceed_budget", "Locked weights already exceed the row budget")
    k = len(w)
    if k == 0:
        if maximum(h) > constraint_tolerance:
            reject("no_editable_coordinates", "The fixed row cannot attain its required affine change")
        d.update({"status": "unchanged_fixed_row", "candidate": w.copy(), "primal_dual_gap": 0.})
        return d
    scale = np.maximum(np.max(np.abs(A), axis=1), 1.)
    scaled_A, scaled_h = A / scale[:, None], h / scale
    U, singular, Vh = np.linalg.svd(scaled_A, full_matrices=True)
    d["counts"]["svd_calls"] += 1
    cutoff = max(rank_absolute_tolerance, rank_relative_tolerance * singular[0])
    rank = int(np.count_nonzero(singular > cutoff))
    E = Vh[:rank]
    reduced_h = (U[:, :rank].T @ scaled_h) / singular[:rank]
    unconstrained = w + E.T @ (reduced_h - E @ w)
    residual = A @ unconstrained - h
    d.update({"scaled_singular_values": singular, "rank_cutoff": float(cutoff),
              "numerical_rank": rank, "reduced_equalities": E, "reduced_rhs": reduced_h,
              "equality_projection": unconstrained.copy(), "equality_residual": residual,
              "equality_projection_l1": float(np.sum(np.abs(unconstrained)))})
    if not all(np.isfinite(x).all() for x in (E, reduced_h, unconstrained, residual)):
        reject("nonfinite_equalities", "The numerical equality reduction is nonfinite")
    if maximum(residual) > constraint_tolerance:
        reject("numerical_equality_conflict", "The retained numerical-rank equations do not satisfy the original observations")
    if np.sum(np.abs(unconstrained)) <= budget:
        multiplier = E @ (w - unconstrained)
        dual_minimizer = w - E.T @ multiplier
        primal = .5 * float(np.dot(unconstrained - w, unconstrained - w))
        lower_bound = .5 * float(np.dot(w, w) - np.dot(dual_minimizer, dual_minimizer)) - float(np.dot(multiplier, reduced_h))
        d.update({"status": "unconstrained_projection_within_budget", "candidate": unconstrained,
                  "equality_multiplier": multiplier, "l1_multiplier": 0.,
                  "primal_objective": primal, "computed_dual_lower_bound": lower_bound,
                  "stationarity_residual": unconstrained - w + E.T @ multiplier,
                  "primal_dual_gap": primal - lower_bound})
        if not np.isfinite([primal, lower_bound]).all() or abs(primal - lower_bound) > objective_tolerance * max(1., abs(primal), abs(lower_bound)):
            reject("dual_gap_not_qualified", "The unconstrained projection has an unacceptable computed objective gap")
        return d
    guarded = budget - budget_guard
    d["guarded_editable_budget"] = float(guarded)
    if guarded < 0:
        reject("insufficient_numerical_budget_margin", "The requested budget has no room for the declared arithmetic guard")
    eye = np.eye(k)
    inequalities = np.block([[eye, -eye], [-eye, -eye]])
    equalities_epigraph = np.column_stack((E, np.zeros_like(E)))
    bounds = [(None, None)] * k + [(0., None)] * k
    lp = linprog(np.r_[np.zeros(k), np.ones(k)], A_ub=inequalities,
                 b_ub=np.zeros(2 * k), A_eq=equalities_epigraph if rank else None,
                 b_eq=reduced_h if rank else None, bounds=bounds, method="highs",
                 options={"primal_feasibility_tolerance": 1e-9,
                          "dual_feasibility_tolerance": 1e-9})
    d["counts"]["minimum_l1_lp_calls"] += 1
    d["counts"]["optimizer_iterations"] += int(getattr(lp, "nit", 0)) + int(getattr(lp, "crossover_nit", 0))
    d["minimum_l1_lp"] = _record(lp)
    if not lp.success:
        code = "lp_reported_infeasible" if lp.status == 2 else "lp_outcome_unknown"
        reject(code, "The feasibility LP did not return a qualified candidate; mathematical infeasibility is not asserted")
    start = np.asarray(lp.x[:k])
    lp_residual = A @ start - h
    lower_multiplier = np.asarray(lp.eqlin.marginals) if rank else np.empty(0)
    dual_scale = max(1., maximum(E.T @ lower_multiplier))
    lower_multiplier = lower_multiplier / dual_scale
    lower_bound = float(np.dot(reduced_h, lower_multiplier))
    minimum_l1 = float(np.sum(np.abs(start)))
    d["minimum_l1_lp"].update({"candidate": start, "original_equality_residual": lp_residual,
                               "candidate_l1": minimum_l1, "dual_multiplier": lower_multiplier,
                               "dual_norm": maximum(E.T @ lower_multiplier),
                               "computed_lower_bound": lower_bound})
    if not all(np.isfinite(x).all() for x in (start, lp_residual, lower_multiplier)) or not np.isfinite(lower_bound):
        reject("nonfinite_lp", "The LP output is not finite")
    if maximum(lp_residual) > constraint_tolerance:
        reject("lp_constraint_residual", "LP output violates original unscaled equalities")
    if minimum_l1 > guarded:
        if lower_bound > budget + constraint_tolerance:
            reject("numerical_minimum_l1_exceeds_budget", "A computed LP dual lower bound exceeds the requested budget; this is a numerical exclusion, not an exact arithmetic proof")
        reject("insufficient_numerical_budget_margin", "No verified LP point lies inside the guarded budget; boundary feasibility remains possible")
    z0 = np.r_[start, np.abs(start)]
    upper = np.vstack((inequalities, np.r_[np.zeros(k), np.ones(k)]))
    upper_rhs = np.r_[np.zeros(2 * k), guarded]
    constraints = [LinearConstraint(upper, -np.inf, upper_rhs)]
    if rank:
        constraints.insert(0, LinearConstraint(equalities_epigraph, reduced_h, reduced_h))

    def objective(value):
        change = value[:k] - w
        return .5 * float(np.dot(change, change))

    def derivative(value):
        return np.r_[value[:k] - w, np.zeros(k)]

    qp = minimize(objective, z0, jac=derivative, method="SLSQP", constraints=constraints,
                  bounds=Bounds(np.r_[np.full(k, -np.inf), np.zeros(k)], np.inf),
                  options={"ftol": 1e-13, "maxiter": max_iterations})
    d["counts"]["qp_calls"] += 1
    d["counts"]["optimizer_iterations"] += int(getattr(qp, "nit", 0))
    d["qp"] = _record(qp)
    x = np.asarray(qp.x[:k])
    d["candidate"] = x
    residual, norm = A @ x - h, float(np.sum(np.abs(x)))
    d.update({"candidate_equality_residual": residual, "candidate_l1": norm})
    if not np.isfinite(x).all() or not np.isfinite(residual).all() or not np.isfinite(norm):
        reject("nonfinite_qp", "The QP output is not finite")
    if maximum(residual) > constraint_tolerance or norm > budget:
        reject("qp_constraint_residual", "The QP candidate violates an original equality or the hard row budget")

    # Independent convex dual check in x-space. Any lambda and tau >= 0 give
    # a lower bound through soft thresholding, independent of SLSQP status.
    zeros = np.flatnonzero(np.abs(x) <= 1e-9)
    signs = np.sign(x)
    signs[zeros] = 0.
    r, nz = rank, len(zeros)
    matrix = np.column_stack((E.T, signs, np.eye(k)[:, zeros]))
    stationarity = np.column_stack((matrix, -np.ones(k)))
    upper_dual = [stationarity, np.column_stack((-matrix, -np.ones(k)))]
    rhs_dual = [w - x, x - w]
    if nz:
        subgradient = np.zeros((2 * nz, r + 1 + nz + 1))
        subgradient[:, r] = -1.
        subgradient[:nz, r + 1:r + 1 + nz] = np.eye(nz)
        subgradient[nz:, r + 1:r + 1 + nz] = -np.eye(nz)
        upper_dual.append(subgradient)
        rhs_dual.append(np.zeros(2 * nz))
    dual_bounds = ([(None, None)] * r + [(0., None)]
                   + [(None, None)] * nz + [(0., None)])
    dual = linprog(np.r_[np.zeros(r + 1 + nz), 1.], A_ub=np.vstack(upper_dual),
                   b_ub=np.concatenate(rhs_dual), bounds=dual_bounds, method="highs",
                   options={"primal_feasibility_tolerance": 1e-9,
                            "dual_feasibility_tolerance": 1e-9})
    d["counts"]["dual_lp_calls"] += 1
    d["counts"]["optimizer_iterations"] += int(getattr(dual, "nit", 0)) + int(getattr(dual, "crossover_nit", 0))
    d["dual_lp"] = _record(dual)
    if not dual.success or dual.x is None or not np.isfinite(dual.x).all():
        reject("dual_check_unknown", "The independent convex dual check did not complete")
    lam, tau = dual.x[:r], float(dual.x[r])
    value = w - E.T @ lam
    soft = np.sign(value) * np.maximum(np.abs(value) - tau, 0.)
    primal = objective(qp.x)
    bound = .5 * float(np.dot(w, w) - np.dot(soft, soft)) - float(np.dot(lam, reduced_h)) - tau * budget
    gap = primal - bound
    threshold = objective_tolerance * max(1., abs(primal), abs(bound))
    d.update({"equality_multiplier": lam, "l1_multiplier": tau,
              "primal_objective": primal, "computed_dual_lower_bound": bound,
              "primal_dual_gap": gap, "objective_gap_tolerance": threshold,
              "soft_threshold_stationarity_error": maximum(x - soft),
              "guarded_budget_slack": guarded - norm,
              "dual_scope": "Floating-point dual bound for retained rank-reduced equalities and requested budget; full arithmetic error is not bounded"})
    if not np.isfinite([gap, bound, primal, tau]).all() or tau < 0 or abs(gap) > threshold:
        reject("dual_gap_not_qualified", "The candidate did not attain the declared computed primal-dual gap")
    d["status"] = "budget_constrained_projection"
    return d
