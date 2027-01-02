"""Monotone finite-grid bounded-action, one-hit HCSN reference.

The horizon, hit cost and dual remain fixed. This approximate solver changes
no owner, model weights or runtime resources and does not replace exact R19.
"""
from dataclasses import dataclass
import math

import numpy as np
from scipy.linalg import solve_banded
from scipy.special import log_ndtr, ndtr


@dataclass(frozen=True)
class Problem:
    beta: float
    diffusion: float
    horizon: float
    refractory: float
    start: float
    temperature: float
    hit_cost: float
    bound: float

    def validate(self):
        if any(type(v) not in (int, float) or not math.isfinite(v)
               for v in self.__dict__.values()):
            raise ValueError("finite real problem parameters required")
        if not (-2 <= self.beta <= 2 and .05 <= self.diffusion <= 2
                and .01 <= self.horizon <= 2 and self.refractory >= self.horizon
                and 0 < self.start <= 4 and .05 <= self.temperature <= 10
                and 0 <= self.hit_cost <= 5 and 0 <= self.bound <= 5):
            raise ValueError("outside the bounded one-hit research domain")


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
        if any(type(n) is not int or not 20 <= n <= 2400
               for n in (self.space_steps, self.time_steps)):
            raise ValueError("grid sizes must be integers in [20,2400]")
        if self.space_steps*self.time_steps > 4_000_000:
            raise ValueError("declared grid work exceeds this reference budget")


def first_hit(horizon, position, beta, diffusion):
    """Constant drift -beta first-hit CDF and its spatial derivative."""
    if horizon <= 0:
        raise ValueError("positive remaining time required")
    x = np.asarray(position, dtype=float)
    sigma = math.sqrt(2*diffusion*horizon)
    a, b = (-x+beta*horizon)/sigma, (-x-beta*horizon)/sigma
    second = np.exp(beta*x/diffusion + log_ndtr(b))
    probability = ndtr(a)+second
    derivative = (-np.exp(-a*a/2)/(math.sqrt(2*math.pi)*sigma)
                  + beta/diffusion*second
                  - np.exp(beta*x/diffusion-b*b/2)/(math.sqrt(2*math.pi)*sigma))
    return probability, derivative


def risk_floor(problem):
    """Analytic bounded-drift minimum first-hit risk, evaluated in FP64."""
    problem.validate()
    value, _ = first_hit(problem.horizon, problem.start,
                         problem.beta-problem.bound, problem.diffusion)
    return float(value)


def free_feedback(problem, dual, remaining, positions):
    probability, derivative = first_hit(remaining, positions, problem.beta,
                                        problem.diffusion)
    weight = math.exp(-(problem.hit_cost+dual)/problem.temperature)
    h = (1-probability)+weight*probability
    if np.any(h <= 0) or np.any(~np.isfinite(h)):
        raise ArithmeticError("free feedback denominator is not representable")
    return 2*problem.diffusion*math.expm1(
        -(problem.hit_cost+dual)/problem.temperature)*derivative/h


def clipped_limit_feedback(problem, remaining, positions):
    """Pointwise infinite-penalty limit of the clipped free controller."""
    probability, derivative = first_hit(remaining, positions, problem.beta,
                                        problem.diffusion)
    survival = 1-probability
    if np.any(survival <= 0) or np.any(~np.isfinite(survival)):
        raise ArithmeticError("limit feedback survival is not representable")
    return np.clip(-2*problem.diffusion*derivative/survival, -problem.bound, problem.bound)


def _rates(problem, dx, actions):
    drift = actions-problem.beta
    return (problem.diffusion/dx**2 + np.maximum(-drift, 0)/dx,
            problem.diffusion/dx**2 + np.maximum(drift, 0)/dx)


def _policy(problem, dx, values):
    """Exact minimizer of the piecewise quadratic upwind Hamiltonian."""
    backward, forward = np.diff(values[:-1])/dx, np.diff(values[1:])/dx
    options, scores = [], []
    for low, high, gradient in (
            (-problem.bound, min(problem.bound, problem.beta), backward),
            (max(-problem.bound, problem.beta), problem.bound, forward)):
        if low <= high:
            action = np.clip(-2*problem.diffusion/problem.temperature*gradient, low, high)
            score = ((action-problem.beta)*gradient
                     + problem.temperature/(4*problem.diffusion)*action**2)
            options.append(action)
            scores.append(score)
    if len(options) == 1:
        return options[0]
    return np.where(scores[0] <= scores[1], options[0], options[1])


def _matrix(left, right, dt):
    bands = np.zeros((3, len(left)))
    bands[0, 1:], bands[1], bands[2, :-1] = -dt*right[:-1], 1+dt*(left+right), -dt*left[1:]
    return bands


def _linear_step(previous, left, right, dt, source, boundary):
    rhs = (previous[1:-1]+dt*source).copy()
    rhs[0] += dt*left[0]*boundary[0]
    rhs[-1] += dt*right[-1]*boundary[1]
    result = np.empty_like(previous)
    result[0], result[-1] = boundary
    result[1:-1] = solve_banded((1, 1), _matrix(left, right, dt), rhs, check_finite=False)
    return result


def solve(problem, grid, dual, policy_kind="optimal"):
    """Fixed-dual grid value and policy. Far boundary is absorbing.

Maximum-action far energy is r(U)*remaining; other far energies are zero.
Domain/discretization errors are distinct from the iteration residual.
The full saved policy supports a separate forward adjoint check.
"""
    problem.validate()
    grid.validate(problem)
    if type(dual) not in (int, float) or not math.isfinite(dual) or not 0 <= dual <= 20:
        raise ValueError("fixed nonnegative finite dual at most 20 required")
    if (problem.hit_cost+dual)/problem.temperature > 30:
        raise ValueError("penalized hit cost exceeds the numerical tilt domain")
    if policy_kind not in ("optimal", "clipped_free", "clipped_limit", "passive", "maximum"):
        raise ValueError("unknown policy family")
    x = np.linspace(0, grid.extent, grid.space_steps+1)
    dx, dt = grid.extent/grid.space_steps, problem.horizon/grid.time_steps
    penalty = problem.hit_cost+dual
    value, risk, energy = (np.zeros_like(x) for _ in range(3))
    value[0], risk[0] = penalty, 1
    policies = np.empty((grid.time_steps, grid.space_steps-1))
    traces = []
    iterations, worst_residual, worst_decomposition = 0, 0., 0.
    for step in range(1, grid.time_steps+1):
        remaining = step*dt
        far_energy = (problem.temperature/(4*problem.diffusion)*problem.bound**2
                      *remaining if policy_kind == "maximum" else 0.)
        if policy_kind == "optimal":
            guess = value.copy()
            for iteration in range(40):
                action = _policy(problem, dx, guess)
                left, right = _rates(problem, dx, action)
                running = problem.temperature/(4*problem.diffusion)*action**2
                current = _linear_step(value, left, right, dt, running, (penalty, 0.))
                improved = _policy(problem, dx, current)
                il, ir = _rates(problem, dx, improved)
                hamiltonian = (il*(current[:-2]-current[1:-1])
                               + ir*(current[2:]-current[1:-1])
                               + problem.temperature/(4*problem.diffusion)*improved**2)
                residual = float(np.max(np.abs((current[1:-1]-value[1:-1])/dt-hamiltonian)))
                iterations += 1
                guess = current
                if residual <= 2e-8*(1+penalty+problem.temperature):
                    break
            else:
                raise ArithmeticError("Howard iteration did not meet its residual gate")
            worst_residual = max(worst_residual, residual)
        else:
            if policy_kind == "clipped_free":
                action = np.clip(free_feedback(problem, dual, remaining, x[1:-1]),
                                 -problem.bound, problem.bound)
            elif policy_kind == "clipped_limit":
                action = clipped_limit_feedback(problem, remaining, x[1:-1])
            else:
                action = np.full(len(x)-2, problem.bound if policy_kind == "maximum" else 0.)
            left, right = _rates(problem, dx, action)
            running = problem.temperature/(4*problem.diffusion)*action**2
            current = _linear_step(value, left, right, dt, running, (penalty, far_energy))
        next_risk = _linear_step(risk, left, right, dt, 0., (1., 0.))
        next_energy = _linear_step(energy, left, right, dt, running, (0., far_energy))
        decomposition = float(np.max(np.abs(current-(penalty*next_risk+next_energy))))
        worst_decomposition = max(worst_decomposition, decomposition)
        if (np.any(~np.isfinite(current)) or np.min(next_risk) < -1e-10
                or np.max(next_risk) > 1+1e-10 or np.min(next_energy) < -1e-10
                or np.max(np.abs(action)) > problem.bound+1e-12):
            raise ArithmeticError("finite state/risk/energy/action admission failed")
        value, risk, energy = current, next_risk, next_energy
        policies[step-1] = action
        if step in (1, grid.time_steps//4, grid.time_steps//2, grid.time_steps):
            traces.append(dict(step=step, remaining=remaining,
                value=float(np.interp(problem.start, x, value)),
                risk=float(np.interp(problem.start, x, risk)),
                energy=float(np.interp(problem.start, x, energy))))
    root_risk = float(np.interp(problem.start, x, risk))
    root_energy = float(np.interp(problem.start, x, energy))
    return dict(policy_kind=policy_kind, dual=float(dual),
        penalized_value=float(np.interp(problem.start, x, value)),
        original_value=problem.hit_cost*root_risk+root_energy,
        risk=root_risk, energy=root_energy, start_action=float(
            np.interp(problem.start, x[1:-1], policies[-1])),
        action_min=float(np.min(policies)), action_max=float(np.max(policies)),
        howard_iterations=iterations, maximum_hjb_residual=worst_residual,
        maximum_value_decomposition_error=worst_decomposition,
        grid=grid.__dict__, problem=problem.__dict__, traces=traces,
        policy=policies, positions=x, final_value=value, final_risk=risk,
        final_energy=energy)


def forward_check(problem, grid, result):
    """Adjoint propagation of the saved grid policy, without HJB solves."""
    dx, dt = grid.extent/grid.space_steps, problem.horizon/grid.time_steps
    coordinate = problem.start/dx
    low = int(math.floor(coordinate))
    mass = np.zeros(grid.space_steps-1)
    initial_left = max(0., 1-coordinate) if low == 0 else 0.
    initial_right = max(0., coordinate-low) if low+1 == grid.space_steps else 0.
    for index, weight in ((low, 1-(coordinate-low)), (low+1, coordinate-low)):
        if 0 < index < grid.space_steps:
            mass[index-1] += weight
    hit, upper, energy = initial_left, initial_right, 0.
    if initial_right and result["policy_kind"] == "maximum":
        energy += initial_right*problem.temperature/(4*problem.diffusion)*problem.bound**2*problem.horizon
    maximum_mass_error = 0.
    for index in range(grid.time_steps-1, -1, -1):
        actions = result["policy"][index]
        left, right = _rates(problem, dx, actions)
        matrix = _matrix(left, right, dt)
        transpose = np.zeros_like(matrix)
        transpose[1] = matrix[1]
        transpose[0, 1:] = matrix[2, :-1]
        transpose[2, :-1] = matrix[0, 1:]
        mass = solve_banded((1, 1), transpose, mass, check_finite=False)
        new_hit = dt*left[0]*mass[0]
        new_upper = dt*right[-1]*mass[-1]
        hit += float(new_hit)
        upper += float(new_upper)
        energy += float(dt*np.dot(mass, problem.temperature/(4*problem.diffusion)*actions**2))
        if result["policy_kind"] == "maximum":
            energy += float(new_upper*problem.temperature/(4*problem.diffusion)
                            *problem.bound**2*(index+1)*dt)
        maximum_mass_error = max(maximum_mass_error, abs(float(np.sum(mass))+hit+upper-1))
    original = problem.hit_cost*hit+energy
    return dict(hit=hit, upper_boundary_mass=upper, surviving_mass=float(np.sum(mass)),
        energy=energy, original_value=original,
        penalized_value=original+result["dual"]*hit,
        maximum_mass_error=maximum_mass_error,
        risk_difference=hit-result["risk"], energy_difference=energy-result["energy"],
        objective_difference=original-result["original_value"])


def fit_budget(problem, grid, epsilon, *, policy_kind="optimal", risk_tolerance=2e-5, max_solves=24):
    """Fit an initial grid dual once; never refit at conditional states.

Analytic floor violations reject before numerical solves. Finite-grid
feasibility is not a rigorous continuous risk bound.
"""
    problem.validate()
    grid.validate(problem)
    if type(epsilon) not in (int, float) or not math.isfinite(epsilon) or not 0 < epsilon < 1:
        raise ValueError("risk limit must lie in (0,1)")
    if type(risk_tolerance) not in (int, float) or not 0 < risk_tolerance <= 1e-3:
        raise ValueError("positive bounded risk tolerance required")
    if type(max_solves) is not int or not 2 <= max_solves <= 32:
        raise ValueError("bounded solve count required")
    if policy_kind not in ("optimal", "clipped_free"):
        raise ValueError("root fitting requires an admitted dual-indexed policy")
    floor = risk_floor(problem)
    if epsilon <= floor:
        raise ValueError("risk limit does not clear the FP64 analytic-floor admission screen")
    base = solve(problem, grid, 0., policy_kind)
    history = [dict(dual=0., risk=base["risk"], objective=base["original_value"])]
    if base["risk"] <= epsilon:
        return dict(binding=False, result=base, epsilon=epsilon, history=history, risk_floor=floor)
    maximum_dual = min(20., 30*problem.temperature-problem.hit_cost)
    low, high = 0., min(problem.temperature, maximum_dual)
    while len(history) < max_solves:
        candidate = solve(problem, grid, high, policy_kind)
        history.append(dict(dual=high, risk=candidate["risk"], objective=candidate["original_value"]))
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
            return dict(binding=True, result=best, epsilon=epsilon, history=history, risk_floor=floor)
        middle = (low+high)/2
        candidate = solve(problem, grid, middle, policy_kind)
        history.append(dict(dual=middle, risk=candidate["risk"], objective=candidate["original_value"]))
        if candidate["risk"] <= epsilon:
            high, best = middle, candidate
        else:
            low = middle
    if epsilon-best["risk"] <= risk_tolerance:
        return dict(binding=True, result=best, epsilon=epsilon, history=history, risk_floor=floor)
    raise ArithmeticError("root-dual bisection exhausted the declared budget")
