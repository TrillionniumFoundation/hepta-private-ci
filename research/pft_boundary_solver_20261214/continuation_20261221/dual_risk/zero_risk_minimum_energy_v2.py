"""Minimum original energy in the zero-risk space, with path probability.

Reuses the frozen V2 geometry/loss routines; its public interfaces are unchanged.
The LP Slater point initializes a separate convex SLSQP solve. Acceptance uses
the original-coordinate Lagrangian lower bound, not the optimizer success flag.
"""
from pathlib import Path
import math
import sys
import time
import numpy as np
from scipy.optimize import minimize
from probability_dual_risk import _matrix

V2 = Path(__file__).resolve().parents[2] / "continuation_20261220/path_probability_floor/v2"
sys.path.insert(0, str(V2))
from path_probability_floor import prepare_problem, grouped_loss_gradient, full_loss_gradient


class SolveBudgetReached(RuntimeError):
    pass


def solve_zero_risk_minimum_energy(hidden, writable_logits, frozen_logmass,
                                   targets, protection, risk_factor, initial_update,
                                   *, rho=.95, max_iterations=1000,
                                   max_loss_evaluations=10000, time_limit=90.):
    started = time.monotonic()
    h, z = _matrix(hidden, "hidden"), _matrix(writable_logits, "writable_logits")
    f, p = _matrix(risk_factor, "risk_factor"), _matrix(protection, "protection")
    protected = np.vstack((p, f))
    initial = _matrix(initial_update, "initial_update")
    q = z.shape[1]
    problem = prepare_problem(h, np.column_stack((z, frozen_logmass)), targets,
                              np.arange(q, dtype=np.int64), protected, np.eye(h.shape[1]), rho=rho)
    shape = (problem.lift.shape[1], q)
    start = problem.lift.T @ initial
    initial_loss, _, _, _ = grouped_loss_gradient(problem, start)
    if not initial_loss < problem.alpha:
        raise ValueError("initial update must give a strict probability Slater point")
    if not np.all(np.isfinite(initial)) or np.max(np.abs(protected @ initial), initial=0.) > 1e-8:
        raise ValueError("initial update must satisfy registered protection and zero-risk equations")
    counts = dict(objective_evaluations=0, objective_gradient_evaluations=0,
                  grouped_loss_gradient_evaluations=1, constraint_value_requests=0,
                  constraint_gradient_requests=0, original_loss_gradient_evaluations=0,
                  numerical_hvp_evaluations=0, network_forward_calls=0, network_backprop_calls=0)
    cache = {"x": None, "loss": None, "gradient": None}
    best = {"coordinates": start.copy(), "loss": initial_loss,
            "energy": .5 * float(np.sum(start**2))}
    trace = []

    def evaluate(flat):
        if time.monotonic()-started > time_limit:
            raise SolveBudgetReached("wall limit")
        if cache["x"] is None or not np.array_equal(cache["x"], flat):
            if counts["grouped_loss_gradient_evaluations"] >= max_loss_evaluations:
                raise SolveBudgetReached("loss/gradient evaluation limit")
            value = np.asarray(flat).reshape(shape)
            loss, gradient, _, _ = grouped_loss_gradient(problem, value)
            counts["grouped_loss_gradient_evaluations"] += 1
            cache.update(x=np.asarray(flat).copy(), loss=loss, gradient=gradient.ravel())
            energy = .5 * float(np.sum(value**2))
            if loss <= problem.alpha and energy < best["energy"]:
                best.update(coordinates=value.copy(), loss=loss, energy=energy)
        return cache["loss"], cache["gradient"]

    def objective(flat):
        counts["objective_evaluations"] += 1
        return .5 * float(np.dot(flat, flat))

    def derivative(flat):
        counts["objective_gradient_evaluations"] += 1
        return np.asarray(flat).copy()

    def constraint(flat):
        counts["constraint_value_requests"] += 1
        return problem.alpha-evaluate(flat)[0]

    def constraint_derivative(flat):
        counts["constraint_gradient_requests"] += 1
        return -evaluate(flat)[1]

    def callback(flat):
        loss, _ = evaluate(flat)
        trace.append({"iteration": len(trace)+1, "energy": .5*float(np.dot(flat, flat)),
                      "loss": loss, "feasible": bool(loss <= problem.alpha)})

    options = dict(maxiter=int(max_iterations), ftol=1e-12, disp=False)
    optimizer, budget_error = None, None
    try:
        optimizer = minimize(objective, start.ravel(), jac=derivative, method="SLSQP",
            constraints=[dict(type="ineq", fun=constraint, jac=constraint_derivative)],
            callback=callback, options=options)
        evaluate(optimizer.x)
    except SolveBudgetReached as exc:
        budget_error = str(exc)
    restoration = {"applied": False}
    if optimizer is not None and np.all(np.isfinite(optimizer.x)):
        terminal = np.asarray(optimizer.x).reshape(shape)
        terminal_update = problem.lift @ terminal
        terminal_loss, _, _ = full_loss_gradient(problem, terminal_update)
        counts["original_loss_gradient_evaluations"] += 1
        restoration.update(terminal_energy=.5*float(np.sum(terminal**2)),
                           terminal_loss=terminal_loss, terminal_feasible=bool(terminal_loss <= problem.alpha))
        if terminal_loss <= problem.alpha:
            restored, coefficient = terminal, 0.
        else:
            low, high = 0., 1.
            for _ in range(80):
                mid = (low+high)*.5
                if mid == low or mid == high:
                    break
                candidate = (1-mid)*terminal+mid*start
                candidate_loss, _, _ = full_loss_gradient(problem, problem.lift @ candidate)
                counts["original_loss_gradient_evaluations"] += 1
                if candidate_loss <= problem.alpha:
                    high = mid
                else:
                    low = mid
            coefficient = high
            restored = (1-high)*terminal+high*start
            restoration.update(applied=True, convex_slater_mixing=coefficient)
        restored_loss, _, _ = full_loss_gradient(problem, problem.lift @ restored)
        counts["original_loss_gradient_evaluations"] += 1
        restored_energy = .5*float(np.sum(restored**2))
        if restored_loss <= problem.alpha and restored_energy < best["energy"]:
            best.update(coordinates=restored, loss=restored_loss, energy=restored_energy)
    coordinates = best["coordinates"]
    update = problem.lift @ coordinates
    loss, gradient, _, _ = grouped_loss_gradient(problem, coordinates)
    counts["grouped_loss_gradient_evaluations"] += 1
    denominator = float(np.sum(gradient**2))
    multiplier = max(0., -float(np.sum(coordinates*gradient))/denominator) if denominator else 0.
    original_loss, original_gradient, conditional = full_loss_gradient(problem, update)
    counts["original_loss_gradient_evaluations"] += 1
    unprojected = update + multiplier*original_gradient
    equality_multiplier = np.linalg.lstsq(protected.T, -unprojected, rcond=1e-12)[0]
    stationarity = unprojected + protected.T @ equality_multiplier
    energy = .5 * float(np.sum(update**2))
    equality_term = float(np.sum(equality_multiplier*(protected @ update)))
    lower = energy + multiplier*(original_loss-problem.alpha)+equality_term-.5*float(np.sum(stationarity**2))
    gap = energy-lower
    residual = float(np.linalg.norm(stationarity))
    risk = .5*float(np.sum((f @ update)**2))
    protection_max = float(np.max(np.abs(p @ update), initial=0.))
    scale = max(1., energy)
    negative_allowance = 64*np.finfo(float).eps*sum(h.shape)*scale
    accepted = bool(original_loss <= problem.alpha and protection_max <= 1e-8 and risk <= 1e-16
        and residual <= 1e-7*max(1., math.sqrt(2*energy))
        and -negative_allowance <= gap <= 1e-6*scale)
    report = dict(schema="hepta.pft.zero-risk-minimum-energy.v2", accepted=accepted,
        status="accepted" if accepted else "original_coordinate_optimality_gate_rejected",
        optimizer_success=bool(optimizer.success) if optimizer is not None else False,
        optimizer_status=int(optimizer.status) if optimizer is not None else None,
        optimizer_message=str(optimizer.message) if optimizer is not None else budget_error,
        optimizer_iterations=int(optimizer.nit) if optimizer is not None else None,
        objective="0.5*||U||_F^2 within ker([P;F])", rho=float(rho),
        minimum_energy_claim_accepted_in_zero_risk_space=accepted,
        global_energy_optimum_for_positive_risk_budget=False,
        ordinary_F64_diagnostics_only=True, general_infeasibility_proven=False,
        initial_lp_energy=.5*float(np.sum(initial**2)), initial_lp_loss=float(initial_loss),
        reduction=problem.reduction, solver_options=options, counts=counts, trace=trace,
        energy=energy, path_loss=original_loss, path_probability=float(np.exp(-original_loss)),
        conditional_probabilities=np.exp(-conditional).tolist(), risk=risk,
        protection_max=protection_max, multiplier=multiplier,
        original_stationarity_norm=residual, equality_multiplier_term=equality_term,
        dual_lower_bound=lower, dual_gap=gap, relative_gap=gap/scale,
        negative_gap_roundoff_allowance=negative_allowance,
        best_feasible_retained=True, boundary_restoration=restoration, wall_seconds=time.monotonic()-started)
    return update, report
