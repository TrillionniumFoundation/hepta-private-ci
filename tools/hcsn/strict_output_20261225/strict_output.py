"""Protected minimax edits with an explicit support-output simplex constraint.

The selected SVD span is part of the numerical model. Bounds concern that span,
the supplied target set and FP64 qualification; they are not interval proofs.
"""
from dataclasses import dataclass
import math
from time import perf_counter

import numpy as np
from scipy.optimize import linprog, minimize
from scipy import sparse


class OutputInfeasible(ValueError):
    def __init__(self, reason, report):
        super().__init__(reason)
        self.report = report


def matrix(value, name, shape=None):
    a = np.asarray(value)
    if a.dtype != np.float64 or a.ndim != 2 or not np.isfinite(a).all():
        raise ValueError(name + " must be a finite FP64 matrix")
    if shape is not None and a.shape != shape:
        raise ValueError(name + " shape")
    return a


def simplex_stats(p):
    return dict(minimum=float(p.min()), mass_error=float(np.max(abs(p.sum(1)-1))),
                nonnegative_error=float(max(0., -p.min())))


@dataclass
class InnerResult:
    delta: np.ndarray
    output: np.ndarray
    dual: np.ndarray
    upper: float
    value: float
    gap: float
    iterations: int
    feasible: bool
    converged: bool


class StrictOutput:
    """One fixed support batch and protected parameter subspace.

    Targets passed to solve() are residuals in original class coordinates.
    No query keys, query labels or teacher point targets are inputs here.
    """
    def __init__(self, x, weights, protected_columns=None, lam=.25,
                 feasibility_tol=1e-9, rank_rtol=None):
        x = matrix(x, "features")
        weights = matrix(weights, "weights")
        n, d = x.shape
        if min(n, d) < 1 or weights.shape[0] != d or not 2 <= weights.shape[1] <= 64:
            raise ValueError("nonempty compatible features and 2..64 classes required")
        if not math.isfinite(lam) or lam <= 0:
            raise ValueError("positive finite ridge required")
        if not math.isfinite(feasibility_tol) or not 0 < feasibility_tol <= 1e-6:
            raise ValueError("invalid physical probability tolerance")
        if protected_columns is None:
            protected_columns = np.empty((d, 0), dtype=np.float64)
        columns = matrix(protected_columns, "protected columns")
        if columns.shape[0] != d or columns.shape[1] > d:
            raise ValueError("protected column dimensions")
        if columns.shape[1] and np.max(abs(columns.T @ columns-np.eye(columns.shape[1]))) > 1e-10:
            raise ValueError("protected columns must be orthonormal")
        self.x, self.w0, self.columns = [a.copy() for a in (x, weights, columns)]
        self.lam, self.tol = float(lam), float(feasibility_tol)
        self.n, self.d, self.c = n, d, weights.shape[1]
        self.base = matrix(x @ weights, "base")
        # Work in a null basis; subtracting two nearly equal projectors can
        # incorrectly retain numerical noise when all parameters are frozen.
        null = np.linalg.qr(columns, mode="complete")[0][:, columns.shape[1]:]
        free = matrix(x @ null, "protected feature projection")
        u, singular, vt = np.linalg.svd(free, full_matrices=False)
        if rank_rtol is None:
            rank_rtol = max(free.shape) * np.finfo(np.float64).eps
        if not math.isfinite(rank_rtol) or not 0 < rank_rtol < 1:
            raise ValueError("invalid rank threshold")
        cutoff = rank_rtol * singular[0] if len(singular) else 0.
        keep = singular > cutoff
        self.u, self.s, self.vt = u[:, keep], singular[keep], vt[keep] @ null.T
        self.rank = len(self.s)
        self.rank_profile = dict(rank=self.rank, rows=n, cutoff=float(cutoff),
            rank_rtol=float(rank_rtol), largest_discarded=float(singular[~keep].max(initial=0.)),
            smallest_retained=float(self.s.min()) if self.rank else None,
            scope="Declared retained singular subspace; discarded nonzero directions are excluded")
        scale = np.hypot(self.s, math.sqrt(lam))
        hvalues = (self.s/scale)**2
        self.h = matrix((self.u*hvalues) @ self.u.T, "response kernel")
        self.dual_lipschitz = float(hvalues.max(initial=0.)/2)
        self.gain = matrix((self.vt.T*((self.s/scale)/scale)) @ self.u.T, "ridge gain")
        self.mass_residual = (matrix((1-self.base.sum(1))[:, None], "mass correction"))[:, 0]
        self.last_solve = None
        at = perf_counter()
        self.feasible_delta, self.feasibility = self._phase_one()
        self.feasibility["seconds"] = perf_counter()-at
        self.mass_delta = self._weights(self.mass_residual[:, None]/self.c)
        for value in (self.x, self.w0, self.columns, self.base, self.u, self.s,
                      self.vt, self.h, self.gain, self.mass_residual, self.mass_delta):
            value.setflags(write=False)

    def _weights(self, prediction):
        if not self.rank:
            return np.zeros((self.d, prediction.shape[1]), dtype=np.float64)
        value = self.vt.T @ ((self.u.T @ prediction)/self.s[:, None])
        return matrix(value, "reconstructed update")

    def _validate_update(self, delta):
        matrix(delta, "update", (self.d, self.c))
        output = matrix(self.base+self.x @ delta, "actual updated output")
        stats = simplex_stats(output)
        drift = float(np.max(abs(self.columns.T @ delta), initial=0.))
        stats["protected_basis_drift"] = drift
        valid = max(stats["mass_error"], stats["nonnegative_error"], drift) <= self.tol
        return output, stats, valid

    def _phase_one(self):
        r = self.mass_residual
        residual = r-self.u @ (self.u.T @ r)
        mass_error = float(np.max(abs(residual)))
        report = dict(rank_profile=self.rank_profile, mass_range_error=mass_error,
                      feasibility_tolerance=self.tol, zero_is_feasible=False)
        _, zero_stats, report["zero_is_feasible"] = self._validate_update(
            np.zeros_like(self.w0))
        report["zero_stats"] = zero_stats
        if mass_error > self.tol:
            report["status"] = "infeasible_mass_in_declared_subspace"
            raise OutputInfeasible("normalization correction is outside the retained range", report)
        if self.rank == self.n:
            delta = self._weights(np.full_like(self.base, 1/self.c)-self.base)
            report["method"] = "full_row_rank_uniform_output"
        elif not self.rank:
            delta = np.zeros_like(self.w0)
            report["method"] = "zero_reachable_subspace"
        else:
            # min t: base + U Z >= -t, U Z 1 = r, t>=0.
            reach = sparse.kron(sparse.csr_matrix(self.u), sparse.eye(self.c), format="csr")
            mass = sparse.kron(sparse.csr_matrix(self.u), np.ones((1, self.c)), format="csr")
            inequality = sparse.hstack((-reach, -np.ones((self.n*self.c, 1))), format="csr")
            equality = sparse.hstack((mass, np.zeros((self.n, 1))), format="csr")
            objective = np.zeros(self.rank*self.c+1); objective[-1] = 1.
            lp = linprog(objective, A_ub=inequality, b_ub=self.base.ravel(),
                A_eq=equality, b_eq=r, bounds=[(None, None)]*(len(objective)-1)+[(0., None)],
                method="highs", options={"primal_feasibility_tolerance": 1e-9,
                                          "dual_feasibility_tolerance": 1e-9})
            report.update(method="phase_one_linear_program", lp_status=int(lp.status),
                          lp_message=lp.message)
            if not lp.success:
                raise ArithmeticError("phase-one LP did not resolve feasibility: "+lp.message)
            report["phase_one_slack"] = float(lp.fun)
            report["dual_objective"] = float(lp.ineqlin.marginals @ self.base.ravel()
                                              +lp.eqlin.marginals @ r)
            report["dual_stationarity_error"] = float(np.max(abs(objective
                -inequality.T @ lp.ineqlin.marginals-equality.T @ lp.eqlin.marginals
                -lp.lower.marginals-lp.upper.marginals)))
            if lp.fun > self.tol:
                report["status"] = "infeasible_nonnegative_output_in_declared_subspace"
                raise OutputInfeasible("phase-one minimum probability slack is positive", report)
            delta = self._weights(self.u @ lp.x[:-1].reshape(self.rank, self.c))
        _, stats, valid = self._validate_update(delta)
        report["output_stats"] = stats
        if not valid:
            if not self.rank:
                report["status"] = "infeasible_frozen_output"
                raise OutputInfeasible("frozen outputs violate simplex constraints", report)
            raise ArithmeticError("phase-one output is not numerically feasible")
        report["status"] = "feasible"
        return delta, report

    def energy(self, delta):
        predicted = self.x @ delta
        value = float(np.sum(predicted**2)+self.lam*np.sum(delta**2))
        if not math.isfinite(value):
            raise ArithmeticError("nonfinite regularized update energy")
        return value

    def inner(self, target, dual_start=None, maxiter=2048, tol=1e-11):
        """Constrained fixed-target maximum, with separate dual upper bound."""
        if (not isinstance(maxiter, int) or maxiter < 1
                or not math.isfinite(tol) or not 0 < tol <= 1e-6):
            raise ValueError("invalid inner iteration budget or tolerance")
        target = matrix(target, "target", self.base.shape)
        contrast = target-target.mean(1, keepdims=True)
        delta0 = self.gain @ contrast+self.mass_delta
        y0 = self.x @ delta0
        p0 = self.base+y0
        value0 = float(2*np.sum(target*y0)-self.energy(delta0))
        if not math.isfinite(value0):
            raise ArithmeticError("nonfinite affine inner maximum")
        start = np.zeros_like(target) if dual_start is None else np.maximum(
            matrix(dual_start, "dual start", target.shape), 0.).copy()

        def dual_objective(flat):
            mu = flat.reshape(target.shape)
            centered = mu-mu.mean(1, keepdims=True)
            hmu = self.h @ centered
            value = float(.25*np.sum(centered*hmu)+np.sum(p0*mu))
            gradient = p0+.5*hmu
            if not math.isfinite(value) or not np.isfinite(gradient).all():
                raise ArithmeticError("nonfinite inner dual")
            return value, gradient.ravel()

        solved = minimize(dual_objective, start.ravel(), jac=True, method="L-BFGS-B",
            bounds=[(0., None)]*start.size,
            options={"maxiter":maxiter, "gtol":tol, "ftol":0., "maxls":40, "maxcor":20})
        mu = np.maximum(solved.x.reshape(target.shape), 0.)
        # Function-value line searches can stop while active probability
        # residuals are still 1e-8. Fixed-step projected gradient uses the
        # affine gradient directly and shares the declared iteration budget.
        polishing = 0
        if self.dual_lipschitz:
            for _ in range(max(0, maxiter-int(solved.nit))):
                _, gradient = dual_objective(mu.ravel())
                next_mu = np.maximum(mu-gradient.reshape(mu.shape)/self.dual_lipschitz, 0.)
                stationarity = float(np.max(abs(next_mu-mu))*self.dual_lipschitz)
                residual_tol = min(tol, tol*max(1., abs(value0))/(32*(1+mu.sum())))
                if stationarity <= residual_tol:
                    break
                mu = next_mu
                polishing += 1
        centered = mu-mu.mean(1, keepdims=True)
        delta = delta0+.5*self.gain @ centered
        output, _, feasible = self._validate_update(delta)
        value = float(2*np.sum(target*(output-self.base))-self.energy(delta))
        dual_value = dual_objective(mu.ravel())[0]
        upper = value0+dual_value
        gap = upper-value
        if not all(math.isfinite(v) for v in (value, upper, gap)):
            raise ArithmeticError("nonfinite inner bound")
        threshold = tol*max(1., abs(value0), abs(upper), abs(value))
        converged = feasible and -threshold <= gap <= 8*threshold
        return InnerResult(delta, output, mu, upper, value, gap, int(solved.nit)+polishing,
                           feasible, converged)

    def solve(self, domain, maxiter=512, tol=1e-8, inner_maxiter=2048,
              inner_tol=1e-11, require_convergence=True):
        """Projected outer iteration; final gap includes the inner QP gap.

        No zero fallback is used. A failed solve raises by default. Diagnostic
        return can use only an already verified feasible update and its own gap.
        """
        if not isinstance(maxiter, int) or maxiter < 1 or not math.isfinite(tol) or tol <= 0:
            raise ValueError("positive iteration budget and tolerance required")
        self.last_solve = None
        z = domain.project(np.zeros_like(self.base))
        accelerated, momentum = z.copy(), 1.
        dual = np.zeros_like(z)
        best_delta = self.feasible_delta.copy()
        best_lower, best_upper = -math.inf, math.inf
        upper_target = z.copy()
        inner_steps = 0
        trace = []
        at = perf_counter()
        for step in range(maxiter+1):
            current = self.inner(z, dual, maxiter=inner_maxiter, tol=inner_tol)
            dual = current.dual
            inner_steps += current.iterations
            domain.check(z)
            if current.upper < best_upper:
                best_upper, upper_target = current.upper, z.copy()
            if current.feasible:
                predicted = current.output-self.base
                worst_target = domain.linear(predicted)
                lower = float(2*np.sum(predicted*worst_target)-self.energy(current.delta))
                if lower > best_lower:
                    best_lower, best_delta = lower, current.delta.copy()
            if not math.isfinite(best_lower):
                prediction = self.x @ best_delta
                best_lower = float(2*np.sum(prediction*domain.linear(prediction))-self.energy(best_delta))
            gap = best_upper-best_lower
            threshold = tol*max(1., abs(best_upper), abs(best_lower))
            if gap < -8*threshold:
                raise ArithmeticError("inconsistent robust primal/dual bounds")
            trace.append(dict(step=step, lower=best_lower, upper=best_upper,
                              gap=gap, inner_gap=current.gap,
                              inner_feasible=current.feasible, inner_converged=current.converged))
            if gap <= threshold or step == maxiter:
                break
            # Exact inner oracle gives a 1-Lipschitz gradient for phi/2.
            candidate = self.inner(accelerated, dual, maxiter=inner_maxiter, tol=inner_tol)
            inner_steps += candidate.iterations
            dual = candidate.dual
            previous = z
            z = domain.project(accelerated-(candidate.output-self.base))
            next_momentum = (1+math.sqrt(1+4*momentum*momentum))/2
            accelerated = z+((momentum-1)/next_momentum)*(z-previous)
            momentum = next_momentum
        output, stats, feasible = self._validate_update(best_delta)
        report = dict(converged=gap<=threshold, outer_steps=step, inner_iterations=inner_steps,
            lower=best_lower, upper=best_upper, gap=gap, threshold=threshold,
            solver_seconds=perf_counter()-at, output=stats, trace=trace,
            zero_is_feasible=self.feasibility["zero_is_feasible"],
            negative_worst_value=best_lower<0, fallback=False,
            numerical_qualification="FP64 residual and dual-gap checks; not interval-certified bounds",
            scope="Support-output feasibility and minimax in declared retained singular span")
        self.last_solve = report
        if not feasible:
            raise ArithmeticError("no feasible returned update")
        if require_convergence and not report["converged"]:
            raise ArithmeticError("strict-output minimax iteration budget exhausted")
        return best_delta, upper_target, report
