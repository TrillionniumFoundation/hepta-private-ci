"""Gaussian protection elimination and whitened minimum-norm coordinates."""
import numpy as np


def finite_matrix(value, name):
    out = np.asarray(value, dtype=np.float64)
    if out.ndim != 2 or not np.isfinite(out).all():
        raise ValueError(name + " must be a finite matrix")
    return out


def gaussian(x, centers, variance):
    x, centers = finite_matrix(x, "x"), finite_matrix(centers, "centers")
    if x.shape[1] != centers.shape[1] or not np.isfinite(variance) or variance <= 0:
        raise ValueError("Gaussian dimensions and positive variance")
    difference = x[:, None, :] - centers[None, :, :]
    squared = np.einsum("nkd,nkd->nk", difference, difference)
    out = np.exp(-squared / (2.0 * variance))
    if not np.isfinite(out).all():
        raise ValueError("nonfinite Gaussian")
    return out


class Geometry:
    """D=L U; residual coefficients [C_P; C_E] yield protected zero values."""

    def __init__(self, protected, edits, variance, anchor_gram=None):
        self.protected = finite_matrix(protected, "protected").copy()
        self.edits = finite_matrix(edits, "edits").copy()
        if (self.protected.shape[1] != self.edits.shape[1] or
                len(self.protected) < 1 or len(self.edits) < 1):
            raise ValueError("nonempty compatible anchor sets")
        self.centers = np.concatenate([self.protected, self.edits])
        if len(np.unique(self.centers, axis=0)) != len(self.centers):
            raise ValueError("colliding protected/edit centers")
        self.variance = float(variance)
        expected = gaussian(self.centers, self.centers, self.variance)
        gram = expected if anchor_gram is None else finite_matrix(anchor_gram, "Gram").copy()
        if gram.shape != expected.shape or np.max(np.abs(gram - expected)) > 1e-12:
            raise ValueError("anchor Gram differs from fixed geometry")
        if np.max(np.abs(gram - gram.T)) > 1e-14:
            raise ValueError("asymmetric anchor Gram")
        self.gram = gram
        self.np, self.ne = len(self.protected), len(self.edits)
        kpp, kpe = gram[:self.np, :self.np], gram[:self.np, self.np:]
        values = np.linalg.eigvalsh(gram)
        if values[0] <= 0 or values[-1] / values[0] > 1e12:
            raise ValueError("original-family Gram condition limit")
        self.kpp_factor = np.linalg.cholesky(kpp)
        self.pp_inverse_pe = np.linalg.solve(
            self.kpp_factor.T, np.linalg.solve(self.kpp_factor, kpe))
        raw_s = gram[self.np:, self.np:] - kpe.T @ self.pp_inverse_pe
        self.schur = (raw_s + raw_s.T) * 0.5
        self.L = np.linalg.cholesky(self.schur)
        self.diagnostics = {
            "gram_condition_2": float(values[-1] / values[0]),
            "schur_condition_2": float(np.linalg.cond(self.schur)),
            "gram_recompute_max_abs": float(np.max(np.abs(gram - expected))),
            "schur_symmetrization_max_abs": float(np.max(np.abs(self.schur - raw_s))),
        }

    def features(self, hidden):
        """Returns B(X)=K_P(X,E)L^-T, so delta(X)=B(X)U."""
        k = gaussian(hidden, self.centers, self.variance)
        conditional = k[:, self.np:] - k[:, :self.np] @ self.pp_inverse_pe
        return np.linalg.solve(self.L, conditional.T).T

    def unwhiten(self, u):
        u = finite_matrix(u, "U")
        if len(u) != self.ne:
            raise ValueError("U edit dimension")
        return self.L @ u

    def whiten(self, d):
        d = finite_matrix(d, "D")
        if len(d) != self.ne:
            raise ValueError("D edit dimension")
        return np.linalg.solve(self.L, d)

    def coefficients(self, u):
        u = finite_matrix(u, "U")
        if len(u) != self.ne:
            raise ValueError("U edit dimension")
        ce = np.linalg.solve(self.L.T, u)
        return np.concatenate([-self.pp_inverse_pe @ ce, ce])

    def residual_report(self, u):
        d, c = self.unwhiten(u), self.coefficients(u)
        rhs = np.concatenate([np.zeros((self.np, d.shape[1])), d])
        residual = self.gram @ c - rhs
        return {
            "max_anchor_solve_residual": float(np.max(np.abs(residual))),
            "rkhs_norm_squared_whitened": float(np.sum(u * u)),
            "rkhs_norm_squared_coefficients": float(np.sum(c * (self.gram @ c))),
        }
