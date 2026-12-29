"""Research-only cached block ridge extension; no policy or reward adoption."""
from dataclasses import dataclass
import numpy as np
from scipy.linalg import cho_solve, solve_triangular


@dataclass
class Fit:
    lower: np.ndarray
    weight: np.ndarray


def factor_and_fit(gram, cross):
    gram = np.asarray(gram, dtype=np.float64)
    cross = np.asarray(cross, dtype=np.float64)
    if (gram.ndim != 2 or gram.shape[0] != gram.shape[1]
            or cross.ndim != 2 or cross.shape[0] != gram.shape[0]
            or not np.isfinite(gram).all() or not np.isfinite(cross).all()
            or not np.array_equal(gram, gram.T)):
        raise ValueError("finite symmetric square Gram and matching target cross moment required")
    lower = np.linalg.cholesky(gram)
    weight = cho_solve((lower, True), cross, check_finite=True)
    if not np.isfinite(lower).all() or not np.isfinite(weight).all():
        raise FloatingPointError("nonfinite base ridge factor or solution")
    return Fit(lower, weight)


def extend(old, cross_features, new_gram, new_targets):
    """Reuse the old factor. B requires genuinely aligned joint observations.

    Preconditions: old solves the same regularized objective and all inputs
    share a frozen feature/target definition. This function does not establish
    these conditions, data rights, causal utility or native HIA speed.
    """
    lower, weight = old.lower, old.weight
    b, d, e = [np.asarray(x, dtype=np.float64)
               for x in (cross_features, new_gram, new_targets)]
    if (lower.ndim != 2 or lower.shape[0] != lower.shape[1]
            or weight.ndim != 2 or weight.shape[0] != lower.shape[0]
            or b.ndim != 2 or b.shape[0] != lower.shape[0]
            or d.shape != (b.shape[1], b.shape[1])
            or e.shape != (b.shape[1], weight.shape[1])
            or b.shape[1] == 0 or not np.array_equal(d, d.T)
            or not np.array_equal(lower, np.tril(lower))
            or np.any(np.diag(lower) <= 0)
            or any(not np.isfinite(x).all() for x in (lower, weight, b, d, e))):
        raise ValueError("finite compatible block statistics and cached lower factor required")
    projected = solve_triangular(lower, b, lower=True, check_finite=True)
    schur = d-projected.T@projected
    schur = (schur+schur.T)*.5
    new_lower = np.linalg.cholesky(schur)
    residual_target = e-b.T@weight
    new_weight = cho_solve((new_lower, True), residual_target, check_finite=True)
    correction = solve_triangular(lower.T, projected, lower=False, check_finite=True)
    full_weight = np.vstack((weight-correction@new_weight, new_weight))
    n, r = lower.shape[0], b.shape[1]
    full_lower = np.zeros((n+r, n+r), dtype=np.float64)
    full_lower[:n,:n], full_lower[n:,:n], full_lower[n:,n:] = lower, projected.T, new_lower
    gain = float(np.sum(residual_target*new_weight))
    if not np.isfinite(full_weight).all() or not np.isfinite(full_lower).all() or not np.isfinite(gain):
        raise FloatingPointError("nonfinite block ridge solution")
    return Fit(full_lower, full_weight), dict(training_objective_gain=gain,
        schur=schur, residual_target=residual_target,
        measured_heldout_usefulness=False, production_adoption=False)
