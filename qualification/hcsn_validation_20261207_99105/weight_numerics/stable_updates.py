"""Numerically guarded frozen-feature edits and square-root ridge updates.

This new reference leaves previously sealed experiments unchanged. It is not
a full-model training algorithm. Numerical rank truncation is not exact rank.
"""
from dataclasses import dataclass

import numpy as np


class EditRefused(ValueError):
    """The proposed edit fails its numerical or caller-specified constraints."""


def matrix(value, name):
    result = np.asarray(value, dtype=np.float64)
    if result.ndim != 2 or not np.isfinite(result).all():
        raise ValueError(name + ' must be a finite matrix')
    return result


@dataclass(frozen=True)
class ProtectedEdit:
    status: str
    delta: np.ndarray
    candidate_weight: np.ndarray
    target_residual: float
    protected_residual: float
    algebraic_protected_residual: float
    protected_numerical_rank: int
    available_numerical_rank: int
    projected_singular_values: tuple
    projected_cutoff: float
    smallest_resolved_singular_value: float | None
    resolved_condition_number: float | None
    update_frobenius_norm: float
    stored_update_frobenius_norm: float


def strict_edit(weight, keys, targets, protected, *, rank_rtol=1e-12,
                rank_atol=1e-14, target_rtol=1e-10, target_atol=1e-12,
                preserve_rtol=1e-10, preserve_atol=1e-12,
                max_update_norm=None):
    """Minimum-norm update in a retained numerical null subspace.

    A target already inside its stated tolerance returns an explicitly marked
    approximate no-op. An unresolved direction is refused, not asserted to be
    mathematically impossible. The caller can bound the Frobenius update norm.
    Acceptance is based on the rounded FP64 candidate, which callers should
    install directly; algebraic delta checks alone do not verify stored weights.
    """
    w, k, v, k0 = (matrix(a, n) for a, n in zip(
        (weight, keys, targets, protected), ('weight', 'keys', 'targets', 'protected')))
    m, d = w.shape
    if min(m, d, k.shape[1]) < 1 or k.shape[0] != d or k0.shape[0] != d or v.shape != (m, k.shape[1]):
        raise ValueError('inconsistent or empty dimensions')
    tolerances = (rank_rtol, rank_atol, target_rtol, target_atol, preserve_rtol, preserve_atol)
    if not all(np.isfinite(t) and t >= 0 for t in tolerances) or rank_rtol == 0:
        raise ValueError('tolerances must be finite and nonnegative, with rank_rtol positive')
    if max_update_norm is not None and (not np.isfinite(max_update_norm) or max_update_norm < 0):
        raise ValueError('max_update_norm must be finite and nonnegative')
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        old = w@k
        residual = v-old
        target_tolerance = target_atol+target_rtol*max(1., np.linalg.norm(v))
        old_protected = w@k0
        preserve_tolerance = preserve_atol+preserve_rtol*max(1., np.linalg.norm(old_protected))
        u, s, _ = np.linalg.svd(k0, full_matrices=k0.shape[1] < d)
        protected_cutoff = rank_atol+rank_rtol*(s[0] if len(s) else 0.)
        protected_rank = int(np.count_nonzero(s > protected_cutoff))
        basis = u[:, protected_rank:]
        projected = basis.T@k
        up, sp, vp = np.linalg.svd(projected, full_matrices=False)
        cutoff = rank_atol+rank_rtol*np.linalg.norm(k, ord=2)
        retained = sp > cutoff
        available = int(retained.sum())
        if np.linalg.norm(residual) <= target_tolerance:
            delta = np.zeros_like(w)
            status = 'exact_no_op' if np.array_equal(old, v) else 'approximate_no_op'
        else:
            if not available:
                raise EditRefused('target is unresolved in the retained numerical subspace')
            coordinates = residual@vp[retained].T
            remainder = residual-coordinates@vp[retained]
            if np.linalg.norm(remainder) > target_tolerance:
                raise EditRefused('target is inconsistent or unresolved in the retained numerical subspace')
            delta = (coordinates/sp[retained])@up[:, retained].T@basis.T
            status = 'resolved_edit'
        candidate = w+delta
        update_norm = float(np.linalg.norm(delta))
        stored_update_norm = float(np.linalg.norm(candidate-w))
        target_error = float(np.linalg.norm(candidate@k-v))
        protected_error = float(np.linalg.norm(candidate@k0-old_protected))
        algebraic_protected_error = float(np.linalg.norm(delta@k0))
        if not (np.isfinite(candidate).all() and all(np.isfinite(x) for x in
                (update_norm, stored_update_norm, target_error, protected_error,
                 algebraic_protected_error))):
            raise EditRefused('nonfinite candidate or residual')
        if max_update_norm is not None and max(update_norm, stored_update_norm) > max_update_norm:
            raise EditRefused('resolved or stored update exceeds the caller norm budget')
        if target_error > target_tolerance or protected_error > preserve_tolerance:
            raise EditRefused('candidate fails actual target or preservation residual')
    return ProtectedEdit(status, delta, candidate, target_error, protected_error,
                         algebraic_protected_error, protected_rank,
                         available, tuple(float(x) for x in sp), float(cutoff),
                         float(sp[retained][-1]) if available else None,
                         float(sp[retained][0]/sp[retained][-1]) if available else None,
                         update_norm, stored_update_norm)


@dataclass
class SquareRootRidge:
    """Givens information-factor updates for a frozen-feature ridge readout.

    R.T R = ridge I + sum x x.T and R.T Z = sum x y.T.
    Row assimilation costs O(d² + d m); extracting W costs O(d² m).
    All rows of one call are committed together after finite readout validation.
    """
    r: np.ndarray
    z: np.ndarray
    feature_identity: str
    observations: int = 0

    @classmethod
    def initialize(cls, in_features, out_features, ridge, feature_identity):
        if min(in_features, out_features) < 1 or not np.isfinite(ridge) or ridge <= 0 or not feature_identity:
            raise ValueError('positive dimensions/ridge and frozen feature identity required')
        return cls(np.sqrt(ridge)*np.eye(in_features),
                   np.zeros((in_features, out_features)), feature_identity)

    @staticmethod
    def _readout(r, z):
        coefficient = z.copy()
        for j in range(len(r)-1, -1, -1):
            coefficient[j] = (coefficient[j]-r[j, j+1:]@coefficient[j+1:])/r[j, j]
        return coefficient.T

    @property
    def weight(self):
        return self._readout(self.r, self.z)

    def update(self, features, targets, feature_identity):
        if feature_identity != self.feature_identity:
            raise ValueError('feature identity changed; rebuild ridge statistics')
        x, y = matrix(features, 'features'), matrix(targets, 'targets')
        if x.shape[0] != len(self.r) or y.shape != (self.z.shape[1], x.shape[1]):
            raise ValueError('inconsistent batch dimensions')
        r, z = self.r.copy(), self.z.copy()
        try:
            with np.errstate(over='raise', invalid='raise', divide='raise'):
                for column in range(x.shape[1]):
                    row_x, row_y = x[:, column].copy(), y[:, column].copy()
                    for j in range(len(r)):
                        norm = np.hypot(r[j, j], row_x[j])
                        c, s = r[j, j]/norm, row_x[j]/norm
                        r_tail, z_row = r[j, j:].copy(), z[j].copy()
                        r[j, j:] = c*r_tail+s*row_x[j:]
                        row_x[j:] = -s*r_tail+c*row_x[j:]
                        r[j, j], row_x[j] = norm, 0.
                        z[j] = c*z_row+s*row_y
                        row_y = -s*z_row+c*row_y
                weight = self._readout(r, z)
        except (FloatingPointError, np.linalg.LinAlgError) as error:
            raise EditRefused('square-root update failed; retained state unchanged') from error
        if not (np.isfinite(r).all() and np.isfinite(z).all() and np.isfinite(weight).all()
                and np.all(r.diagonal() > 0)):
            raise EditRefused('invalid square-root candidate; retained state unchanged')
        self.r, self.z = r, z
        self.observations += x.shape[1]
        return weight
