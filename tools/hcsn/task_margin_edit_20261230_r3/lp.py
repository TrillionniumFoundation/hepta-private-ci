"""Bounded direct LP edits with hard old-sign margins on training rows."""
import hashlib
import time

import numpy as np
from scipy.optimize import linprog

from .guard import certify, materialize, score


CANDIDATES = (("p0", 0.), ("p5", .05), ("p25", .25), ("p100", 1.))
L1_PENALTY = .01
STORED_L1_BUDGET = 4.
SOLVER_L1_BUDGET = 3.96
MARGIN_FLOOR = 1e-4
SOLVER_MARGIN_FACTOR = 1.1
SOLVER_OPTIONS = dict(presolve=True, maxiter=10000, time_limit=10.,
    primal_feasibility_tolerance=1e-9, dual_feasibility_tolerance=1e-9,
    simplex_dual_edge_weight_strategy="steepest-devex")


def build_problem(x, labels, edit, beta0, old_scores, gamma):
    """Variables are beta[24], |beta-beta0| epigraph[24], edit hinge slacks."""
    d, n_edit = x.shape[1], int(edit.sum())
    size = 2 * d + n_edit
    objective = np.zeros(size)
    objective[d:2*d] = L1_PENALTY
    objective[2*d:] = 1. / n_edit
    rows, rhs = [], []
    static = np.zeros((n_edit, size))
    static[:, :d] = -labels[edit, None] * x[edit]
    static[:, 2*d:] = -np.eye(n_edit)
    rows.append(static)
    rhs.append(-np.ones(n_edit))
    required = np.maximum(gamma * np.abs(old_scores[~edit]), MARGIN_FLOOR)
    signs = np.where(old_scores[~edit] > 0, 1, -1)
    if gamma > 0:
        protected = np.zeros((int((~edit).sum()), size))
        protected[:, :d] = -signs[:, None] * x[~edit]
        rows.append(protected)
        rhs.append(-SOLVER_MARGIN_FACTOR * required)
    upper, lower = np.zeros((d, size)), np.zeros((d, size))
    upper[:, :d], upper[:, d:2*d] = np.eye(d), -np.eye(d)
    lower[:, :d], lower[:, d:2*d] = -np.eye(d), -np.eye(d)
    rows.extend((upper, lower))
    rhs.extend((beta0, -beta0))
    budget = np.zeros((1, size))
    budget[:, d:2*d] = 1.
    rows.append(budget)
    rhs.append(np.array([SOLVER_L1_BUDGET]))
    bounds = [(None, None)] * d + [(0., None)] * (d + n_edit)
    return objective, np.vstack(rows), np.concatenate(rhs), bounds, signs, required


def fit_candidates(design, labels, kinds, prior):
    """Four predeclared LP calls; return finite fields and explicit admission flags."""
    if any(np.iscomplexobj(v) for v in (design, labels, prior)):
        raise ValueError("Real training data and stored prior required")
    h, y = np.asarray(design, dtype=np.float64), np.asarray(labels, dtype=np.float64)
    kinds, prior = np.asarray(kinds), np.asarray(prior)
    if (h.ndim != 2 or h.shape[1] != 24 or y.shape != (len(h),)
            or kinds.shape != y.shape or prior.shape != (2, 24)
            or prior.dtype != np.dtype("<f4") or not np.array_equal(prior[0], -prior[1])):
        raise ValueError("Fixed 24-feature and centered F32 prior contract required")
    if (not np.isfinite(h).all() or not np.isfinite(prior).all()
            or np.max(abs(h), initial=0.) > 1 + 2e-12
            or not np.isin(y, (-1., 1.)).all()
            or not np.isin(kinds, ("static", "markov", "forced")).all()):
        raise ValueError("Bounded finite training features and declared families required")
    edit = kinds == "static"
    if not edit.any() or not (~edit).any():
        raise ValueError("Both edit and protection training rows required")
    rms = np.sqrt(np.maximum(np.mean(h*h, axis=0), 1e-12))
    x = h / rms
    old_coefficient = prior[1].astype(np.float64) - prior[0].astype(np.float64)
    beta0 = rms * old_coefficient
    old_scores = score(prior, h)
    old_predictions = np.where(old_scores > 0, 1, -1)
    fields, diagnostics = {"prior": prior.copy()}, {}
    for name, gamma in CANDIDATES:
        started = time.perf_counter()
        c, a, b, bounds, signs, required = build_problem(x, y, edit, beta0, old_scores, gamma)
        info = dict(gamma=gamma, hard_protection=gamma > 0,
                    lp_variables=len(c), lp_inequalities=len(b),
                    solver="highs-ds", solver_options=dict(SOLVER_OPTIONS),
                    admitted=False)
        try:
            solving = time.perf_counter()
            result = linprog(c, A_ub=a, b_ub=b, bounds=bounds,
                             method="highs-ds", options=SOLVER_OPTIONS)
            info.update(solver_seconds=time.perf_counter() - solving,
                        solver_status=int(result.status), solver_success=bool(result.success),
                        solver_message=str(result.message), simplex_iterations=int(result.nit))
            if result.status != 0 or not result.success:
                info["status"] = "rejected_solver_status"
                diagnostics[name] = info
                continue
            decision = np.asarray(result.x, dtype=np.float64)
            if decision.shape != c.shape or not np.isfinite(decision).all():
                raise ValueError("LP did not return finite named decision variables")
            marginal = np.asarray(result.ineqlin.marginals)
            stationarity = c - a.T @ marginal - result.lower.marginals - result.upper.marginals
            violation = max(0., float(np.max(a @ decision - b)),
                            float(np.max(-decision[24:])))
            primal_objective = float(c @ decision)
            dual_objective = float(b @ marginal)
            dual_gap = abs(primal_objective - dual_objective)
            residual = float(np.max(abs(stationarity)))
            numeric_ok = (violation <= 1e-7 and residual <= 1e-7
                          and dual_gap <= 1e-7 * (1 + abs(primal_objective))
                          and float(np.max(marginal)) <= 1e-7
                          and float(np.min(result.lower.marginals[24:])) >= -1e-7)
            info.update(primal_objective=primal_objective, dual_objective=dual_objective,
                        absolute_duality_gap=dual_gap,
                        maximum_primal_constraint_violation=violation,
                        maximum_stationarity_residual=residual,
                        numerical_optimality_checks_pass=numeric_ok)
            field = materialize(decision[:24], rms)
            fields[name] = field
            selected = ~edit if gamma > 0 else np.zeros(len(h), dtype=bool)
            guarantee = certify(field, prior, h[selected],
                signs if gamma > 0 else np.empty(0, dtype=int),
                required if gamma > 0 else np.empty(0), rms, STORED_L1_BUDGET)
            actual = score(field, h)
            prediction = np.where(actual > 0, 1, -1)
            changes = int(np.sum(prediction[~edit] != old_predictions[~edit]))
            admitted = numeric_ok and guarantee["accepted"]
            if admitted and gamma > 0 and changes:
                raise ValueError("Stored margin certificate contradicts the actual consumer")
            info.update(status="admitted" if admitted else "rejected_post_materialization",
                        admitted=admitted, stored_guarantee=guarantee,
                        stored_field_sha256=hashlib.sha256(field.tobytes()).hexdigest(),
                        training_static_accuracy=float(np.mean(prediction[edit] == y[edit])),
                        training_protected_prediction_changes=changes,
                        training_protected_label_accuracy=float(np.mean(prediction[~edit] == y[~edit])),
                        training_static_hinge=float(np.mean(np.maximum(0., 1 - y[edit] * actual[edit]))),
                        requested_protected_margin_min=float(np.min(required)) if gamma > 0 else None,
                        requested_protected_margin_max=float(np.max(required)) if gamma > 0 else None)
        except (ValueError, FloatingPointError, np.linalg.LinAlgError) as error:
            info.update(status="rejected_numeric", admitted=False, error=str(error))
        finally:
            info["total_candidate_seconds"] = time.perf_counter() - started
            diagnostics[name] = info
    return fields, dict(
        candidates=diagnostics, training_rows=len(h), edit_rows=int(edit.sum()),
        protected_rows=int((~edit).sum()), rms=rms.tolist(),
        prior_static_accuracy=float(np.mean(old_predictions[edit] == y[edit])),
        prior_protected_label_accuracy=float(np.mean(old_predictions[~edit] == y[~edit])),
        training_feature_f64le_sha256=hashlib.sha256(np.asarray(h, dtype="<f8").tobytes()).hexdigest(),
        training_labels_i8_sha256=hashlib.sha256(np.asarray(y, dtype="i1").tobytes()).hexdigest(),
        requested_lp_calls=len(CANDIDATES), actual_lp_calls=len(diagnostics),
        gradients_used=False, gradient_optimizer_steps=0,
        optimization_scope="Explicit bounded convex LP solved by dual simplex; not an optimization-free or general knowledge-writing procedure.",
        inequality_storage_scope="Individual protected feature rows are retained. A quadratic QR/Gram summary alone does not determine these old-sign halfspaces.")
