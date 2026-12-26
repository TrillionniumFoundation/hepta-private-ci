"""Isolated persistent-neuron fit runner with complete training/validation records."""
import time
import numpy as np
from scipy.optimize import minimize
from audit import BudgetStop, CallLedger
from em_v2 import em_step
from source_guard import load


def fit(model, method, *, max_full_passes=100, max_seconds=30., max_outer=40,
        conditional_maxiter=80, after_compute=None):
    """Return both serializable outcome and its live ledger for final validation."""
    if method not in ("analytic", "torch_ad", "marked_em"):
        raise ValueError("analytic, torch_ad or marked_em method required")
    if any(isinstance(v, bool) or not isinstance(v, int) or v < 1
           for v in (max_outer, conditional_maxiter)):
        raise ValueError("positive integer iteration budgets required")
    ledger = CallLedger(max_full_passes, max_seconds, after_compute=after_compute)
    lower, upper = np.full(model.dim, -.7), np.full(model.dim, .7)
    weights = np.zeros(model.dim)
    history = []
    row = {"method": method, "training_status": "running", "training_error": None,
           "optimizer_success": False, "selection": "last optimizer or accepted GEM output",
           "excluded_cost": "construction of supplied training and validation models"}
    try:
        if method == "marked_em":
            row["training_status"] = "outer_iteration_budget"
            for iteration in range(max_outer):
                remaining = max_full_passes-ledger.full_attempts()
                if remaining < 4:
                    row["training_status"] = "full_pass_budget"
                    break
                weights, step = em_step(model, weights, lower, upper, ledger,
                    maxiter=conditional_maxiter, max_backtracks=min(30, remaining-3))
                history.append({"iteration": iteration, "weights": weights.tolist(), **step,
                                "sensitivity_status": "pending"})
                value, gradient = ledger.call("sensitivity", lambda: model.objective_gradient(weights),
                                              weights, role="post_gem")
                projected = float(np.max(np.abs(weights-np.clip(weights-gradient, lower, upper))))
                history[-1].update({"sensitivity_status": "completed", "loss": value,
                                    "observed_projected_gradient": projected})
                if projected <= 1e-7:
                    row.update({"training_status": "observed_stationarity", "optimizer_success": True})
                    break
                if not step["accepted"]:
                    row["training_status"] = "no_accepted_gem_step"
                    break
        else:
            implementation = ledger.call("setup", lambda: load("torch_reference").TorchWrite(model),
                                         role="torch_objects") if method == "torch_ad" else model

            def objective(candidate):
                return ledger.call("sensitivity", lambda: implementation.objective_gradient(candidate),
                                   candidate, role="direct_optimizer")

            result = minimize(objective, weights, method="L-BFGS-B", jac=True,
                bounds=list(zip(lower, upper)), options={"maxiter": max_outer, "maxfun": max_full_passes,
                                                       "ftol": 1e-12, "gtol": 1e-7, "maxls": 20})
            weights = np.array(result.x, copy=True)
            row.update({"training_status": "optimizer_returned", "optimizer_success": bool(result.success),
                        "optimizer_message": str(result.message), "outer_iterations": int(result.nit)})
    except BudgetStop as exc:
        row["training_status"] = str(exc)
        weights = ledger.best_weights
        row["selection"] = "minimum completed feasible observed training objective before interruption"
    except Exception as exc:
        row.update({"training_status": "execution_failure",
                    "training_error": {"type": type(exc).__name__, "message": str(exc)}})
        weights = ledger.best_weights
        row["selection"] = "minimum completed feasible observed training objective before interruption"
    row.update({"weights": None if weights is None else weights.tolist(), "step_history": history,
                "training_seconds": time.perf_counter()-ledger.started,
                "training_cpu_seconds": time.process_time()-ledger.cpu_started,
                "training_wall_cap_overrun": time.perf_counter()-ledger.started > max_seconds,
                "training_accounting": ledger.summary(), "status": row["training_status"]})
    return row, ledger


def run_case(model, validation_model, method, **options):
    """Attach training output before validation; a failed validation keeps all work."""
    row, ledger = fit(model, method, **options)
    row.update({"validation_status": "not_started", "validation_error": None})
    if row["weights"] is None:
        row["validation_status"] = "skipped_no_completed_weights"
        row["all_accounting"] = ledger.summary()
        return row
    weights = np.asarray(row["weights"])
    started, cpu_started = time.perf_counter(), time.process_time()
    try:
        loss, gradient = ledger.call("sensitivity", lambda: model.objective_gradient(weights), weights,
                                     phase="validation", role="final_training_check")
        evidence = ledger.call("evidence", lambda: validation_model.evidence(weights), weights,
                               phase="validation", role="held_out_score")
        if not np.isfinite(evidence).all() or np.any(evidence <= 0) or np.any(evidence > 1):
            raise ArithmeticError("held-out label evidence outside (0, 1]")
        positive = np.where(validation_model.labels == 1, evidence, 1-evidence)
        projected = float(np.max(np.abs(weights-np.clip(weights-gradient, -.7, .7))))
        row.update({"validation_status": "completed", "training_objective": loss,
                    "observed_projected_gradient": projected,
                    "held_out_nll": float(-np.log(evidence).mean()),
                    "held_out_brier": float(np.mean((positive-(validation_model.labels == 1))**2)),
                    "held_out_accuracy": float(np.mean((positive >= .5) == (validation_model.labels == 1)))})
    except Exception as exc:
        row.update({"status": "validation_failure", "validation_status": "failed",
                    "validation_error": {"type": type(exc).__name__, "message": str(exc)}})
    finally:
        row.update({"validation_seconds": time.perf_counter()-started,
                    "validation_cpu_seconds": time.process_time()-cpu_started,
                    "all_accounting": ledger.summary()})
    return row
