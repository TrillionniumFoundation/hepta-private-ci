"""Independent NumPy implementation of paired projection editing.

The soft objective follows WSP4VLA arXiv:2612.41035v1, equations 1--3.
The hard nullspace and trust-radius variants are explicit research extensions.
This file contains no upstream code and does not import a model or train one.
"""
from dataclasses import dataclass
import math

import numpy as np


@dataclass(frozen=True)
class Solution:
    delta: np.ndarray
    objective: float
    fit_error: float
    protected_error: float
    ridge_cost: float
    multiplier: float | None
    edit_norm: float
    normal_residual: float | None
    feasible_nullity: int


def _matrix(value, name):
    out = np.asarray(value, dtype=np.float64)
    if out.ndim != 2 or not out.size or not np.isfinite(out).all():
        raise ValueError(name + " requires a nonempty finite matrix")
    return out


def _inputs(weight, changed, clean, protected, copies, ridge, protection):
    w, x, y, k = [_matrix(v, n) for v, n in
                  [(weight, "weight"), (changed, "changed"),
                   (clean, "clean"), (protected, "protected")]]
    if x.shape != y.shape or x.shape[1] != w.shape[1] or k.shape[1] != w.shape[1]:
        raise ValueError("paired features and projection dimensions must agree")
    if type(copies) is not int or copies < 1 or x.shape[0] % copies:
        raise ValueError("copies must divide the paired row count")
    if not math.isfinite(ridge) or ridge <= 0:
        raise ValueError("positive finite ridge required")
    if not math.isfinite(protection) or protection < 0:
        raise ValueError("nonnegative finite protection required")
    return w, x, y, k, (y - x) @ w.T


def _solve_spd(a, b):
    factor = np.linalg.cholesky(a)
    return np.linalg.solve(factor.T, np.linalg.solve(factor, b))


def _radius_solution(a, b, radius):
    if radius is None:
        return _solve_spd(a, b), 0.0
    if not math.isfinite(radius) or radius < 0:
        raise ValueError("radius must be nonnegative finite")
    if radius == 0:
        # The zero ball has no interior; a finite scalar KKT multiplier need
        # not exist. Report that boundary explicitly instead of a false zero.
        return np.zeros_like(b), None
    z = _solve_spd(a, b)
    if np.linalg.norm(z) <= radius:
        return z, 0.0
    # Spectral form makes ||(A+eta I)^-1 B|| strictly decreasing unless B=0.
    values, vectors = np.linalg.eigh(a)
    if values[0] <= 0:
        raise ArithmeticError("positive-definite metric required")
    projected = vectors.T @ b
    def at(eta):
        return projected / (values[:, None] + eta)
    low, high = 0.0, max(1.0, float(np.linalg.norm(b)) / radius)
    while np.linalg.norm(at(high)) > radius:
        high *= 2.0
        if not math.isfinite(high):
            raise ArithmeticError("radius multiplier overflow")
    for _ in range(96):
        mid = (low + high) / 2.0
        if np.linalg.norm(at(mid)) > radius:
            low = mid
        else:
            high = mid
    return vectors @ at(high), high


def fit_projection(weight, changed, clean, protected, *, copies=1,
                   ridge=1.0, protection=2.0, hard_protection=False,
                   radius=None, nullspace_rtol=1e-12):
    """Return an additive [output,input] update without mutating inputs.

    Soft: ||X D^T-R||_F^2/q + alpha||K D^T||_F^2 + lambda||D||_F^2.
    Hard: enforce K D^T=0 numerically and omit the soft penalty.
    Radius is an absolute Frobenius budget, never a learned or implicit price.
    Hard protection applies to supplied linear features, not future rollouts.
    """
    w, x, y, k, residual = _inputs(weight, changed, clean, protected,
                                  copies, ridge, protection)
    if radius is not None and (not math.isfinite(radius) or radius < 0):
        raise ValueError("radius must be nonnegative finite")
    if not math.isfinite(nullspace_rtol) or not 0 < nullspace_rtol < 1:
        raise ValueError("bounded nullspace tolerance required")
    if hard_protection:
        _, singular, vh = np.linalg.svd(k, full_matrices=True)
        rank = int(np.count_nonzero(singular > nullspace_rtol * singular[0]))
        basis = vh[rank:].T
        alpha = 0.0
    else:
        basis = np.eye(w.shape[1])
        alpha = protection
    xd = x @ basis
    kd = k @ basis
    a = xd.T @ xd / copies + alpha * kd.T @ kd + ridge * np.eye(basis.shape[1])
    b = xd.T @ residual / copies
    if basis.shape[1]:
        z, multiplier = _radius_solution(a, b, radius)
        nr = (float(np.linalg.norm(a @ z + multiplier * z - b))
              if multiplier is not None else None)
    else:
        z, multiplier, nr = np.empty((0, w.shape[0])), 0.0, 0.0
    update = basis @ z
    fit_error = float(np.linalg.norm(x @ update - residual) ** 2 / copies)
    protected_error = float(np.linalg.norm(k @ update) ** 2)
    ridge_cost = float(ridge * np.linalg.norm(update) ** 2)
    objective = fit_error + alpha * protected_error + ridge_cost
    if not np.isfinite(update).all():
        raise ArithmeticError("nonfinite update")
    return Solution(update.T.copy(), objective, fit_error, protected_error,
                    ridge_cost, multiplier, float(np.linalg.norm(update)),
                    nr, basis.shape[1])
