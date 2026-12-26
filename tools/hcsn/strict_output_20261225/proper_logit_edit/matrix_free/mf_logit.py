"""Matrix-free protected robust-logit Newton with real preconditioned CG.

The frozen parent supplies the identical fixed-target loss, analytic gradient,
and stable loss-difference formula. This continuation has its own construction
and outer loop; no parent file or profile limit is modified.
"""
import math
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from logit_edit import ProtectedLogit, SolveBudget, matrix
from pcg import solve_pcg


class MatrixFreeLogit(ProtectedLogit):
    """A fixed feature model whose Newton systems use only Hessian-vector products."""
    def __init__(self, features, weights, protected_columns=None, lam=.25, rank_rtol=None, pcg_maxiter=256):
        started = perf_counter()
        x = matrix(features, "features")
        w0 = matrix(weights, "weights")
        n, d = x.shape
        if not 1 <= n <= 512 or not 1 <= d <= 4096 or w0.shape[0] != d or not 2 <= w0.shape[1] <= 64:
            raise ValueError("profile requires 1..512 rows, 1..4096 features, 2..64 classes")
        if not math.isfinite(lam) or lam <= 0:
            raise ValueError("positive finite ridge required")
        if protected_columns is None:
            protected_columns = np.empty((d, 0), dtype=np.float64)
        columns = matrix(protected_columns, "protection columns")
        if columns.shape[0] != d or columns.shape[1] > d:
            raise ValueError("invalid protection dimensions")
        if columns.shape[1] and np.max(abs(columns.T @ columns - np.eye(columns.shape[1]))) > 1e-10:
            raise ValueError("protection columns must be orthonormal")
        null = np.linalg.qr(columns, mode="complete")[0][:, columns.shape[1]:]
        free = x @ null
        u, singular, vt = np.linalg.svd(free, full_matrices=False)
        rtol = max(free.shape) * np.finfo(np.float64).eps if rank_rtol is None else rank_rtol
        if not math.isfinite(rtol) or not 0 < rtol < 1:
            raise ValueError("rank_rtol must be in (0,1)")
        cutoff = float(rtol * singular[0]) if len(singular) else 0.
        keep = singular > cutoff
        self.z = (u[:, keep] * singular[keep]).copy()
        self.v = (vt[keep] @ null.T).T.copy()
        if self.z.shape[1] * w0.shape[1] > 32768:
            raise ValueError("matrix-free profile is limited to 32768 retained coefficients")
        self.x, self.w0, self.columns = [value.copy() for value in (x, w0, columns)]
        self.base = matrix(x @ w0, "base logits").copy()
        self.lam = float(lam)
        self.lipschitz = float(singular[keep].max() ** 2 / lam) if np.any(keep) else 0.
        self.rank_profile = dict(rank=int(np.sum(keep)), cutoff=cutoff, rank_rtol=float(rtol),
                                 largest_discarded=float(singular[~keep].max(initial=0.)),
                                 scope="declared retained protected feature span")
        self.factor_seconds = perf_counter() - started
        if type(pcg_maxiter) is not int or pcg_maxiter < 1:
            raise ValueError("positive PCG iteration budget required")
        self.pcg_maxiter = pcg_maxiter
        self.last_result = None


    def hessian_vector(self, value, probability):
        value = matrix(value, "Hessian direction", (self.z.shape[1], self.base.shape[1]))
        projected = self.z @ value
        centered = projected - np.sum(probability * projected, axis=1, keepdims=True)
        return self.lam * value + self.z.T @ (probability * centered)

    def solve(self, domain, max_outer=512, max_inner=24, max_seconds=30., tol=1e-8,
              inner_tol=1e-9, require_convergence=True):
        """Projected target ascent with inexact Newton and independently valid bounds.

        The domain must implement project, linear (minimizing cost), and check.
        No query features, query labels or exact point-teacher targets are inputs.
        """
        if type(max_outer) is not int or max_outer < 0 or type(max_inner) is not int or max_inner < 1:
            raise ValueError("invalid iteration budgets")
        if not 0 < max_seconds < math.inf or not 0 < tol < 1 or not 0 < inner_tol < 1:
            raise ValueError("invalid clock or tolerances")
        started = perf_counter()
        counters = {}
        history = []
        linear_history = []
        best_upper, best_lower = math.inf, -math.inf
        best_b = np.zeros((self.z.shape[1], self.base.shape[1]), dtype=np.float64)
        b = best_b.copy()
        best_dual = None
        status = "outer_budget"
        failure = None

        def timed(kind, function):
            if perf_counter() - started > max_seconds:
                raise SolveBudget("wall budget reached before " + kind)
            counter = counters.setdefault(kind, dict(attempted=0, completed=0, seconds=0.))
            counter["attempted"] += 1
            at = perf_counter()
            try:
                value = function()
                counter["completed"] += 1
                return value
            finally:
                counter["seconds"] += perf_counter() - at

        def inner(coefficients, target):
            for step in range(max_inner):
                evaluation = timed("fixed_target", lambda: self.fixed_target(coefficients, target))
                gradient = evaluation["gradient"]
                if np.max(abs(gradient), initial=0.) <= inner_tol:
                    return coefficients, step, "gradient_tolerance"
                q = evaluation["q"]
                diagonal = timed("preconditioner", lambda: self.lam + (self.z**2).T @ (q*(1-q)))
                eta = min(.1, math.sqrt(float(np.linalg.norm(gradient))))
                progress = dict(applied=False, gradient_fallback=False)
                linear_history.append(progress)
                direction, _ = timed("pcg_solve", lambda: solve_pcg(
                    lambda value: timed("hvp", lambda: self.hessian_vector(value, q)),
                    -gradient, diagonal, rtol=eta, maxiter=self.pcg_maxiter, progress=progress))
                slope = float(np.sum(direction * gradient))
                if not slope < 0:
                    direction = -gradient / diagonal
                    slope = float(np.sum(direction * gradient))
                    progress["gradient_fallback"] = True
                if not slope < 0:
                    raise ArithmeticError("inexact Newton and gradient fallback failed descent")
                progress["slope"] = slope
                progress["applied"] = True
                alpha = 1.
                for _ in range(30):
                    increment = alpha * direction
                    change = timed("line_search", lambda: self.loss_change(coefficients, target, increment, evaluation))
                    if change <= 1e-4 * alpha * slope:
                        coefficients = coefficients + increment
                        break
                    alpha *= .5
                else:
                    raise ArithmeticError("Newton line search exhausted")
            return coefficients, max_inner, "inner_budget"

        try:
            p = timed("target_projection", lambda: domain.project(np.full_like(self.base, 1 / self.base.shape[1])))
            for step in range(max_outer + 1):
                timed("target_validation", lambda: domain.check(p))
                b, inner_steps, inner_termination = inner(b, p)
                evaluation = timed("fixed_target", lambda: self.fixed_target(b, p))
                logits, q = evaluation["logits"], evaluation["q"]
                adversary = timed("target_linear", lambda: domain.linear(logits))
                timed("target_validation", lambda: domain.check(adversary))
                r = q - p
                lower = float(np.sum(r * self.base) - np.sum(q * evaluation["logq"])
                              - np.sum((self.z.T @ r) ** 2) / (2 * self.lam))
                upper = float(evaluation["value"] + np.sum((p - adversary) * logits))
                target_gap = float(np.sum((p - adversary) * logits))
                stationarity_gap = float(np.sum(evaluation["gradient"] ** 2) / (2 * self.lam))
                gap_identity = target_gap + stationarity_gap
                scale = max(1., abs(upper), abs(lower))
                if min(target_gap, upper - lower) < -2e-10 * scale:
                    raise ArithmeticError("negative primal/dual or target-oracle gap")
                if abs((upper - lower) - gap_identity) > 2e-10 * scale:
                    raise ArithmeticError("primal/dual gap identity failed")
                if upper < best_upper:
                    best_upper, best_b = upper, b.copy()
                if lower > best_lower:
                    best_lower, best_dual = lower, dict(q=q.copy(), p=p.copy())
                gap = best_upper - best_lower
                threshold = tol * max(1., abs(best_upper))
                history.append(dict(outer=step, upper=upper, lower=lower, gap=upper - lower,
                                    best_upper=best_upper, best_lower=best_lower, best_gap=gap,
                                    target_gap=target_gap, stationarity_gap=stationarity_gap,
                                    inner_steps=inner_steps, inner_converged=inner_termination == "gradient_tolerance",
                                    inner_termination=inner_termination,
                                    inner_gradient_max=float(np.max(abs(evaluation["gradient"]), initial=0.))))
                if gap <= threshold:
                    status = "converged"
                    break
                if step == max_outer:
                    break
                if self.lipschitz:
                    p = timed("target_projection", lambda: domain.project(p - logits / self.lipschitz))
                else:
                    p = adversary
        except SolveBudget as error:
            status, failure = "wall_budget", str(error)
        except Exception as error:
            status, failure = "execution_failure", type(error).__name__ + ": " + str(error)
        delta = self.v @ best_b
        drift = float(np.max(abs(self.columns.T @ delta), initial=0.))
        result = dict(status=status, converged=status == "converged", failure=failure,
                      upper=best_upper if math.isfinite(best_upper) else None,
                      lower=best_lower if math.isfinite(best_lower) else None,
                      gap=best_upper - best_lower if math.isfinite(best_upper - best_lower) else None,
                      tolerance=tol, counters=counters, history=history, linear_solves=linear_history,
                      hessian_materialized=False, dense_hessian_bytes_equivalent=(self.z.shape[1]*self.base.shape[1])**2*8,
                      protected_basis_drift=drift, rank_profile=self.rank_profile,
                      factor_seconds=self.factor_seconds, solve_seconds=perf_counter() - started,
                      reverse_autodiff=False, fixed_features=True,
                      numerical_scope="FP64 primal/dual residuals in retained span; not interval bounds")
        self.last_result = result
        self.last_dual = best_dual
        if drift > 1e-9 * max(1., float(np.linalg.norm(delta))):
            raise ArithmeticError("returned update violates protected span")
        if require_convergence and not result["converged"]:
            raise ArithmeticError("robust logit solver did not converge: " + status)
        return delta, result

