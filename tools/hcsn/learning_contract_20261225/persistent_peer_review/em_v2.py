"""The original marked EM update, with every real E, Q and value call recorded."""
import numpy as np
from scipy.optimize import minimize
from source_guard import load

ORIGINAL = load("em")


def em_step(model, weights, lower, upper, ledger, *, maxiter=100, max_backtracks=30):
    """Preserve the original mathematical update and expose all its operation costs."""
    w = np.array(weights, dtype=float, copy=True)
    lower, upper = np.asarray(lower, dtype=float), np.asarray(upper, dtype=float)
    if (w.shape != (model.dim,) or lower.shape != w.shape or upper.shape != w.shape
            or not all(np.isfinite(v).all() for v in (w, lower, upper))
            or np.any(lower > upper) or np.any(w < lower) or np.any(w > upper)):
        raise ValueError("finite parameter box containing the iterate required")
    if any(isinstance(v, bool) or not isinstance(v, int) or v < 1 for v in (maxiter, max_backtracks)):
        raise ValueError("positive integer M-solve and line-search budgets required")
    with np.errstate(over="ignore", invalid="ignore"):
        corners = np.maximum(abs(np.minimum(model.X*lower, model.X*upper).sum(axis=-1)),
                             abs(np.maximum(model.X*lower, model.X*upper).sum(axis=-1)))
    if not np.isfinite(corners).all() or np.any(corners > model.grid.drift_limit*(1+2e-14)):
        raise ValueError("entire parameter box must satisfy the fixed drift contract")
    started_at = len(ledger.records)
    posterior = ledger.call("posterior", lambda: ORIGINAL.expected_event_counts(model, w), w, role="E")
    counts = posterior["counts"]
    before = ledger.call("observed", lambda: model.objective(w), w, role="before")

    def surrogate(candidate, role):
        return ledger.call("surrogate", lambda: ORIGINAL.surrogate_value_gradient(model, candidate, counts),
                           candidate, role=role)

    q_before, _ = surrogate(w, "q_before")
    optimizer_calls = 0

    def objective(candidate):
        nonlocal optimizer_calls
        optimizer_calls += 1
        return surrogate(candidate, "optimizer")

    solved = minimize(objective, w, jac=True, method="L-BFGS-B", bounds=list(zip(lower, upper)),
                      options={"maxiter": maxiter, "ftol": 1e-13, "gtol": 1e-9, "maxls": 30})
    proposed = np.asarray(solved.x)
    if not np.isfinite(proposed).all() or np.any(proposed < lower) or np.any(proposed > upper):
        raise ArithmeticError("conditional optimizer returned an invalid parameter vector")
    q_proposed, grad_proposed = surrogate(proposed, "q_proposed")
    stationarity = float(np.max(abs(proposed-np.clip(proposed-grad_proposed, lower, upper))))
    after, q_after, alpha, accepted, trials = before, q_before, 0., False, 0
    updated = w.copy()
    for backtrack in range(max_backtracks):
        trial_alpha = .5**backtrack
        candidate = w+trial_alpha*(proposed-w)
        q_trial, _ = surrogate(candidate, "q_trial")
        loss_trial = ledger.call("observed", lambda: model.objective(candidate), candidate, role="trial")
        trials += 1
        if q_trial <= q_before and loss_trial <= before:
            updated, after, q_after, alpha, accepted = candidate, loss_trial, q_trial, trial_alpha, True
            break
    if after > before or q_after > q_before:
        raise ArithmeticError("marked EM accepted an increasing objective")
    converged = bool(solved.success and stationarity <= 1e-7 and accepted and alpha == 1.)
    q_records = [r for r in ledger.records[started_at:] if r["kind"] == "surrogate"]
    audit = dict(before=before, after=after, q_before=q_before, q_after=q_after,
        q_proposed=q_proposed, accepted=accepted, step_alpha=alpha, step_norm=float(np.linalg.norm(updated-w)),
        m_step_solver_success=bool(solved.success), m_step_converged=converged,
        m_step_message=str(solved.message), m_step_iterations=int(getattr(solved, "nit", 0)),
        m_step_projected_gradient=stationarity, surrogate_optimizer_calls=optimizer_calls,
        conditional_q_attempts=len(q_records),
        conditional_q_completed=sum(r["status"] == "completed" for r in q_records),
        observed_objective_calls=1+trials, backtracking_trials=trials,
        posterior_event_total=float(counts.sum()), finite_event_cap=posterior["event_cap"],
        update_kind="conditional_M_step" if converged else "GEM_or_no_progress")
    return updated, audit
