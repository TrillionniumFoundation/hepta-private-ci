"""Append heat numerators to a fixed denominator; finite-anchor logit edits.

Float64 reference only; this module does not implement interval arithmetic.
"""
from dataclasses import dataclass
import numpy as np


def _matrix(value, name):
    result = np.asarray(value, dtype=np.float64)
    if result.ndim != 2 or not np.isfinite(result).all():
        raise ValueError(name + " must be a finite matrix")
    return result


def gaussian(x, centers, width):
    x, centers = _matrix(x, "x"), _matrix(centers, "centers")
    if x.shape[1] != centers.shape[1] or not np.isfinite(width) or width <= 0:
        raise ValueError("incompatible dimensions or Gaussian variance")
    output = np.empty((len(x), len(centers)), dtype=np.float64)
    for start in range(0, len(x), 128):
        difference = x[start:start + 128, None, :] - centers[None, :, :]
        output[start:start + 128] = np.exp(-np.einsum("nkd,nkd->nk", difference, difference) / (2 * width))
    return output


def denominator(x, base_centers, width):
    result = gaussian(x, base_centers, width).sum(axis=1)
    if not len(base_centers) or np.any(result <= 1e-250) or not np.isfinite(result).all():
        raise ValueError("reference denominator outside the numerical profile")
    return result


def base_logits(x, centers, coefficients, width):
    coefficients = _matrix(coefficients, "coefficients")
    kernel = gaussian(x, centers, width)
    if len(coefficients) != len(centers):
        raise ValueError("base coefficient shape")
    sums = kernel.sum(axis=1)
    if np.any(sums <= 1e-250):
        raise ValueError("reference denominator outside the numerical profile")
    return (kernel / sums[:, None]) @ coefficients


def margin_projection(logits, target, margin):
    """Euclidean projection onto z[target] - z[j] >= margin for all rivals.

    Sort and pool active rival levels; no iterative model optimizer is used.
    """
    logits = np.asarray(logits, dtype=np.float64)
    if logits.ndim != 1 or len(logits) < 2 or not np.isfinite(logits).all():
        raise ValueError("finite logits of at least two classes required")
    if isinstance(target, (bool, np.bool_)) or not isinstance(target, (int, np.integer)) or not 0 <= target < len(logits):
        raise ValueError("target index")
    if not np.isfinite(margin) or margin <= 0:
        raise ValueError("positive finite margin required")
    levels = np.sort(np.delete(logits, target) + margin)[::-1]
    level, total, active = float(logits[target]), float(logits[target]), 0
    for rival in levels:
        if rival <= level:
            break
        total += float(rival)
        active += 1
        level = total / (active + 1)
    result = np.minimum(logits, level - margin)
    result[target] = level
    return result


def _conditioned_solve(matrix, rhs, max_condition):
    matrix = (matrix + matrix.T) * 0.5
    eigenvalues = np.linalg.eigvalsh(matrix)
    if not len(eigenvalues) or eigenvalues[0] <= 0:
        raise ValueError("nonpositive interpolation matrix")
    condition = float(eigenvalues[-1] / eigenvalues[0])
    if not np.isfinite(condition) or condition > max_condition:
        raise ValueError("ill-conditioned interpolation matrix")
    factor = np.linalg.cholesky(matrix)
    solution = np.linalg.solve(factor.T, np.linalg.solve(factor, rhs))
    residual = matrix @ solution - rhs
    return solution, {"condition_2": condition, "min_eigenvalue": float(eigenvalues[0]),
                      "max_abs_solve_residual": float(np.max(np.abs(residual), initial=0.0))}


@dataclass(frozen=True)
class HeatEdit:
    base_centers: np.ndarray
    numerator_centers: np.ndarray
    numerator_coefficients: np.ndarray
    width: float
    diagnostics: dict

    def evaluate(self, x):
        return ((gaussian(x, self.numerator_centers, self.width) @ self.numerator_coefficients)
                / denominator(x, self.base_centers, self.width)[:, None])


def solve_edit(base_centers, protected, edits, desired_logit_changes, width=2.0, max_condition=1e10):
    base_centers = _matrix(base_centers, "base_centers")
    protected, edits = _matrix(protected, "protected"), _matrix(edits, "edits")
    change = _matrix(desired_logit_changes, "desired changes")
    if len(edits) == 0 or len(change) != len(edits) or change.shape[1] < 2:
        raise ValueError("nonempty, class-aligned edit rows required")
    if protected.shape[1] != edits.shape[1] or edits.shape[1] != base_centers.shape[1]:
        raise ValueError("input dimensions")
    if not np.isfinite(max_condition) or max_condition < 1:
        raise ValueError("condition limit")
    centers = np.concatenate([protected, edits])
    if len(np.unique(centers, axis=0)) != len(centers):
        raise ValueError("duplicate or overlapping anchor coordinates")
    kee = gaussian(edits, edits, width)
    diagnostics = {"protected_anchors": len(protected), "edit_anchors": len(edits)}
    if len(protected):
        kpp = gaussian(protected, protected, width)
        kpe = gaussian(protected, edits, width)
        projection, diagnostics["protected_solve"] = _conditioned_solve(kpp, kpe, max_condition)
        schur = kee - kpe.T @ projection
    else:
        projection = np.empty((0, len(edits)))
        schur = kee
    rhs = denominator(edits, base_centers, width)[:, None] * change
    edit_coefficients, diagnostics["schur_solve"] = _conditioned_solve(schur, rhs, max_condition)
    coefficients = np.concatenate([-projection @ edit_coefficients, edit_coefficients])
    diagnostics["numerator_rkhs_norm_squared"] = float(np.sum(rhs * edit_coefficients))
    diagnostics["numerator_scalars"] = int(coefficients.size)
    diagnostics["center_scalars"] = int(centers.size)
    result = HeatEdit(base_centers.copy(), centers.copy(), coefficients, float(width), diagnostics)
    diagnostics["max_abs_protected_logit_change"] = float(np.max(np.abs(result.evaluate(protected)), initial=0.0))
    diagnostics["max_abs_edit_logit_residual"] = float(np.max(np.abs(result.evaluate(edits) - change), initial=0.0))
    return result
