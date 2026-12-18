"""Reconstructed scalar affine-boundary calibration after the executor reset.

Historical run hashes do not identify this file. For A(t)=x+mu*t+sigma*W(t),
b(t)=v*t, solve P(tau<=T)=q. This edits one known boundary slope, not an encoder.
The first-passage identities already appear in f1d6bf2 MOVING_ZH.md.
"""

from dataclasses import dataclass
import math
from pathlib import Path
import sys
import time

import numpy as np
from scipy.optimize import brentq
from scipy.special import erfcx, log_ndtr

_SOURCE_ROOT = Path(__file__).resolve().parent.parent
if str(_SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(_SOURCE_ROOT))
from moving_boundary import hit_and_survival


@dataclass(frozen=True)
class RiskProblem:
    distance: float
    drift: float
    sigma: float
    horizon: float
    target: float

    def __post_init__(self):
        if not all(math.isfinite(value) for value in self.__dict__.values()):
            raise ValueError("all problem inputs must be finite scalars")
        if min(self.distance, self.sigma, self.horizon) <= 0:
            raise ValueError("distance, sigma and horizon must be positive")
        if not 0 < self.target < 1:
            raise ValueError("a finite unique slope requires target in (0, 1)")

    @property
    def scale(self):
        return self.distance / self.horizon + self.sigma / math.sqrt(self.horizon)

    @property
    def target_logit(self):
        return math.log(self.target) - math.log1p(-self.target)


def slope_derivative(problem, velocity):
    """Analytic dF/dv after exact cancellation of normal-density terms."""
    a = problem.drift - float(velocity)
    x, sigma, horizon = problem.distance, problem.sigma, problem.horizon
    scale = sigma * math.sqrt(horizon)
    z, u = (x + a * horizon) / scale, (x - a * horizon) / scale
    reflected_log = (
        -0.5 * z * z - math.log(2) + math.log(erfcx(u / math.sqrt(2)))
        if u >= 0
        else -2 * a * x / sigma**2 + float(log_ndtr(-u))
    )
    return math.exp(math.log(2 * x / sigma**2) + reflected_log)


def evaluate(problem, velocity):
    """Use separately evaluated survival to preserve small high-risk tails."""
    hit, survival = hit_and_survival(
        problem.distance,
        problem.drift - float(velocity),
        problem.sigma,
        problem.horizon,
    )
    hit, survival = float(hit), float(survival)
    if not math.isfinite(hit + survival) or min(hit, survival) < 0:
        raise ArithmeticError("invalid probability evaluation")
    if abs(hit + survival - 1) > 1e-10:
        raise ArithmeticError("affine probability mass failed")
    log_hit = math.log(hit) if hit > 0 else -math.inf
    log_survival = math.log(survival) if survival > 0 else -math.inf
    residual = log_hit - log_survival - problem.target_logit
    tail_relative = (
        abs(hit - problem.target) / problem.target
        if problem.target <= 0.5
        else abs(survival - (1 - problem.target)) / (1 - problem.target)
    )
    return {
        "velocity": float(velocity),
        "hit": hit,
        "survival": survival,
        "logit_residual": residual,
        "tail_relative_error": tail_relative,
    }


def _bracket(objective, max_expansions, limits):
    if limits is not None:
        lo, hi = limits
        if not math.isfinite(lo + hi) or lo >= hi:
            raise ValueError("velocity limits must be finite and ordered")
        flo, fhi = objective(lo), objective(hi)
        if flo > 0 or fhi < 0:
            raise ValueError("target not reachable inside supplied velocity limits")
        return lo, hi, flo, fhi, 0
    lo, hi = -1.0, 1.0
    flo, fhi = objective(lo), objective(hi)
    for expansion in range(max_expansions + 1):
        if flo <= 0 <= fhi:
            return lo, hi, flo, fhi, expansion
        if flo > 0:
            lo *= 2
            flo = objective(lo)
        if fhi < 0:
            hi *= 2
            fhi = objective(hi)
    raise RuntimeError("bracket expansion budget exhausted")


def calibrate(
    problem,
    method="brent",
    *,
    tolerance=1e-8,
    max_iterations=256,
    max_expansions=32,
    velocity_limits=None,
):
    """Solve at a common velocity scale; retain failures and actual residuals.

    The bracket is centered on v=mu. Bisection/Newton use its center as first
    candidate; Brent starts with the bracket. No reverse-mode gradient is used.
    Endpoint iteration counts are normalized without changing the SciPy solve.
    """
    started = time.perf_counter()
    if method not in {"bisect", "brent", "newton"}:
        raise ValueError("method must be bisect, brent or newton")
    if tolerance <= 0 or not math.isfinite(tolerance):
        raise ValueError("tolerance must be positive and finite")
    evaluations, derivative_evaluations, iterations = 0, 0, 0
    u, bracket, error = 0.0, None, None

    def objective(value):
        nonlocal evaluations
        evaluations += 1
        return evaluate(problem, problem.drift + value * problem.scale)[
            "logit_residual"
        ]

    limits = None
    if velocity_limits is not None:
        limits = tuple((x - problem.drift) / problem.scale for x in velocity_limits)
    try:
        lo, hi, flo, fhi, expansions = _bracket(objective, max_expansions, limits)
        bracket = [
            problem.drift + lo * problem.scale,
            problem.drift + hi * problem.scale,
        ]
        if method == "brent":
            u, info = brentq(
                objective,
                lo,
                hi,
                xtol=1e-13,
                rtol=4 * np.finfo(float).eps,
                maxiter=max_iterations,
                full_output=True,
                disp=False,
            )
            # Endpoint exits can leave SciPy's iteration diagnostic undefined.
            iterations = 0 if u == lo or u == hi else int(info.iterations)
            if not info.converged:
                error = "Brent iteration budget exhausted"
        else:
            u = min(max(0.0, lo), hi)
            for iterations in range(1, max_iterations + 1):
                residual = objective(u)
                if abs(residual) <= tolerance:
                    break
                if residual < 0:
                    lo, flo = u, residual
                else:
                    hi, fhi = u, residual
                proposal = (lo + hi) / 2
                if method == "newton":
                    velocity = problem.drift + u * problem.scale
                    stats = evaluate(problem, velocity)
                    evaluations += 1
                    derivative = slope_derivative(problem, velocity)
                    derivative_evaluations += 1
                    if stats["hit"] > 0 and stats["survival"] > 0:
                        jacobian = (
                            problem.scale
                            * derivative
                            * (1 / stats["hit"] + 1 / stats["survival"])
                        )
                        if math.isfinite(jacobian) and jacobian > 0:
                            candidate = u - residual / jacobian
                            if lo < candidate < hi:
                                proposal = candidate
                u = proposal
            else:
                error = "iteration budget exhausted"
        stats = evaluate(problem, problem.drift + u * problem.scale)
        evaluations += 1
        converged = abs(stats["logit_residual"]) <= tolerance
        if not converged and error is None:
            error = "step termination did not meet probability tolerance"
    except (ValueError, ArithmeticError, RuntimeError, OverflowError) as exc:
        stats = evaluate(problem, problem.drift + u * problem.scale)
        evaluations += 1
        converged, error, expansions = False, str(exc), None
    derivative = slope_derivative(problem, stats["velocity"])
    derivative_evaluations += 1
    return {
        "method": method,
        **stats,
        "converged": converged,
        "error": error,
        "iterations": iterations,
        "evaluations": evaluations,
        "derivative_evaluations": derivative_evaluations,
        "bracket_expansions": expansions,
        "initial_bracket_velocity": bracket,
        "d_probability_d_velocity": derivative,
        "d_velocity_d_target": 1 / derivative if derivative > 0 else math.inf,
        "d_velocity_d_target_logit": problem.target * (1 - problem.target) / derivative
        if derivative > 0
        else math.inf,
        "seconds": time.perf_counter() - started,
    }


def calibrate_adam(problem, *, tolerance=1e-8, max_iterations=4000, learning_rate=0.1):
    """Matched scalar log-odds objective and independent NumPy acceptance.

    Tensor/optimizer construction and the final check are timed. Imports are
    recorded separately by the runner. No tuning or hidden retries occur.
    """
    import torch
    from torch_boundary import hit_and_survival as torch_hit

    started = time.perf_counter()
    u = torch.tensor(0.0, dtype=torch.float64, requires_grad=True)
    optimizer = torch.optim.Adam([u], lr=learning_rate)
    x, sigma, horizon = (
        torch.tensor(value, dtype=torch.float64)
        for value in (problem.distance, problem.sigma, problem.horizon)
    )
    error, evaluations, iterations, backward_calls = None, 0, 0, 0
    history = []
    for iterations in range(max_iterations + 1):
        hit, survival = torch_hit(x, -u * problem.scale, sigma, horizon)
        evaluations += 1
        residual = torch.log(hit) - torch.log(survival) - problem.target_logit
        observed = float(residual.detach())
        if iterations == 0 or iterations % 100 == 0:
            history.append([iterations, float(u.detach()), observed])
        if math.isfinite(observed) and abs(observed) <= tolerance:
            break
        if not math.isfinite(observed):
            error = "nonfinite log-odds objective"
            break
        if iterations == max_iterations:
            error = "Adam update budget exhausted"
            break
        optimizer.zero_grad(set_to_none=True)
        (0.5 * residual.square()).backward()
        backward_calls += 1
        if u.grad is None or not torch.isfinite(u.grad):
            error = "nonfinite gradient"
            break
        optimizer.step()
    velocity = problem.drift + float(u.detach()) * problem.scale
    stats = evaluate(problem, velocity)
    evaluations += 1
    converged = abs(stats["logit_residual"]) <= tolerance
    if not converged and error is None:
        error = "Torch stop did not meet independent NumPy tolerance"
    derivative = slope_derivative(problem, velocity)
    return {
        "method": "adam",
        **stats,
        "converged": converged,
        "error": error,
        "iterations": iterations,
        "evaluations": evaluations,
        "derivative_evaluations": 1,
        "backward_calls": backward_calls,
        "initial_bracket_velocity": None,
        "history_every_100": history,
        "d_probability_d_velocity": derivative,
        "d_velocity_d_target": 1 / derivative if derivative > 0 else math.inf,
        "d_velocity_d_target_logit": problem.target * (1 - problem.target) / derivative
        if derivative > 0
        else math.inf,
        "seconds": time.perf_counter() - started,
    }
