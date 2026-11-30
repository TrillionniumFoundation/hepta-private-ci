"""Equation-3 mechanism reimplementation, not a replication of LLM benchmarks."""
import numpy as np


def protected_direction(covariance, contrast, keep):
    """Solve SPD Fisher quadratic with explicit linear preservation constraints."""
    a, v, k = (np.asarray(x, dtype=np.float64) for x in (covariance, contrast, keep))
    n = len(v)
    if (a.shape != (n, n) or k.ndim != 2 or k.shape[0] != n
            or not 1 <= n <= 49 or k.shape[1] > n
            or not all(np.isfinite(x).all() for x in (a, v, k))
            or not np.array_equal(a, a.T)):
        raise ValueError("finite symmetric bounded Fisher problem required")
    np.linalg.cholesky(a)
    unconstrained = np.linalg.solve(a, v)
    if not k.shape[1]:
        return unconstrained
    inverse_keep = np.linalg.solve(a, k)
    gram = k.T @ inverse_keep
    np.linalg.cholesky(gram)
    return unconstrained - inverse_keep @ np.linalg.solve(gram, k.T @ unconstrained)
