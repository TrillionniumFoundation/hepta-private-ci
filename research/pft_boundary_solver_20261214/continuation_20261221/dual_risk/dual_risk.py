"""Fixed affine endpoint, independent energy and hard quadratic risk.

All reported bounds are float64 diagnostics, not interval enclosures.
"""
from dataclasses import dataclass
import math
import numpy as np


def _array(value, name):
    raw = np.asarray(value)
    if raw.ndim != 2 or raw.dtype.kind not in "biuf":
        raise ValueError(name + " must be a real numeric matrix")
    with np.errstate(over="ignore", invalid="ignore"):
        out = raw.astype(np.float64, copy=True)
    if not np.all(np.isfinite(out)):
        raise ValueError(name + " must contain finite float64 values")
    return out


def _norm(value):
    if value.size == 0:
        return 0.0
    scale = float(np.max(np.abs(value)))
    if scale == 0.0:
        return 0.0
    result = scale * math.sqrt(float(np.sum((value / scale) ** 2)))
    if not math.isfinite(result):
        raise ValueError("norm overflow")
    return result


def _relative(numerator, denominator):
    if not math.isfinite(denominator):
        raise ValueError("residual scale overflow")
    return numerator / denominator if denominator else (0.0 if not numerator else math.inf)


def _rank(singular, shape, name):
    if not len(singular) or singular[0] == 0.0:
        return 0
    low = np.finfo(float).eps * max(1, *shape) * singular[0]
    high = 64.0 * low
    if np.any((singular > low) & (singular <= high)):
        raise ValueError(name + " has ambiguous numerical rank")
    return int(np.sum(singular > high))


@dataclass
class Solution:
    update: object
    diagnostics: dict


class DualRiskProblem:
    """One whitening and one risk-factor SVD; no metric jitter."""

    def __init__(self, endpoint, target, metric, risk_factor):
        self.A = _array(endpoint, "endpoint")
        self.B = _array(target, "target")
        self.Q0 = _array(metric, "metric")
        self.F = _array(risk_factor, "risk_factor")
        m, d = self.A.shape
        if (d < 1 or self.B.shape[0] != m or self.B.shape[1] < 1
                or self.Q0.shape != (d, d) or self.F.shape[1] != d):
            raise ValueError("incompatible parameter/output dimensions")
        self._tol = 512.0 * np.finfo(float).eps * max(1, m, d, self.F.shape[0])
        symmetry = _relative(_norm(self.Q0 - self.Q0.T), _norm(self.Q0))
        if symmetry > self._tol:
            raise ValueError("metric must be symmetric")
        self.Q0 = self.Q0 * 0.5 + self.Q0.T * 0.5
        try:
            chol = np.linalg.cholesky(self.Q0)
        except np.linalg.LinAlgError as exc:
            raise ValueError("metric must be positive definite; no jitter is added") from exc
        white_a = np.linalg.solve(chol, self.A.T).T
        left, sv, right = np.linalg.svd(white_a, full_matrices=True)
        self.endpoint_rank = _rank(sv, white_a.shape, "whitened endpoint")
        r = self.endpoint_rank
        z0 = right[:r].T @ ((left[:, :r].T @ self.B) / sv[:r, None])
        self.U0 = np.linalg.solve(chol.T, z0)
        self._V = np.linalg.solve(chol.T, right[r:].T)
        self._a_norm, self._b_norm = _norm(self.A), _norm(self.B)
        if self._endpoint_residual(self.U0) > self._tol:
            raise ValueError("endpoint equalities are numerically inconsistent")
        self._D, self._M = self.F @ self.U0, self.F @ self._V
        sl, ss, sr = np.linalg.svd(self._M, full_matrices=False)
        self.risk_rank = _rank(ss, self._M.shape, "risk on endpoint nullspace")
        r = self.risk_rank
        self._sigma, self._T = ss[:r], sr[:r].T
        self._J = sl[:, :r].T @ self._D
        self._z_floor = -self._T @ (self._J / self._sigma[:, None])
        self.Ufloor = self.U0 + self._V @ self._z_floor
        self.C = self.F.T @ self.F
        for item in (self.U0, self._V, self._D, self._M, self.Ufloor, self.C):
            if not np.all(np.isfinite(item)):
                raise ValueError("nonfinite factorization or original-coordinate result")
        self.risk0, self.risk_floor = self.risk(self.U0), self.risk(self.Ufloor)
        self._floor_projection_risk = 0.5 * _norm(self._D - sl[:, :r] @ self._J) ** 2

    def _update(self, update):
        u = _array(update, "update")
        if u.shape != self.U0.shape:
            raise ValueError("update shape mismatch")
        return u

    def energy(self, update):
        u = self._update(update)
        value = 0.5 * float(np.sum(u * (self.Q0 @ u)))
        if not math.isfinite(value):
            raise ValueError("energy overflow")
        return value

    def risk(self, update):
        norm = _norm(self.F @ self._update(update))
        value = (0.5 * norm) * norm
        if not math.isfinite(value):
            raise ValueError("risk overflow")
        return value

    def _endpoint_residual(self, u):
        return _relative(_norm(self.A @ u - self.B), self._a_norm * _norm(u) + self._b_norm)

    def at_multiplier(self, eta):
        if isinstance(eta, complex) or not np.isscalar(eta):
            raise ValueError("eta must be a finite nonnegative scalar")
        eta = float(eta)
        if not math.isfinite(eta) or eta < 0:
            raise ValueError("eta must be a finite nonnegative scalar")
        if eta == 0.0:
            return self.U0.copy()
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            coeff = (self._sigma / (1.0 / eta + self._sigma ** 2) if eta >= 1.0
                     else eta * self._sigma / (1.0 + eta * self._sigma ** 2))
            update = self.U0 - self._V @ self._T @ (coeff[:, None] * self._J)
        if not np.all(np.isfinite(update)):
            raise ValueError("nonfinite multiplier update")
        return update

    def _finish(self, u, budget, eta, status):
        energy, risk = self.energy(u), self.risk(u)
        residual = self._endpoint_residual(u)
        diagnostics = dict(status=status, accepted=False, energy=energy, risk=risk,
                           budget=budget, risk0=self.risk0, risk_floor=self.risk_floor,
                           endpoint_relative_residual=residual,
                           endpoint_rank=self.endpoint_rank, risk_rank=self.risk_rank,
                           risk_multiplier=eta, dual_lower_bound=None, dual_gap=None,
                           numeric_scope="float64 diagnostic, not interval enclosure")
        feasible = residual <= self._tol and risk <= budget
        if eta is None:
            actual = self.F @ u
            normal = self._M.T @ actual
            scale = _norm(self._M) * (_norm(actual) + _norm(self._D))
            optimality = _relative(_norm(normal), scale)
            diagnostics.update(floor_normal_relative_residual=optimality,
                               optimality_basis="risk-factor least squares and minimum Q0 energy")
            accepted = feasible and optimality <= self._tol
        else:
            with np.errstate(over="ignore", invalid="ignore"):
                q_eta = self.Q0 + eta * self.C
            if not np.all(np.isfinite(q_eta)):
                diagnostics["status"] = "dual_metric_overflow"
                return Solution(None, diagnostics)
            lam = np.linalg.lstsq(self.A.T, -(q_eta @ u), rcond=None)[0]
            gradient = q_eta @ u + self.A.T @ lam
            chol = np.linalg.cholesky(q_eta)
            scaled_gradient = np.linalg.solve(chol, gradient)
            residual_square = 0.5 * _norm(scaled_gradient) ** 2
            equality_term = float(np.sum(lam * (self.A @ u - self.B)))
            lower = energy + eta * (risk - budget) + equality_term - residual_square
            gap = energy - lower
            gscale = _norm(q_eta) * _norm(u) + self._a_norm * _norm(lam)
            grelative = _relative(_norm(gradient), gscale)
            diagnostics.update(dual_lower_bound=lower, dual_gap=gap,
                               stationarity_relative_residual=grelative,
                               equality_multiplier_norm=_norm(lam),
                               equality_multiplier_term=equality_term,
                               complementarity=eta * (budget - risk),
                               dual_residual_half_squared=residual_square)
            gap_tol = max(1e-9, 64 * self._tol) * (1.0 + abs(energy))
            accepted = (feasible and all(map(math.isfinite, (lower, gap, grelative)))
                        and grelative <= 64 * self._tol and -gap_tol <= gap <= gap_tol)
        diagnostics["accepted"] = bool(accepted)
        if not accepted:
            diagnostics["status"] = "original_coordinate_check_rejected"
        return Solution(u.copy() if accepted else None, diagnostics)

    def solve(self, budget):
        if isinstance(budget, complex) or not np.isscalar(budget):
            raise ValueError("budget must be finite")
        budget = float(budget)
        if not math.isfinite(budget):
            raise ValueError("budget must be finite")
        if budget < self.risk_floor:
            return Solution(None, dict(accepted=False, status="below_computed_risk_floor",
                                       budget=budget, risk_floor=self.risk_floor,
                                       numeric_scope="float64 diagnostic, not exact infeasibility"))
        if budget >= self.risk0:
            return self._finish(self.U0, budget, 0.0, "unconstrained_energy_solution")
        if budget == self.risk_floor:
            return self._finish(self.Ufloor, budget, None, "minimum_risk_boundary")
        low, high = 0.0, 1.0
        for _ in range(1024):
            if self.risk(self.at_multiplier(high)) <= budget:
                break
            if high > np.finfo(float).max / 2.0:
                return Solution(None, dict(accepted=False, status="finite_multiplier_bracket_unresolved"))
            high *= 2.0
        else:
            return Solution(None, dict(accepted=False, status="finite_multiplier_bracket_unresolved"))
        for _ in range(120):
            mid = low + (high - low) * 0.5
            if mid == low or mid == high:
                break
            if self.risk(self.at_multiplier(mid)) <= budget:
                high = mid
            else:
                low = mid
        return self._finish(self.at_multiplier(high), budget, high, "active_risk_budget")
