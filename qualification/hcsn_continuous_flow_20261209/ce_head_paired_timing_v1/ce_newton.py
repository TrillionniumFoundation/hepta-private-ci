"""Frozen-feature multinomial CE: explicit derivatives and Newton--CG.

The last design column is an intercept. The objective is exactly
mean cross_entropy(X @ theta, y) + lam * ||theta[:-1]||_F**2 / 2.
This module imports no autodiff framework and never changes an encoder.
"""
from dataclasses import asdict, dataclass
import math
import time

import numpy as np


@dataclass(frozen=True)
class Options:
    gradient_tolerance: float = 1e-8
    max_newton_steps: int = 100
    max_cg_steps: int = 1500
    cg_relative_cap: float = 0.1
    cg_absolute_floor: float = 1e-13
    max_line_search_steps: int = 40
    armijo: float = 1e-4
    max_seconds: float = 240.0
    damping_ladder: tuple = (0.0, 1e-10, 1e-8, 1e-6, 1e-4, 1e-2, 1.0)


def project_bias(vector):
    """Only eliminate the unidentifiable common intercept direction."""
    result = vector.copy()
    result[-1] -= result[-1].mean()
    return result


class CEProblem:
    def __init__(self, design, labels, classes, lam, deadline=None):
        self.x = np.array(design, dtype=np.float64, order="C", copy=True)
        self.y = np.array(labels, dtype=np.int64, order="C", copy=True)
        self.classes = int(classes)
        self.lam = float(lam)
        self.deadline = deadline
        if self.x.ndim != 2 or self.y.shape != (len(self.x),):
            raise ValueError("invalid design or labels shape")
        if len(self.x) == 0 or self.x.shape[1] == 0 or self.classes < 2:
            raise ValueError("nonempty design and at least two classes required")
        if not np.isfinite(self.x).all() or not np.isfinite(self.lam) or self.lam <= 0:
            raise ValueError("finite design and positive regularizer required")
        if not np.array_equal(self.x[:, -1], np.ones(len(self.x))):
            raise ValueError("last design column must be the exact intercept 1")
        if self.y.min() < 0 or self.y.max() >= self.classes:
            raise ValueError("class index out of range")
        if np.any(np.bincount(self.y, minlength=self.classes) == 0):
            raise ValueError("all classes must appear: unpenalized intercept optimum otherwise need not be finite")
        self.x2 = self.x * self.x
        self.rows = np.arange(len(self.x))
        self.function_calls = 0
        self.analytic_gradient_calls = 0
        self.hessian_vector_calls = 0

    def check_time(self):
        if self.deadline is not None and time.monotonic() > self.deadline:
            raise TimeoutError("fixed CE solver wall limit")

    def terms(self, theta, gradient=True):
        self.check_time()
        theta = np.asarray(theta, dtype=np.float64)
        if theta.shape != (self.x.shape[1], self.classes) or not np.isfinite(theta).all():
            raise ValueError("invalid or nonfinite parameter")
        logits = self.x @ theta
        if not np.isfinite(logits).all():
            raise ArithmeticError("nonfinite logits")
        shifted = logits - logits.max(axis=1, keepdims=True)
        exponentials = np.exp(shifted)
        denominators = exponentials.sum(axis=1, keepdims=True)
        probabilities = exponentials / denominators
        nll = np.mean(np.log(denominators[:, 0]) - shifted[self.rows, self.y])
        penalty = self.lam * np.sum(theta[:-1] * theta[:-1]) / 2
        objective = float(nll + penalty)
        self.function_calls += 1
        if not math.isfinite(objective):
            raise ArithmeticError("nonfinite CE objective")
        grad = None
        if gradient:
            residual = probabilities.copy()
            residual[self.rows, self.y] -= 1.0
            grad = self.x.T @ residual / len(self.x)
            grad[:-1] += self.lam * theta[:-1]
            self.analytic_gradient_calls += 1
            if not np.isfinite(grad).all():
                raise ArithmeticError("nonfinite CE gradient")
        return objective, grad, probabilities

    def hessian_vector(self, probabilities, direction, damping=0.0):
        self.check_time()
        products = self.x @ direction
        covariance_products = probabilities * (
            products - (probabilities * products).sum(axis=1, keepdims=True)
        )
        result = self.x.T @ covariance_products / len(self.x)
        result[:-1] += self.lam * direction[:-1]
        if damping:
            result += damping * direction
        self.hessian_vector_calls += 1
        if not np.isfinite(result).all():
            raise ArithmeticError("nonfinite Hessian-vector product")
        return project_bias(result)

    def preconditioner(self, probabilities, damping=0.0):
        diagonal = self.x2.T @ (probabilities * (1.0 - probabilities)) / len(self.x)
        diagonal[:-1] += self.lam
        diagonal += damping
        # This floor modifies only the preconditioner, never the objective/Hessian.
        floor = np.finfo(np.float64).eps * max(1.0, float(diagonal.max()))
        return np.maximum(diagonal, floor)


def conjugate_gradient(problem, probabilities, rhs, diagonal, damping, options):
    """PCG in the subspace with zero common intercept; no inverse is formed."""
    rhs = project_bias(rhs)
    solution = np.zeros_like(rhs)
    residual = rhs.copy()
    initial_norm = float(np.linalg.norm(residual))
    relative = min(options.cg_relative_cap, math.sqrt(initial_norm))
    threshold = max(options.cg_absolute_floor, relative * initial_norm)
    record = {"iterations": 0, "initial_residual_norm": initial_norm,
              "threshold": threshold, "status": "iteration_limit"}
    if initial_norm <= threshold:
        record.update(status="residual_gate", residual_norm=initial_norm)
        return solution, record
    preconditioned = project_bias(residual / diagonal)
    direction = preconditioned.copy()
    rz = float(np.sum(residual * preconditioned))
    if rz <= 0 or not math.isfinite(rz):
        raise ArithmeticError("invalid initial preconditioned residual")
    for iteration in range(options.max_cg_steps):
        image = problem.hessian_vector(probabilities, direction, damping)
        curvature = float(np.sum(direction * image))
        if curvature <= 0 or not math.isfinite(curvature):
            record["status"] = "nonpositive_curvature"
            break
        alpha = rz / curvature
        solution = project_bias(solution + alpha * direction)
        residual = project_bias(residual - alpha * image)
        residual_norm = float(np.linalg.norm(residual))
        record["iterations"] = iteration + 1
        if residual_norm <= threshold:
            record["status"] = "residual_gate"
            break
        preconditioned = project_bias(residual / diagonal)
        new_rz = float(np.sum(residual * preconditioned))
        if new_rz <= 0 or not math.isfinite(new_rz):
            record["status"] = "invalid_preconditioned_residual"
            break
        direction = project_bias(preconditioned + (new_rz / rz) * direction)
        rz = new_rz
    # Recompute the actual residual so recurrence drift cannot masquerade as convergence.
    actual = rhs - problem.hessian_vector(probabilities, solution, damping)
    record["residual_norm"] = float(np.linalg.norm(actual))
    record["actual_residual_gate"] = bool(record["residual_norm"] <= threshold)
    return solution, record


def solve(design, labels, start, lam, options=None, derivative_callback=None,
          progress_callback=None):
    """Solve from the supplied parent start and retain an explicit termination record.

    A supplied derivative_callback returns objective, gradient and probabilities
    from a separately counted baseline forward/backward, e.g. true Torch
    autograd. Reusing its probabilities avoids a second forward per Newton step.
    The default method uses no such callback. An independent analytic gradient
    always determines the final external gate.
    """
    options = Options() if options is None else options
    began = time.monotonic()
    theta = np.array(start, dtype=np.float64, order="C", copy=True)
    problem = CEProblem(design, labels, theta.shape[1], lam,
                        began + options.max_seconds)
    record = {"method": "analytic_ce_newton_cg" if derivative_callback is None else "autograd_ce_newton_cg",
              "options": asdict(options), "lambda": float(lam),
              "backward_calls": 0, "derivative_callback_calls": 0,
              "maximum_callback_gradient_difference": 0.0,
              "encoder_backward_calls": 0, "steps": [], "status": "incomplete"}
    try:
        for iteration in range(options.max_newton_steps + 1):
            if derivative_callback is None:
                objective, gradient, probabilities = problem.terms(theta)
            else:
                problem.check_time()
                objective, gradient, probabilities = derivative_callback(theta)
                record["derivative_callback_calls"] += 1
                record["backward_calls"] += 1
                gradient = np.asarray(gradient, dtype=np.float64)
                probabilities = np.asarray(probabilities, dtype=np.float64)
                objective = float(objective)
                if (gradient.shape != theta.shape or not np.isfinite(gradient).all()
                    or probabilities.shape != (len(problem.x), problem.classes)
                    or not np.isfinite(probabilities).all() or not math.isfinite(objective)):
                    raise ArithmeticError("baseline returned invalid derivative data")
            maximum = float(np.max(np.abs(gradient)))
            record.update(objective=objective, gradient_max=maximum,
                          gradient_gate=bool(maximum <= options.gradient_tolerance))
            if maximum <= options.gradient_tolerance:
                record.update(status="provisionally_converged", termination="gradient_gate_pending_independent_check")
                break
            if iteration == options.max_newton_steps:
                record.update(status="not_converged", termination="newton_step_limit")
                break
            raw_gradient = gradient
            gradient = project_bias(gradient)
            trials = []
            accepted = False
            for damping in options.damping_ladder:
                diagonal = problem.preconditioner(probabilities, damping)
                step, inner = conjugate_gradient(problem, probabilities, -gradient,
                                                 diagonal, damping, options)
                slope = float(np.sum(raw_gradient * step))
                trial = {"damping": damping, "cg": inner, "slope": slope,
                         "line_search_evaluations": 0, "accepted": False}
                trials.append(trial)
                if not math.isfinite(slope) or slope >= 0:
                    continue
                alpha = 1.0
                for _ in range(options.max_line_search_steps):
                    candidate = theta + alpha * step
                    next_value, _, _ = problem.terms(candidate, gradient=False)
                    trial["line_search_evaluations"] += 1
                    if next_value <= objective + options.armijo * alpha * slope:
                        trial.update(accepted=True, step_size=alpha, objective_after=next_value)
                        theta = candidate
                        accepted = True
                        break
                    alpha *= 0.5
                if accepted:
                    break
            step_record = {"iteration": iteration, "objective_before": objective,
                           "gradient_max_before": maximum, "trials": trials,
                           "accepted": accepted}
            record["steps"].append(step_record)
            if progress_callback is not None:
                progress_callback(step_record)
            if not accepted:
                record.update(status="not_converged", termination="fixed_damping_and_line_search_exhausted")
                break
    except Exception as exc:
        record.update(status="failed", termination="exception",
                      exception_type=type(exc).__name__, exception=str(exc))
    optimization_end = time.monotonic()
    # Mandatory terminal diagnostics are separately timed; no further solver step
    # is admitted after the optimization budget expires.
    problem.deadline = None
    try:
        final_objective, final_gradient, _ = problem.terms(theta)
        final_maximum = float(np.max(np.abs(final_gradient)))
        record.update(objective=final_objective, gradient_max=final_maximum,
                      gradient_gate=bool(final_maximum <= options.gradient_tolerance))
        if record["status"] == "provisionally_converged":
            record["maximum_callback_gradient_difference"] = float(np.max(np.abs(gradient - final_gradient)))
            record.update(status="converged" if record["gradient_gate"] else "not_converged",
                          termination="independent_analytic_gradient_gate" if record["gradient_gate"] else "independent_gradient_gate_failed")
    except Exception as exc:
        record.update(status="failed", termination="terminal_diagnostic_failed",
                      diagnostic_exception_type=type(exc).__name__, diagnostic_exception=str(exc))
    record.update(wall_seconds=time.monotonic() - began,
                  optimization_wall_seconds=optimization_end - began,
                  final_diagnostic_seconds=time.monotonic() - optimization_end,
                  function_calls=problem.function_calls,
                  analytic_gradient_calls=problem.analytic_gradient_calls,
                  hessian_vector_calls=problem.hessian_vector_calls,
                  completed_newton_steps=sum(x["accepted"] for x in record["steps"]))
    return theta, record
