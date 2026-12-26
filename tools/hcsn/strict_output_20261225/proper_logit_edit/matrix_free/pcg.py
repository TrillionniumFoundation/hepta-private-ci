"""Preconditioned conjugate gradients with true-residual qualification."""
import math
from time import perf_counter

import numpy as np


def solve_pcg(matvec, rhs, diagonal, rtol=.1, maxiter=256, progress=None):
    if rhs.dtype != np.float64 or diagonal.shape != rhs.shape or not np.isfinite(rhs).all():
        raise ValueError("finite FP64 right-hand side and matching preconditioner required")
    if not np.isfinite(diagonal).all() or not np.all(diagonal > 0):
        raise ValueError("positive finite preconditioner required")
    if not 0 < rtol < 1 or type(maxiter) is not int or maxiter < 1:
        raise ValueError("invalid PCG controls")
    report = {} if progress is None else progress
    started = perf_counter()
    norm = float(np.linalg.norm(rhs))
    report.update(status="running", iterations=0, matvec_attempts=0, matvec_completed=0,
                  rtol=float(rtol), rhs_norm=norm, relative_residual=None, converged=False)

    def apply(value):
        report["matvec_attempts"] += 1
        output = matvec(value)
        if output.shape != rhs.shape or not np.isfinite(output).all():
            raise ArithmeticError("invalid Hessian-vector result")
        report["matvec_completed"] += 1
        return output

    x = np.zeros_like(rhs)
    try:
        if norm == 0:
            report.update(status="zero_rhs", relative_residual=0., converged=True)
            return x, report
        residual = rhs.copy()
        z = residual / diagonal
        direction = z.copy()
        product = float(np.sum(residual * z))
        for iteration in range(1, maxiter + 1):
            h_direction = apply(direction)
            curvature = float(np.sum(direction * h_direction))
            if not math.isfinite(curvature) or curvature <= 0 or product <= 0:
                raise ArithmeticError("PCG lost positive curvature")
            alpha = product / curvature
            x += alpha * direction
            residual -= alpha * h_direction
            report["iterations"] = iteration
            recursive_norm = float(np.linalg.norm(residual))
            if recursive_norm <= rtol * norm or iteration % 8 == 0 or iteration == maxiter:
                residual = rhs - apply(x)
                true_norm = float(np.linalg.norm(residual))
                report["relative_residual"] = true_norm / norm
                if true_norm <= rtol * norm:
                    report.update(status="residual_met", converged=True)
                    return x, report
            z = residual / diagonal
            updated_product = float(np.sum(residual * z))
            direction = z + (updated_product / product) * direction
            product = updated_product
        report["status"] = "iteration_budget"
        return x, report
    except Exception as error:
        report.update(status="execution_failure", failure=type(error).__name__ + ": " + str(error))
        raise
    finally:
        report["seconds"] = perf_counter() - started
