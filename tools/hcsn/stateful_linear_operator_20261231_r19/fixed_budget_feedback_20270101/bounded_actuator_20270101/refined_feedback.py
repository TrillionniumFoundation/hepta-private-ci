"""Finite-grid bounded one-hit control with central Hamiltonian-midpoint stages.

This independent refinement retains the frozen bounded_feedback.Problem domain.
Central positivity and explicit theta positivity are admission conditions. Values,
sensitivities and residuals are floating-point numerical evidence, not interval
certificates for the continuous control problem.
"""
from dataclasses import dataclass
import math

import numpy as np
from scipy.linalg import solve_banded

from bounded_feedback import (
    Problem, first_hit, risk_floor, free_feedback, clipped_limit_feedback,
)


@dataclass(frozen=True)
class Grid:
    extent: float
    space_steps: int
    time_steps: int

    def validate(self, problem):
        if type(self.extent) not in (int, float) or not math.isfinite(self.extent):
            raise ValueError("finite domain extent required")
        if not problem.start < self.extent <= 16:
            raise ValueError("start must be strictly inside the spatial domain")
        if type(self.space_steps) is not int or not 20 <= self.space_steps <= 1600:
            raise ValueError("space_steps must be an integer in [20,1600]")
        if type(self.time_steps) is not int or not 20 <= self.time_steps <= 8000:
            raise ValueError("time_steps must be an integer in [20,8000]")
        if self.space_steps*self.time_steps > 8_000_000:
            raise ValueError("declared grid work exceeds this reference budget")
        dx = self.extent/self.space_steps
        dt = problem.horizon/self.time_steps
        if (abs(problem.beta)+problem.bound)*dx > 2*problem.diffusion:
            raise ValueError("global central-rate Peclet condition failed")
        if dt*problem.diffusion/dx**2 > 1:
            raise ValueError("Crank-Nicolson explicit positivity condition failed")


def _stages(problem, grid):
    """Indexed endpoints avoid cumulative clock drift; the final endpoint is T."""
    dt = problem.horizon/grid.time_steps
    entries = [
        dict(index=0, time_index=1, old=0., new=dt/2, theta=1.),
        dict(index=1, time_index=1, old=dt/2, new=dt, theta=1.),
    ]
    for index in range(2, grid.time_steps+1):
        end = problem.horizon if index == grid.time_steps else index*dt
        entries.append(dict(index=len(entries), time_index=index,
                            old=(index-1)*dt, new=end, theta=.5))
    for stage in entries:
        stage["duration"] = stage["new"]-stage["old"]
        stage["policy_time"] = (stage["theta"]*stage["new"]
                                +(1-stage["theta"])*stage["old"])
    if entries[-1]["new"] != problem.horizon:
        raise ArithmeticError("stage clock did not reach the exact horizon")
    total = math.fsum(stage["duration"] for stage in entries)
    if abs(total-problem.horizon) > 4*math.ulp(problem.horizon):
        raise ArithmeticError("stage duration total differs from the horizon")
    return entries


def _rates(problem, dx, action):
    drift = action-problem.beta
    base = problem.diffusion/dx**2
    left, right = base-drift/(2*dx), base+drift/(2*dx)
    if np.any(left < 0) or np.any(right < 0):
        raise ArithmeticError("central transition rates must be nonnegative")
    return left, right


def _matrix(left, right, duration, theta):
    bands = np.zeros((3, len(left)))
    scaled = theta*duration
    bands[0, 1:] = -scaled*right[:-1]
    bands[1] = 1+scaled*(left+right)
    bands[2, :-1] = -scaled*left[1:]
    return bands


def _linear_step(previous, left, right, duration, theta, source, boundary):
    """One policy evaluation with the same action in M and N."""
    rhs = (previous[1:-1]
           +(1-theta)*duration*(left*(previous[:-2]-previous[1:-1])
                                +right*(previous[2:]-previous[1:-1]))
           +duration*source).copy()
    rhs[0] += theta*duration*left[0]*boundary[0]
    rhs[-1] += theta*duration*right[-1]*boundary[1]
    result = np.empty_like(previous)
    result[0], result[-1] = boundary
    result[1:-1] = solve_banded(
        (1, 1), _matrix(left, right, duration, theta), rhs, check_finite=False)
    return result


def _central_gradient(values, dx):
    return (values[2:]-values[:-2])/(2*dx)


def _optimal_action(problem, dx, averaged_value):
    raw = -2*problem.diffusion/problem.temperature*_central_gradient(averaged_value, dx)
    return np.clip(raw, -problem.bound, problem.bound), raw


def _free_action_derivative(problem, dual, remaining, positions):
    probability, derivative = first_hit(
        remaining, positions, problem.beta, problem.diffusion)
    weight = math.exp(-(problem.hit_cost+dual)/problem.temperature)
    h = (1-probability)+weight*probability
    if np.any(h <= 0) or np.any(~np.isfinite(h)):
        raise ArithmeticError("free feedback denominator is not representable")
    raw = 2*problem.diffusion*math.expm1(
        -(problem.hit_cost+dual)/problem.temperature)*derivative/h
    interior = (raw > -problem.bound) & (raw < problem.bound)
    sensitivity = (-2*problem.diffusion*derivative*weight
                   /(problem.temperature*h*h))*interior
    return np.clip(raw, -problem.bound, problem.bound), sensitivity, raw


def solve(problem, grid, dual, policy_kind="optimal", *, return_fields=False):
    """Fixed-dual Hamiltonian-midpoint policy, with two BE half-step starters.

    The nonlinear Hamiltonian uses the gradient of the averaged value. Only
    the frozen-policy linear step is Crank-Nicolson, not a trapezoidal average
    of two separately evaluated nonlinear Hamiltonians.

    The first derivative of risk is piecewise valid away from action switches.
    The infinite-domain interpretation and grid error require separate checks.
    Saved policies and indexed stages support the exact discrete adjoint.
    return_fields=True additionally records all V/q/E time layers, including
    the initial corner traces. It does not provide a continuous reconstruction.
    """
    problem.validate()
    grid.validate(problem)
    if type(return_fields) is not bool:
        raise ValueError("return_fields must be a builtin bool")
    if type(dual) not in (int, float) or not math.isfinite(dual) or not 0 <= dual <= 20:
        raise ValueError("fixed nonnegative finite dual at most 20 required")
    if (problem.hit_cost+dual)/problem.temperature > 30:
        raise ValueError("penalized hit cost exceeds the numerical tilt domain")
    if policy_kind not in ("optimal", "clipped_free", "clipped_limit", "passive", "maximum", "minimum"):
        raise ValueError("unknown policy family")
    positions = np.linspace(0, grid.extent, grid.space_steps+1)
    dx = grid.extent/grid.space_steps
    stages = _stages(problem, grid)
    penalty = problem.hit_cost+dual
    value, risk, energy, risk_derivative = (np.zeros_like(positions) for _ in range(4))
    value[0], risk[0] = penalty, 1.
    policies = np.empty((len(stages), grid.space_steps-1))
    fields = None
    if return_fields:
        fields = dict(times=np.array([0.]+[s["new"] for s in stages]),
                      theta=np.array([s["theta"] for s in stages]),
                      duration=np.array([s["duration"] for s in stages]),
                      value=np.empty((len(stages)+1, len(positions))),
                      risk=np.empty((len(stages)+1, len(positions))),
                      energy=np.empty((len(stages)+1, len(positions))))
        fields["value"][0], fields["risk"][0], fields["energy"][0] = value, risk, energy
    traces = []
    iterations = linear_solves = 0
    worst_residual = worst_decomposition = worst_policy_gap = 0.
    maximum_derivative = 0.
    minimum_clipping_distance = math.inf
    near_switch_nodes = 0
    minimum_explicit_diagonal = 1.
    running_coefficient = problem.temperature/(4*problem.diffusion)
    for stage in stages:
        duration, theta = stage["duration"], stage["theta"]
        far_energy = (running_coefficient*problem.bound**2*stage["new"]
                      if policy_kind in ("maximum", "minimum") else 0.)
        if policy_kind == "optimal":
            guess = value.copy()
            for iteration in range(40):
                action, _ = _optimal_action(problem, dx, theta*guess+(1-theta)*value)
                left, right = _rates(problem, dx, action)
                running = running_coefficient*action**2
                current = _linear_step(
                    value, left, right, duration, theta, running, (penalty, 0.))
                linear_solves += 1
                averaged = theta*current+(1-theta)*value
                improved, raw_action = _optimal_action(problem, dx, averaged)
                improved_left, improved_right = _rates(problem, dx, improved)
                hamiltonian = (improved_left*(averaged[:-2]-averaged[1:-1])
                               +improved_right*(averaged[2:]-averaged[1:-1])
                               +running_coefficient*improved**2)
                residual = float(np.max(np.abs(
                    (current[1:-1]-value[1:-1])/duration-hamiltonian)))
                gap = float(np.max(np.abs(action-improved)))
                iterations += 1
                guess = current
                if residual <= 2e-8*(1+penalty+problem.temperature) and gap <= 1e-8:
                    break
            else:
                raise ArithmeticError("central Howard iteration did not meet its residual gate")
            worst_residual = max(worst_residual, residual)
            worst_policy_gap = max(worst_policy_gap, gap)
        else:
            if policy_kind == "clipped_free":
                action, action_derivative, raw_action = _free_action_derivative(
                    problem, dual, stage["policy_time"], positions[1:-1])
            elif policy_kind == "clipped_limit":
                action = clipped_limit_feedback(problem, stage["policy_time"], positions[1:-1])
            else:
                action = np.full(len(positions)-2,
                    problem.bound if policy_kind == "maximum" else
                    -problem.bound if policy_kind == "minimum" else 0.)
            left, right = _rates(problem, dx, action)
            running = running_coefficient*action**2
            current = _linear_step(
                value, left, right, duration, theta, running, (penalty, far_energy))
            linear_solves += 1
        if policy_kind in ("optimal", "clipped_free"):
            switch_distance = np.abs(np.abs(raw_action)-problem.bound)
            minimum_clipping_distance = min(minimum_clipping_distance,
                                            float(np.min(switch_distance)))
            near_switch_nodes += int(np.count_nonzero(switch_distance <= 1e-8))
        explicit_diagonal = 1-(1-theta)*duration*(left+right)
        minimum_explicit_diagonal = min(
            minimum_explicit_diagonal, float(np.min(explicit_diagonal)))
        if np.any(explicit_diagonal < 0):
            raise ArithmeticError("actual theta stage violates explicit positivity")
        next_risk = _linear_step(risk, left, right, duration, theta, 0., (1., 0.))
        next_energy = _linear_step(
            energy, left, right, duration, theta, running, (0., far_energy))
        averaged_risk = theta*next_risk+(1-theta)*risk
        risk_gradient = _central_gradient(averaged_risk, dx)
        if policy_kind == "optimal":
            interior = (raw_action > -problem.bound) & (raw_action < problem.bound)
            derivative_source = -2*problem.diffusion/problem.temperature*interior*risk_gradient**2
        elif policy_kind == "clipped_free":
            derivative_source = action_derivative*risk_gradient
        else:
            derivative_source = 0.
        next_derivative = _linear_step(
            risk_derivative, left, right, duration, theta, derivative_source, (0., 0.))
        linear_solves += 3
        decomposition = float(np.max(np.abs(current-(penalty*next_risk+next_energy))))
        worst_decomposition = max(worst_decomposition, decomposition)
        maximum_derivative = max(maximum_derivative, float(np.max(next_derivative)))
        if (any(np.any(~np.isfinite(a)) for a in
                (current, next_risk, next_energy, next_derivative, action))
                or np.min(next_risk) < -1e-10 or np.max(next_risk) > 1+1e-10
                or np.min(next_energy) < -1e-10
                or np.max(np.abs(action)) > problem.bound+1e-12):
            raise ArithmeticError("finite state/risk/energy/action admission failed")
        value, risk, energy, risk_derivative = (
            current, next_risk, next_energy, next_derivative)
        policies[stage["index"]] = action
        if fields is not None:
            row = stage["index"]+1
            fields["value"][row], fields["risk"][row], fields["energy"][row] = value, risk, energy
        if stage["index"] in (0, 1, len(stages)//4, len(stages)//2, len(stages)-1):
            traces.append(dict(
                stage=stage["index"], remaining=stage["new"], theta=theta,
                value=float(np.interp(problem.start, positions, value)),
                risk=float(np.interp(problem.start, positions, risk)),
                energy=float(np.interp(problem.start, positions, energy)),
                risk_dual_derivative=float(np.interp(problem.start, positions, risk_derivative))))
    root_risk = float(np.interp(problem.start, positions, risk))
    root_energy = float(np.interp(problem.start, positions, energy))
    return dict(
        method="central-hamiltonian-midpoint-rannacher", policy_kind=policy_kind, dual=float(dual),
        penalized_value=float(np.interp(problem.start, positions, value)),
        original_value=problem.hit_cost*root_risk+root_energy,
        risk=root_risk, energy=root_energy,
        risk_dual_derivative=float(np.interp(problem.start, positions, risk_derivative)),
        start_action=float(np.interp(problem.start, positions[1:-1], policies[-1])),
        action_min=float(np.min(policies)), action_max=float(np.max(policies)),
        howard_iterations=iterations, linear_solves=linear_solves,
        maximum_hjb_residual=worst_residual,
        maximum_optimal_action_gap=worst_policy_gap,
        maximum_value_decomposition_error=worst_decomposition,
        maximum_risk_dual_derivative=maximum_derivative,
        minimum_clipping_distance=(minimum_clipping_distance
                                   if math.isfinite(minimum_clipping_distance) else None),
        near_switch_nodes_1e8=near_switch_nodes,
        minimum_explicit_diagonal=minimum_explicit_diagonal,
        stage_count=len(stages),
        stage_duration_total=math.fsum(s["duration"] for s in stages),
        grid=grid.__dict__, problem=problem.__dict__, traces=traces,
        stages=stages, policy=policies, positions=positions, fields=fields,
        final_value=value, final_risk=risk, final_energy=energy,
        final_risk_dual_derivative=risk_derivative)


def forward_check(problem, grid, result):
    """Apply M^-T and N^T in reverse stage order; no new HJB solve."""
    problem.validate()
    grid.validate(problem)
    if (result["problem"] != problem.__dict__ or result["grid"] != grid.__dict__
            or result["policy"].shape != (len(result["stages"]), grid.space_steps-1)):
        raise ValueError("saved policy identity or shape mismatch")
    positions = result["positions"]
    dx = grid.extent/grid.space_steps
    low = int(np.searchsorted(positions, problem.start, side="right")-1)
    fraction = (problem.start-positions[low])/(positions[low+1]-positions[low])
    mass = np.zeros(grid.space_steps-1)
    hit = upper = energy = 0.
    running_coefficient = problem.temperature/(4*problem.diffusion)
    for index, weight in ((low, 1-fraction), (low+1, fraction)):
        if index == 0:
            hit += weight
        elif index == grid.space_steps:
            upper += weight
        else:
            mass[index-1] += weight
    if upper and result["policy_kind"] in ("maximum", "minimum"):
        energy += upper*running_coefficient*problem.bound**2*problem.horizon
    maximum_mass_error = 0.
    minimum_mass = 0.
    for stage in reversed(result["stages"]):
        action = result["policy"][stage["index"]]
        left, right = _rates(problem, dx, action)
        duration, theta = stage["duration"], stage["theta"]
        matrix = _matrix(left, right, duration, theta)
        transpose = np.zeros_like(matrix)
        transpose[1] = matrix[1]
        transpose[0, 1:] = matrix[2, :-1]
        transpose[2, :-1] = matrix[0, 1:]
        adjoint = solve_banded((1, 1), transpose, mass, check_finite=False)
        new_hit = duration*left[0]*adjoint[0]
        new_upper = duration*right[-1]*adjoint[-1]
        hit += float(new_hit)
        upper += float(new_upper)
        energy += float(duration*np.dot(adjoint, running_coefficient*action**2))
        if result["policy_kind"] in ("maximum", "minimum"):
            energy += float(new_upper*running_coefficient*problem.bound**2
                            *stage["policy_time"])
        explicit = (1-theta)*duration
        mass = (1-explicit*(left+right))*adjoint
        mass[:-1] += explicit*left[1:]*adjoint[1:]
        mass[1:] += explicit*right[:-1]*adjoint[:-1]
        minimum_mass = min(minimum_mass, float(np.min(mass)), float(np.min(adjoint)))
        maximum_mass_error = max(
            maximum_mass_error, abs(float(np.sum(mass))+hit+upper-1))
    original = problem.hit_cost*hit+energy
    return dict(
        hit=hit, upper_boundary_mass=upper, surviving_mass=float(np.sum(mass)),
        energy=energy, original_value=original,
        penalized_value=original+result["dual"]*hit,
        maximum_mass_error=maximum_mass_error, minimum_mass=minimum_mass,
        risk_difference=hit-result["risk"], energy_difference=energy-result["energy"],
        objective_difference=original-result["original_value"],
        stage_count=len(result["stages"]), stage_duration_total=result["stage_duration_total"])


def fit_budget(problem, grid, epsilon, *, policy_kind="optimal",
               risk_tolerance=2e-5, max_solves=24):
    """One initial safeguarded Newton fit, with a feasible endpoint on return.

    Nonnegative, tiny, nonfinite or out-of-bracket derivative proposals fall
    back to bisection. Newton targets the middle of the accepted feasible
    risk band to avoid converging only from the infeasible side. The derivative
    is piecewise at action switches.
    """
    problem.validate()
    grid.validate(problem)
    if type(epsilon) not in (int, float) or not math.isfinite(epsilon) or not 0 < epsilon < 1:
        raise ValueError("risk limit must lie in (0,1)")
    if (type(risk_tolerance) not in (int, float) or not math.isfinite(risk_tolerance)
            or not 0 < risk_tolerance <= 1e-3):
        raise ValueError("positive bounded risk tolerance required")
    if type(max_solves) is not int or not 2 <= max_solves <= 32:
        raise ValueError("bounded solve count required")
    if policy_kind not in ("optimal", "clipped_free"):
        raise ValueError("root fitting requires an admitted dual-indexed policy")
    floor = risk_floor(problem)
    if epsilon <= floor:
        raise ValueError("risk limit does not clear the FP64 analytic-floor admission screen")
    history = []

    def evaluate(dual, step_kind):
        candidate = solve(problem, grid, dual, policy_kind)
        history.append(dict(
            dual=float(dual), risk=candidate["risk"],
            objective=candidate["original_value"],
            risk_dual_derivative=candidate["risk_dual_derivative"],
            step_kind=step_kind))
        return candidate

    def finished(best, binding):
        return dict(binding=binding, result=best, epsilon=epsilon,
                    history=history, risk_floor=floor, fit_method="safeguarded-newton")

    base = evaluate(0., "base")
    if base["risk"] <= epsilon:
        return finished(base, False)
    maximum_dual = min(20., 30*problem.temperature-problem.hit_cost)
    low, high = 0., min(problem.temperature, maximum_dual)
    latest = base
    while len(history) < max_solves:
        candidate = evaluate(high, "bracket")
        latest = candidate
        if candidate["risk"] <= epsilon:
            best = candidate
            break
        if high == maximum_dual:
            raise ArithmeticError("risk target not bracketed within the declared finite-dual domain")
        low, high = high, min(2*high, maximum_dual)
    else:
        raise ArithmeticError("root-dual bracketing exhausted the declared budget")
    while len(history) < max_solves:
        if epsilon-best["risk"] <= risk_tolerance:
            return finished(best, True)
        derivative = latest["risk_dual_derivative"]
        proposed = math.nan
        if math.isfinite(derivative) and derivative < -1e-12:
            target = epsilon-risk_tolerance/2
            proposed = latest["dual"]-(latest["risk"]-target)/derivative
        margin = max(8*math.ulp(max(1., abs(low), abs(high))), 1e-12*(high-low))
        if math.isfinite(proposed) and low+margin < proposed < high-margin:
            step_kind = "newton"
        else:
            proposed = (low+high)/2
            step_kind = "bisection"
        candidate = evaluate(proposed, step_kind)
        latest = candidate
        if candidate["risk"] <= epsilon:
            high, best = proposed, candidate
        else:
            low = proposed
    if epsilon-best["risk"] <= risk_tolerance:
        return finished(best, True)
    raise ArithmeticError("root-dual safeguarded Newton exhausted the declared budget")

