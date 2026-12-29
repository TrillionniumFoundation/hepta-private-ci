"""Monotone implicit scalar NDU control on a periodic Markov chain.

The finite-grid driver is r + alpha*u + kappa*tanh(u) + beta*link(z).
Z uses the actual centered increment variance; three-point innovations also
have an orthogonal martingale remainder. No analytic value is used to solve.
"""
from dataclasses import dataclass
import math
from typing import Callable

import numpy as np


@dataclass(frozen=True)
class Driver:
    alpha: float = -0.2
    kappa: float = 0.35
    beta: float = 0.45
    z_link: str = "tanh"

    def __post_init__(self):
        if any(isinstance(v, bool) or not math.isfinite(v)
               for v in (self.alpha, self.kappa, self.beta)):
            raise ValueError("finite driver coefficients required")
        if self.z_link not in ("tanh", "linear"):
            raise ValueError("z_link must be tanh or linear")

    @property
    def u_lipschitz(self):
        return abs(self.alpha) + abs(self.kappa)

    def z_value(self, z):
        return self.beta * (np.tanh(z) if self.z_link == "tanh" else z)


@dataclass(frozen=True)
class Problem:
    terminal: Callable
    drift: Callable
    reward: Callable
    driver: Driver = Driver()
    actions: tuple = (-1.0, 0.0, 1.0)
    horizon: float = 1.0
    sigma: float = 0.8
    period: float = 2 * math.pi

    def __post_init__(self):
        if any(isinstance(v, bool) or not math.isfinite(v) or v <= 0
               for v in (self.horizon, self.sigma, self.period)):
            raise ValueError("positive finite horizon, diffusion and period required")
        if not 1 <= len(self.actions) <= 32 or len(set(self.actions)) != len(self.actions):
            raise ValueError("one to 32 distinct actions required")
        if any(isinstance(a, bool) or not math.isfinite(a) for a in self.actions):
            raise ValueError("finite numeric action labels required")


@dataclass
class Grid:
    x: np.ndarray
    dt: float
    steps: int
    probabilities: np.ndarray
    noise: np.ndarray
    variance: np.ndarray
    z_weights: np.ndarray
    admission: dict


def _field(value, shape):
    out = np.broadcast_to(np.asarray(value, dtype=np.float64), shape)
    if not np.isfinite(out).all():
        raise ValueError("model callback returned nonfinite values")
    return out


def make_grid(problem, nodes, steps=None):
    if isinstance(nodes, bool) or not isinstance(nodes, int) or not 8 <= nodes <= 4096:
        raise ValueError("nodes must be an integer in [8, 4096]")
    h = problem.period / nodes
    if steps is None:
        steps = max(1, math.ceil(problem.horizon * problem.sigma**2 / (0.8*h*h)),
                    math.ceil(2 * problem.horizon * problem.driver.u_lipschitz))
    if isinstance(steps, bool) or not isinstance(steps, int) or not 1 <= steps <= 65536:
        raise ValueError("steps must be an integer in [1, 65536]")
    if steps * nodes * len(problem.actions) > 16_000_000:
        raise ValueError("declared finite work profile exceeded")
    dt = problem.horizon / steps
    x = np.arange(nodes, dtype=np.float64) * h
    b = np.stack([_field(problem.drift(x, a), x.shape) for a in problem.actions])
    q = dt * problem.sigma**2 / (h*h)
    p = np.stack((q/2 - b*dt/(2*h), np.full_like(b, 1-q),
                  q/2 + b*dt/(2*h)), axis=1)
    if not np.isfinite(p).all() or p.min() < 0 or p.max() > 1:
        raise ValueError("transition probabilities violate the drift/diffusion CFL gate")
    implicit_margin = 1 - dt * problem.driver.u_lipschitz
    if implicit_margin <= 64 * np.finfo(float).eps:
        raise ValueError("implicit driver lacks a positive uniqueness margin")
    offsets = np.array([-h, 0.0, h])[None, :, None]
    raw_noise = (offsets - b[:, None, :] * dt) / problem.sigma
    # Real arithmetic has zero mean already. Center the floating representation.
    noise = raw_noise - np.sum(p * raw_noise, axis=1)[:, None, :]
    variance = np.sum(p * noise**2, axis=1)
    if not np.isfinite(variance).all() or variance.min() < np.finfo(float).tiny:
        raise ValueError("increment covariance is singular or unrepresentable")
    z_weights = p * noise / variance[:, None, :]
    margin = 1 - dt * abs(problem.driver.beta) * abs(noise) / variance[:, None, :]
    if margin.min() <= 64 * np.finfo(float).eps:
        raise ValueError("z sensitivity violates the monotone transition gate")
    ideal_variance = dt - b*b*dt*dt/(problem.sigma**2)
    admission = {
        "nodes": nodes, "steps": steps, "dt": dt, "h": h, "diffusion_cfl": q,
        "minimum_probability": float(p.min()),
        "minimum_variance": float(variance.min()),
        "implicit_margin": implicit_margin,
        "monotonicity_factor_margin": float(margin.min()),
        "mass_error": float(abs(p.sum(1)-1).max()),
        "centered_noise_mean_error": float(abs((p*noise).sum(1)).max()),
        "variance_formula_error": float(abs(variance-ideal_variance).max()),
        "variance_is_not_assumed_dt": True,
        "work_cells_actions": steps * nodes * len(problem.actions),
    }
    return Grid(x, dt, steps, p, noise, variance, z_weights, admission)


def implicit_values(mean, reward, z, dt, driver, tolerance=4e-14):
    """Safeguarded Newton roots, with a driver-derived enclosing interval."""
    if not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("positive finite root tolerance required")
    if not 0 <= dt * driver.u_lipschitz < 1:
        raise ValueError("dt*L_u must be smaller than one")
    v = mean + dt * (reward + driver.z_value(z))
    coefficient = 1 - dt*driver.alpha
    radius = dt * abs(driver.kappa)
    low, high = (v-radius)/coefficient, (v+radius)/coefficient
    u = v/coefficient
    if not all(np.isfinite(a).all() for a in (v, low, high, u)):
        raise ArithmeticError("root interval is not finite")
    for iteration in range(65):
        tanh_u = np.tanh(u)
        residual = coefficient*u - dt*driver.kappa*tanh_u - v
        active = abs(residual) > tolerance * (1+abs(u))
        if not active.any():
            return u, float(abs(residual).max()), iteration
        if iteration == 64:
            raise ArithmeticError("implicit driver root did not meet its residual tolerance")
        low = np.where(residual < 0, u, low)
        high = np.where(residual > 0, u, high)
        derivative = coefficient - dt*driver.kappa*(1-tanh_u*tanh_u)
        proposal = u-residual/derivative
        inside = (proposal > low) & (proposal < high) & np.isfinite(proposal)
        proposal = np.where(inside, proposal, low+(high-low)/2)
        u = np.where(active, proposal, u)
    raise AssertionError("unreachable")


def action_values(problem, grid, next_value, step):
    """All actions use the same next-time value and the same fixed objective."""
    value = _field(next_value, grid.x.shape)
    successors = np.stack((np.roll(value, 1), value, np.roll(value, -1)))
    mean = np.sum(grid.probabilities * successors[None, :, :], axis=1)
    z = np.sum(grid.z_weights * successors[None, :, :], axis=1)
    reward = np.stack([_field(problem.reward(step*grid.dt, grid.x, a), grid.x.shape)
                       for a in problem.actions])
    u, residual, iterations = implicit_values(mean, reward, z, grid.dt, problem.driver)
    if not np.isfinite(u).all() or not np.isfinite(z).all():
        raise ArithmeticError("nonfinite action value or noise coefficient")
    return u, z, residual, iterations


def solve(problem, nodes, steps=None, *, policy=None, retain_history=False):
    """Backward solve, optionally evaluating a fixed time/state action table.

    Policies contain action indices, not labels. The returned residual budget
    bounds implicit-root error in exact arithmetic; it does not bound all
    floating-point arithmetic or the continuous-model discretization error.
    """
    grid = make_grid(problem, nodes, steps)
    if policy is not None:
        policy = np.asarray(policy)
        if (policy.shape != (grid.steps, nodes) or policy.dtype.kind not in "iu"
                or policy.min() < 0 or policy.max() >= len(problem.actions)):
            raise ValueError("fixed policy must be a legal [steps,nodes] action-index table")
    value = _field(problem.terminal(grid.x), grid.x.shape).copy()
    chosen = np.empty((grid.steps, nodes), dtype=np.uint8)
    history = np.empty((grid.steps+1, nodes)) if retain_history else None
    if history is not None:
        history[-1] = value
    residuals = np.zeros(grid.steps)
    control_gaps = np.zeros(grid.steps)
    separations = np.zeros(grid.steps)
    iterations = np.zeros(grid.steps, dtype=np.uint8)
    root_error_budget = 0.0
    indices = np.arange(nodes)
    for step in range(grid.steps-1, -1, -1):
        candidates, z, residuals[step], iterations[step] = action_values(problem, grid, value, step)
        selected = np.argmax(candidates, axis=0) if policy is None else policy[step]
        chosen[step] = selected
        value = candidates[selected, indices]
        control_gaps[step] = float((candidates.max(0)-value).max())
        if len(problem.actions) > 1:
            ordered = np.sort(candidates, axis=0)
            separations[step] = float((ordered[-1]-ordered[-2]).min())
        root_error_budget = (root_error_budget+residuals[step])/grid.admission["implicit_margin"]
        if not math.isfinite(root_error_budget):
            raise ArithmeticError("root-error accumulation is not representable")
        if history is not None:
            history[step] = value
    return {
        "x": grid.x, "value": value, "z": z[chosen[0], indices], "policy": chosen,
        "value_history": history, "admission": grid.admission,
        "step_root_residuals": residuals, "step_control_gaps": control_gaps,
        "step_minimum_action_separations": separations, "step_root_iterations": iterations,
        "root_error_budget_exact_arithmetic": root_error_budget,
    }
