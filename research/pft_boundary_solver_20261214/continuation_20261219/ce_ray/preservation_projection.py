"""Structured metric projection onto fixed-parent logit margin inequalities.

This reference uses exact row-projection formulas inside finite-iteration ADMM.
It returns an actually checked feasible incumbent and a matrix-curvature gap;
small ADMM residuals alone are never accepted as feasibility or optimality.
All computations are floating-point diagnostics, not rounding enclosures.
"""

from dataclasses import dataclass
import math

import numpy as np
from scipy.linalg import cho_factor, cho_solve

from ce_ray import NUMERICAL_SEMANTICS, _checked, _integer_vector, _real, _scalar
from curvature_gap import CurvatureGap, constrained_matrix_gap


def _norm(value):
    return float(np.hypot.reduce(np.asarray(value).ravel(), initial=0.0))


@dataclass(frozen=True)
class RowProjection:
    values: np.ndarray
    multipliers: np.ndarray
    stationarity_residual_norm: float
    numerical_semantics: str = NUMERICAL_SEMANTICS


class PreservationRows:
    """K for R @ X in K, with one constraint slot per writable column.

    A writable winner's slot represents its lower bound against the maximum
    immutable logit; it is inactive when all vocabulary columns are writable.
    Other slots represent loser-minus-winner inequalities. If the winner is
    immutable, every slot is an upper bound. Immutable-versus-immutable
    competitors are checked separately at construction time.

    margin is the caller's already justified gamma, e.g. 2*epsilon + tau.
    A zero margin defines weak inequalities, not an unspecified argmax tie rule.
    """

    def __init__(self, parent_logits, classes, margin=0.0):
        logits = _real(parent_logits, 2, "parent_logits")
        self.rows, vocabulary = logits.shape
        self.classes = _integer_vector(classes, "classes")
        self.columns = len(self.classes)
        if vocabulary < 1 or self.columns < 1:
            raise ValueError("positive vocabulary and writable-column counts required")
        if (len(np.unique(self.classes)) != self.columns
                or np.any(self.classes < 0) or np.any(self.classes >= vocabulary)):
            raise ValueError("classes must be distinct vocabulary indices")
        supplied_margin = np.asarray(margin)
        if supplied_margin.ndim == 0:
            scalar_margin = _scalar(margin, "margin")
            if scalar_margin < 0.0:
                raise ValueError("margin must be nonnegative")
            margins = np.full(self.rows, scalar_margin)
        else:
            margins = _real(margin, 1, "margin")
            if margins.shape != (self.rows,):
                raise ValueError("margin must be scalar or one value per row")
        if np.any(margins < 0.0):
            raise ValueError("margin must be nonnegative")
        self.margin = _real(margins, 1, "margin")
        winners = np.argmax(logits, axis=1)
        lookup = np.full(vocabulary, -1, dtype=np.int64)
        lookup[self.classes] = np.arange(self.columns)
        self.winner_columns = lookup[winners]
        outside = np.flatnonzero(lookup < 0)
        winner_logits = logits[np.arange(self.rows), winners]
        with np.errstate(over="raise", invalid="raise"):
            relative = logits[:, self.classes] - winner_logits[:, None]
            bounds = -relative - self.margin[:, None]
            outside_max = np.full(self.rows, -np.inf)
            if len(outside):
                outside_max = logits[:, outside].max(axis=1) - winner_logits
            active = np.ones((self.rows, self.columns), dtype=bool)
            immutable_slacks, immutable_rows = [], []
            for index, winner_column in enumerate(self.winner_columns):
                if winner_column >= 0:
                    if len(outside):
                        bounds[index, winner_column] = -outside_max[index] - self.margin[index]
                    else:
                        active[index, winner_column] = False
                        bounds[index, winner_column] = 0.0
                elif len(outside) > 1:
                    competitors = outside[outside != winners[index]]
                    slack = (winner_logits[index] - logits[index, competitors].max()
                             - self.margin[index])
                    immutable_slacks.append(slack)
                    immutable_rows.append(index)
        if np.any(np.asarray(immutable_slacks) < 0.0):
            raise ValueError("immutable competitors make the requested margins infeasible")
        self.relative_logits = _real(relative, 2, "relative_logits")
        self.bounds = _real(bounds, 2, "bounds")
        self.outside_max = outside_max
        self.active = active
        self.immutable_slacks = _real(immutable_slacks, 1, "immutable_slacks")
        self.immutable_rows = np.asarray(immutable_rows, dtype=np.int64)
        for value in (self.winner_columns, self.outside_max, self.active, self.immutable_rows):
            value.setflags(write=False)

    def _values(self, value, name):
        result = _real(value, 2, name)
        if result.shape != (self.rows, self.columns):
            raise ValueError(f"{name} must have shape {(self.rows, self.columns)}")
        return result

    def slacks(self, values):
        """Return b - A_row(values); inactive slots are exactly zero."""
        values = self._values(values, "values")
        linear = values.copy()
        with np.errstate(over="raise", invalid="raise"):
            for index, winner in enumerate(self.winner_columns):
                if winner >= 0:
                    linear[index] -= values[index, winner]
                    linear[index, winner] = -values[index, winner]
            result = self.bounds - linear
        result[~self.active] = 0.0
        return _checked(result, "constraint slacks")

    def feasible(self, values, tolerance=0.0):
        tolerance = _scalar(tolerance, "tolerance")
        if tolerance < 0.0:
            raise ValueError("tolerance must be nonnegative")
        return bool(np.all(self.slacks(values) >= -tolerance))

    def adjoint(self, multipliers):
        """Apply A_row^T; signed coefficients are allowed for linearity."""
        multipliers = self._values(multipliers, "multipliers")
        if np.any(multipliers[~self.active] != 0.0):
            raise ValueError("inactive constraint multipliers must be zero")
        result = multipliers.copy()
        with np.errstate(over="raise", invalid="raise"):
            for index, winner in enumerate(self.winner_columns):
                if winner >= 0:
                    result[index, winner] = -np.sum(multipliers[index])
        return _checked(result, "row constraint adjoint")

    def project(self, values):
        """Project each row in Euclidean norm, using sorted prefix means.

        Prefix averages use convex combinations rather than overflowing raw
        cumulative sums. Nonnegative multipliers are constructed independently
        of the reported normal; the numerical stationarity mismatch is exposed.
        """
        values = self._values(values, "values")
        projected = np.empty_like(values)
        multipliers = np.zeros_like(values)
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            for index, winner in enumerate(self.winner_columns):
                if winner < 0:
                    projected[index] = np.minimum(values[index], self.bounds[index])
                    multipliers[index] = values[index] - projected[index]
                    continue
                logits = self.relative_logits[index] + values[index]
                losers = np.arange(self.columns) != winner
                shifted = logits[losers] + self.margin[index]
                threshold = float(logits[winner])
                count = 1
                for value in np.sort(shifted)[::-1]:
                    if value <= threshold:
                        break
                    count += 1
                    threshold = ((count - 1.0) / count) * threshold + value / count
                if self.active[index, winner]:
                    threshold = max(threshold, -self.bounds[index, winner])
                clipped = logits.copy()
                if np.any(losers):
                    clipped[losers] = np.minimum(logits[losers], threshold - self.margin[index])
                clipped[winner] = threshold
                projected[index] = clipped - self.relative_logits[index]
                multipliers[index, losers] = np.maximum(shifted - threshold, 0.0)
                if self.active[index, winner]:
                    multipliers[index, winner] = max(
                        0.0, threshold - logits[winner] - multipliers[index, losers].sum())
            normal_residual = values - projected - self.adjoint(multipliers)
        residual_norm = _norm(normal_residual)
        if not math.isfinite(residual_norm):
            raise FloatingPointError("nonfinite row projection residual")
        return RowProjection(_real(projected, 2, "projected"),
                             _real(multipliers, 2, "multipliers"), residual_norm)


@dataclass(frozen=True)
class MetricProjectionResult:
    """Gap and slacks refer to point; ADMM residuals refer to the latest iterate."""

    point: np.ndarray
    multipliers: np.ndarray
    slacks: np.ndarray
    gap: CurvatureGap
    objective: float
    status: str
    iterations: int
    shrink_factor: float
    primal_residual_norm: float
    dual_residual_norm: float
    numerical_converged: bool
    failure_reason: str | None = None
    numerical_semantics: str = NUMERICAL_SEMANTICS

    @property
    def gap_upper_diagnostic(self):
        return self.gap.gap_upper_diagnostic


def _repair(candidate, anchor, features, rows, anchor_slacks, backoff):
    candidate_slacks = rows.slacks(features @ candidate)
    if np.all(candidate_slacks >= 0.0):
        return candidate.copy(), 1.0
    violated = candidate_slacks < 0.0
    positive = anchor_slacks[violated]
    negative = -candidate_slacks[violated]
    scale = np.maximum(positive, negative)
    ratios = (positive / scale) / (positive / scale + negative / scale)
    limit = float(ratios.min())
    # This extra retreat tends to zero as limit tends to one. A fixed 0.99
    # multiplier would prevent convergence to an active-boundary optimum.
    alpha = np.nextafter(limit / (1.0 + backoff * (1.0 - limit)), 0.0)
    for _ in range(64):
        point = (1.0 - alpha) * anchor + alpha * candidate
        if rows.feasible(features @ point):
            return point, float(alpha)
        alpha *= 0.5
    return anchor.copy(), 0.0


def metric_project(target, quadratic_matrix, features, rows, anchor=None,
                   rho=1.0, max_iterations=1000, gap_tolerance=1e-8,
                   strict_margin=0.0, repair_backoff=1.0):
    """Project target in Q metric subject to rows.feasible(features @ X).

    If target is already feasible, no anchor is needed. Otherwise a supplied
    anchor must have positive slack for every variable constraint; fixed
    immutable inequalities may hold with equality. Missing strict interior is
    an explicitly unsupported repair case, not a declaration of infeasibility.

    ADMM factors Q + rho * R.T @ R once and reuses cho_solve for all columns.
    Gap checks use the existing matrix-curvature helper at the returned
    incumbent, with rho-scaled nonnegative row multipliers and actual slacks.
    The helper currently factors Q again for each diagnostic evaluation.
    The feasible incumbent may predate the latest raw ADMM iterate; reported
    primal/dual ADMM residuals are distinct from the incumbent's actual gap.
    """
    if not isinstance(rows, PreservationRows):
        raise TypeError("rows must be PreservationRows")
    target = _real(target, 2, "target")
    features = _real(features, 2, "features")
    d, c = target.shape
    if d < 1 or c != rows.columns or features.shape != (rows.rows, d):
        raise ValueError("target, features and preservation rows have incompatible dimensions")
    supplied_q = np.asarray(quadratic_matrix)
    if (supplied_q.shape != (d, d) or not np.array_equal(supplied_q, supplied_q.T)):
        raise ValueError("quadratic_matrix must be exactly symmetric as supplied")
    q = _real(quadratic_matrix, 2, "quadratic_matrix")
    if not np.array_equal(q, q.T):
        raise ValueError("quadratic_matrix must be exactly symmetric")
    try:
        q_factor = cho_factor(q, lower=True, check_finite=True)
    except np.linalg.LinAlgError as exc:
        raise ValueError("quadratic_matrix must be positive definite") from exc
    q_root = np.tril(q_factor[0])
    rho = _scalar(rho, "rho")
    gap_tolerance = _scalar(gap_tolerance, "gap_tolerance")
    strict_margin = _scalar(strict_margin, "strict_margin")
    repair_backoff = _scalar(repair_backoff, "repair_backoff")
    if rho <= 0.0 or gap_tolerance < 0.0 or strict_margin < 0.0 or repair_backoff <= 0.0:
        raise ValueError("positive rho/backoff and nonnegative tolerances required")
    if (isinstance(max_iterations, (bool, np.bool_))
            or not isinstance(max_iterations, (int, np.integer)) or max_iterations < 0):
        raise ValueError("max_iterations must be a nonnegative integer")

    def objective(point):
        whitened = q_root.T @ (point - target)
        value = 0.5 * float(np.sum(whitened * whitened))
        if not math.isfinite(value):
            raise FloatingPointError("nonfinite projection objective")
        return value

    def evaluate(point, multipliers):
        slacks = rows.slacks(features @ point)
        if np.any(slacks < 0.0) or np.any(multipliers < 0.0):
            raise ValueError("projection gap requires feasible point and nonnegative dual")
        value = objective(point)
        gap = constrained_matrix_gap(
            q @ (point - target), q,
            multipliers=multipliers[rows.active],
            constraint_slacks=slacks[rows.active],
            constraint_adjoint=features.T @ rows.adjoint(multipliers),
            primal_value=value)
        return value, slacks, gap

    def result(point, multipliers, value, slacks, gap, status, iterations,
               shrink, primal, dual, reason=None):
        return MetricProjectionResult(
            _real(point, 2, "point"), _real(multipliers, 2, "multipliers"),
            _real(slacks, 2, "slacks"), gap, value, status, iterations, shrink,
            primal, dual, status in ("target_feasible", "gap_tolerance"), reason)

    with np.errstate(over="raise", invalid="raise", divide="raise"):
        zero_dual = np.zeros((rows.rows, c))
        if rows.feasible(features @ target):
            value, slacks, gap = evaluate(target, zero_dual)
            return result(target, zero_dual, value, slacks, gap,
                          "target_feasible", 0, 1.0, 0.0, 0.0)
        if anchor is None:
            raise ValueError("infeasible target requires a strict feasible anchor")
        anchor = _real(anchor, 2, "anchor")
        if anchor.shape != target.shape:
            raise ValueError("anchor and target shapes differ")
        anchor_image = features @ anchor
        anchor_slacks = rows.slacks(anchor_image)
        if np.any(anchor_slacks[rows.active] <= strict_margin):
            raise ValueError("anchor must be strict for every variable constraint")
        incumbent = anchor.copy()
        multipliers = zero_dual
        value, slacks, gap = evaluate(incumbent, multipliers)
        shrink, primal_residual, dual_residual = 0.0, 0.0, 0.0
        if gap.gap_upper_diagnostic <= gap_tolerance:
            return result(incumbent, multipliers, value, slacks, gap,
                          "gap_tolerance", 0, shrink, primal_residual, dual_residual)
        if max_iterations == 0:
            return result(incumbent, multipliers, value, slacks, gap,
                          "iteration_limit", 0, shrink, primal_residual, dual_residual)
        try:
            gram = _checked(features.T @ features, "feature Gram")
            # Canonicalize the computed symmetric product, never the supplied Q.
            gram = 0.5 * gram + 0.5 * gram.T
            system = _checked(q + rho * gram, "ADMM system")
            factor = cho_factor(system, lower=True, check_finite=True)
            q_target = _checked(q @ target, "Q times target")
        except (FloatingPointError, np.linalg.LinAlgError) as exc:
            return result(incumbent, multipliers, value, slacks, gap,
                          "numerical_failure", 0, shrink,
                          primal_residual, dual_residual, str(exc))
        projected_image = anchor_image.copy()
        scaled_dual = np.zeros_like(projected_image)
        for iteration in range(1, max_iterations + 1):
            try:
                rhs = _checked(q_target + rho * features.T @
                               (projected_image - scaled_dual), "ADMM right-hand side")
                raw = _checked(cho_solve(factor, rhs, check_finite=True), "ADMM iterate")
                raw_image = _checked(features @ raw, "ADMM image")
                previous_image = projected_image
                row_projection = rows.project(raw_image + scaled_dual)
                projected_image = row_projection.values
                scaled_dual = raw_image + scaled_dual - projected_image
                next_multipliers = rho * row_projection.multipliers
                primal = _norm(raw_image - projected_image)
                dual = rho * _norm(features.T @ (projected_image - previous_image))
                if not math.isfinite(primal) or not math.isfinite(dual):
                    raise FloatingPointError("nonfinite ADMM residual")
                safe, next_shrink = _repair(raw, anchor, features, rows,
                                            anchor_slacks, repair_backoff)
                if objective(safe) < value:
                    next_point, next_point_shrink = safe, next_shrink
                else:
                    next_point, next_point_shrink = incumbent, shrink
                next_value, next_slacks, next_gap = evaluate(next_point, next_multipliers)
                incumbent, multipliers = next_point, next_multipliers
                value, slacks, gap = next_value, next_slacks, next_gap
                shrink, primal_residual, dual_residual = next_point_shrink, primal, dual
            except (FloatingPointError, np.linalg.LinAlgError) as exc:
                return result(incumbent, multipliers, value, slacks, gap,
                              "numerical_failure", iteration, shrink,
                              primal_residual, dual_residual, str(exc))
            if gap.gap_upper_diagnostic <= gap_tolerance:
                return result(incumbent, multipliers, value, slacks, gap,
                              "gap_tolerance", iteration, shrink,
                              primal_residual, dual_residual)
        return result(incumbent, multipliers, value, slacks, gap,
                      "iteration_limit", max_iterations, shrink,
                      primal_residual, dual_residual)
