"""Explicit Fisher steps for low-dimensional, observed first-passage operators."""
import itertools
import math
import time
import numpy as np


def observed_fisher(model, weights):
    """One forward sensitivity pass; no reverse autodiff or latent-event target."""
    w = np.asarray(weights, dtype=float)
    value, tangent, _ = model.state(w, gradient=True)
    mass = value.sum(axis=(1, 2))
    evidence = value[:, 1, :].sum(axis=1)
    de = tangent[:, 1, :, :].sum(axis=1)
    dm = tangent.sum(axis=(1, 2))
    if np.any(evidence < 1e-180):
        raise ArithmeticError("endpoint evidence outside qualified range")
    probability = evidence/mass
    jacobian = de/mass[:, None]-evidence[:, None]*dm/mass[:, None]**2
    deterministic = np.all(model.symbols == model.symbols[:, :1], axis=1)
    informative = ~deterministic
    if np.any((probability[informative] <= 0) | (probability[informative] >= 1)):
        raise ArithmeticError("non-deterministic endpoint probability rounded to a boundary")
    j = jacobian[informative]
    p = probability[informative]
    fisher = j.T @ (j/(p*(1-p))[:, None])+model.lam*np.eye(model.dim)
    gradient = -(de/evidence[:, None]).sum(axis=0)+model.lam*w
    loss = -np.log(evidence).sum()+.5*model.lam*np.dot(w, w)
    if not math.isfinite(loss) or not np.isfinite(gradient).all() or not np.isfinite(fisher).all():
        raise ArithmeticError("non-finite observed Fisher quantities")
    return float(loss), gradient, fisher


def box_quadratic_step(gradient, metric, lower, upper):
    """Enumerate faces and solve their linear systems: at most 3^6 faces."""
    g, h, lo, hi = [np.asarray(x, dtype=float) for x in (gradient, metric, lower, upper)]
    d = len(g)
    if (not 1 <= d <= 6 or h.shape != (d, d) or lo.shape != (d,) or hi.shape != (d,)
            or not all(np.isfinite(x).all() for x in (g, h, lo, hi))
            or np.any(lo > 0) or np.any(hi < 0) or np.any(lo > hi)):
        raise ValueError("finite small-dimensional box containing zero required")
    if np.max(np.abs(h-h.T)) > 1e-10 or np.linalg.eigvalsh(h).min() <= 0:
        raise ValueError("positive definite symmetric metric required")
    best, best_value, linear_solves = np.zeros(d), 0., 0
    for face in itertools.product((-1, 0, 1), repeat=d):
        status = np.array(face)
        free, fixed = np.flatnonzero(status == 0), np.flatnonzero(status != 0)
        candidate = np.where(status < 0, lo, np.where(status > 0, hi, 0.))
        if len(free):
            candidate[free] = np.linalg.solve(h[np.ix_(free, free)],
                -g[free]-h[np.ix_(free, fixed)] @ candidate[fixed])
            linear_solves += 1
        if np.any(candidate < lo-1e-12) or np.any(candidate > hi+1e-12):
            continue
        candidate = np.minimum(np.maximum(candidate, lo), hi)
        score = float(g @ candidate+.5*candidate @ h @ candidate)
        if score < best_value:
            best, best_value = candidate.copy(), score
    residual = best-np.clip(best-(g+h @ best), lo, hi)
    error = float(np.max(np.abs(residual)))
    if error > 1e-8*(1+float(np.max(np.abs(g)))):
        raise ArithmeticError("finite box solve failed its KKT check")
    return best, {"faces": 3**d, "linear_solves": linear_solves,
                  "quadratic_value": best_value, "projected_kkt_error": error}


class BudgetStop(RuntimeError):
    pass


def fit_fisher(model, initial, lower, upper, *, max_calls=96, max_iterations=40, max_seconds=15.):
    """Safeguarded Fisher scoring with complete attempted-call cost records."""
    w, lo, hi = [np.array(x, dtype=float, copy=True) for x in (initial, lower, upper)]
    started, cpu_started = time.perf_counter(), time.process_time()
    attempts = completed = linear_solves = 0
    history, updates = [], []
    best, best_value = None, float("inf")
    status, failure = "outer_iteration_cap", None

    def evaluate(function, weights, kind):
        nonlocal attempts, completed, best, best_value
        if attempts >= max_calls:
            raise BudgetStop("full_filter_cap")
        if time.perf_counter()-started >= max_seconds:
            raise BudgetStop("training_wall_cap")
        attempts += 1
        call_started = time.perf_counter()
        record = {"attempt": attempts, "kind": kind, "weights": weights.tolist()}
        try:
            result = function(weights)
            value = float(result[0] if kind == "fisher" else result)
            completed += 1
            if value < best_value:
                best, best_value = weights.copy(), value
            record.update({"status": "completed", "objective": value})
            return result
        except Exception as exc:
            record.update({"status": "failed", "error_type": type(exc).__name__, "error": str(exc)})
            raise
        finally:
            record.update({"call_seconds": time.perf_counter()-call_started,
                           "elapsed_seconds": time.perf_counter()-started})
            history.append(record)

    try:
        if (w.shape != (model.dim,) or lo.shape != w.shape or hi.shape != w.shape
                or not all(np.isfinite(x).all() for x in (w, lo, hi))
                or np.any(w < lo) or np.any(w > hi) or np.any(lo > hi)):
            raise ValueError("finite feasible initial weights and box required")
        for iteration in range(max_iterations):
            loss, gradient, metric = evaluate(lambda x: observed_fisher(model, x), w, "fisher")
            stationarity = float(np.max(np.abs(w-np.clip(w-gradient, lo, hi))))
            if stationarity <= 1e-7:
                status = "stationarity_at_iterate"
                break
            direction, audit = box_quadratic_step(gradient, metric, lo-w, hi-w)
            linear_solves += audit["linear_solves"]
            slope = float(gradient @ direction)
            if slope >= 0:
                status = "no_verified_descent_direction"
                break
            accepted = False
            for backtrack in range(30):
                alpha = .5**backtrack
                candidate = np.clip(w+alpha*direction, lo, hi)
                proposed = evaluate(model.objective, candidate, "value")
                if proposed <= loss+1e-4*alpha*slope:
                    w, accepted = candidate, True
                    break
            updates.append({"iteration": iteration, "old_loss": loss, "new_loss": proposed,
                            "accepted": accepted, "alpha": alpha, "directional_derivative": slope,
                            "observed_projected_gradient": stationarity, **audit})
            if not accepted:
                status = "line_search_exhausted"
                break
    except BudgetStop as exc:
        status = str(exc)
    except Exception as exc:
        status = "execution_failure"
        failure = {"type": type(exc).__name__, "message": str(exc)}
    return {"method": "explicit_fisher", "parameters": None if best is None else best.tolist(),
            "objective": None if best is None else best_value, "status": status, "failure": failure,
            "full_filter_attempts": attempts, "full_filter_completed": completed,
            "training_seconds": time.perf_counter()-started, "training_cpu_seconds": time.process_time()-cpu_started,
            "linear_solves": linear_solves, "history": history, "updates": updates,
            "selection": "minimum completed feasible penalized training objective",
            "wall_cap_overrun": time.perf_counter()-started > max_seconds}
