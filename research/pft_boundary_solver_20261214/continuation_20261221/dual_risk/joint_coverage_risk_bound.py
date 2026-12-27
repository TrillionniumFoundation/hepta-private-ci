"""Joint-risk bounds at fixed probability tangents; full-covariance SPD path.

No ridge, model call, candidate fit, or acceptance-gate change is used.
"""
from dataclasses import dataclass
import math
import numpy as np
from scipy.linalg import cho_factor, cho_solve


def matrix(value, name):
    raw = np.asarray(value)
    if raw.ndim != 2 or raw.dtype.kind not in "fiu" or not np.isfinite(raw).all():
        raise ValueError(name+": finite real matrix required")
    return raw.astype(float, copy=True)


def path_loss_gradient(hidden, logits, frozen_logmass, targets, update):
    h, z, u = matrix(hidden, "hidden"), matrix(logits, "logits"), matrix(update, "update")
    frozen, target = np.asarray(frozen_logmass), np.asarray(targets)
    if (frozen.ndim != 1 or frozen.dtype.kind not in "fiu" or not np.isfinite(frozen).all()
            or target.ndim != 1 or target.dtype.kind not in "iu"):
        raise ValueError("finite frozen logmass and integer targets required")
    n, q = z.shape
    if (not n or not q or h.shape[0] != n or u.shape != (h.shape[1], q)
            or frozen.shape != (n,) or target.shape != (n,) or np.any(target < 0) or np.any(target >= q)):
        raise ValueError("probability geometry mismatch")
    current, losses = z+h@u, []
    shift = np.empty_like(current)
    for i, row in enumerate(current):
        relative = np.r_[row, frozen[i]]-row[target[i]]
        alternatives = math.fsum(math.exp(float(x)) for j, x in enumerate(relative) if j != target[i])
        losses.append(math.log1p(alternatives))
        shift[i] = np.exp(relative[:q])/(1.+alternatives)
        shift[i, target[i]] -= 1.
    return math.fsum(losses), h.T@shift


@dataclass
class JointBound:
    diagnostics: dict
    equality_multiplier: np.ndarray
    quadratic_tangent_minimizer: np.ndarray


class JointCoverageRisk:
    def __init__(self, protection, old_rows, exposed_rows):
        self.p, self.old = matrix(protection, "protection"), matrix(old_rows, "old_rows")
        self.exposed = matrix(exposed_rows, "exposed_rows")
        d = self.old.shape[1]
        if (not all(self.old.shape) or not all(self.exposed.shape) or self.exposed.shape[1] != d
                or self.p.shape[1] != d or len(self.p) >= d):
            raise ValueError("nonempty row panels and protection nullspace required")
        if len(self.p):
            _, sp, vp = np.linalg.svd(self.p, full_matrices=True)
            cutoff_p = 64*np.finfo(float).eps*max(self.p.shape)*sp[0]
            if sp[-1] <= cutoff_p:
                raise ValueError("independent resolved protection rows required")
            self.null = vp[len(self.p):].T
        else:
            cutoff_p, self.null = 0., np.eye(d)
        self.f_old = self.old/np.sqrt(len(self.old))
        self.f_exposed = self.exposed/np.sqrt(len(self.exposed))
        self.factor = np.vstack((self.f_old, self.f_exposed))
        _, sf, _ = np.linalg.svd(self.factor, full_matrices=False)
        cutoff_f = 64*np.finfo(float).eps*max(self.factor.shape)*sf[0]
        if len(sf) < d or sf[-1] <= cutoff_f:
            raise ValueError("original-coordinate inverse path requires resolved full covariance SPD; no ridge added")
        _, sk, vk = np.linalg.svd(self.factor@self.null, full_matrices=False)
        cutoff_k = 64*np.finfo(float).eps*max(self.factor.shape)*sk[0]
        if len(sk) < self.null.shape[1] or sk[-1] <= cutoff_k:
            raise ValueError("joint covariance not resolved SPD on protection nullspace")
        self.restricted_singular, self.restricted_right = sk, vk
        self.covariance = self.factor.T@self.factor
        self.cholesky = cho_factor(self.covariance, lower=True, check_finite=True)
        self.full_eigenvalue_lower_diagnostic = float(sf[-1]**2)
        if len(self.p):
            inv_pt = cho_solve(self.cholesky, self.p.T)
            gram = self.p@inv_pt
            self.gram_factor = cho_factor((gram+gram.T)/2, lower=True, check_finite=True)
        else:
            self.gram_factor = None
        self.geometry = dict(width=d, protection_rows=len(self.p), old_rows=len(self.old),
            exposed_rows=len(self.exposed), protection_null_width=self.null.shape[1],
            protection_null_residual=float(np.linalg.norm(self.p@self.null)),
            protection_null_orthogonality_error=float(np.linalg.norm(self.null.T@self.null-np.eye(self.null.shape[1]))),
            full_factor_singular_min=float(sf[-1]), full_factor_singular_max=float(sf[0]),
            full_covariance_condition_diagnostic=float((sf[0]/sf[-1])**2),
            full_covariance_min_eigenvalue_diagnostic=self.full_eigenvalue_lower_diagnostic,
            restricted_factor_singular_min=float(sk[-1]), restricted_factor_singular_max=float(sk[0]),
            restricted_factor_condition_diagnostic=float(sk[0]/sk[-1]),
            restricted_covariance_condition_diagnostic=float((sk[0]/sk[-1])**2),
            full_factor_rank_cutoff=cutoff_f, restricted_factor_rank_cutoff=cutoff_k,
            protection_rank_cutoff=cutoff_p, covariance_objective_changed=False, ridge_added=False,
            full_and_restricted_SPD_are_F64_diagnostics=True)

    def risks(self, update):
        u = matrix(update, "update")
        old = .5*float(np.sum((self.f_old@u)**2))
        exposed = .5*float(np.sum((self.f_exposed@u)**2))
        return dict(old_risk=old, exposed64_risk=exposed, joint_risk=old+exposed,
                    protection_max=float(np.max(np.abs(self.p@u), initial=0.)))

    def tangent_parameters(self, anchor, loss, gradient, alpha):
        u, g = matrix(anchor, "anchor"), matrix(gradient, "gradient")
        if u.shape != g.shape or u.shape[0] != self.old.shape[1] or not u.shape[1]:
            raise ValueError("anchor/gradient shape mismatch")
        if not np.isfinite([loss, alpha]).all() or loss < 0 or alpha < 0:
            raise ValueError("finite nonnegative path loss and alpha required")
        beta = float(loss-float(np.sum(g*u))-alpha)
        rotated = self.restricted_right@(self.null.T@g)
        gamma = float(np.sum((rotated/self.restricted_singular[:, None])**2))
        if not gamma > 0 or not np.isfinite(gamma):
            raise ValueError("nonzero resolved probability tangent required")
        return dict(beta=beta, gamma=gamma, optimal_nonnegative_mu=max(0., beta/gamma),
                    anchor_gradient_inner_product=float(np.sum(g*u)))

    def bound(self, anchor, loss, gradient, alpha, probability_multiplier, *, protection_tolerance=1e-5):
        u, g = matrix(anchor, "anchor"), matrix(gradient, "gradient")
        parameters = self.tangent_parameters(u, loss, g, alpha)
        mu, tau = float(probability_multiplier), float(protection_tolerance)
        if not np.isfinite([mu, tau]).all() or mu < 0 or tau < 0:
            raise ValueError("finite nonnegative multiplier and protection tolerance required")
        constant = mu*parameters["beta"]
        spectral = constant-.5*mu**2*parameters["gamma"]
        inverse_gradient = cho_solve(self.cholesky, g)
        xi = (-mu*cho_solve(self.gram_factor, self.p@inverse_gradient) if len(self.p)
              else np.empty((0, u.shape[1])))
        linear = mu*g+self.p.T@xi
        inverse_linear = cho_solve(self.cholesky, linear)
        stationarity = self.covariance@inverse_linear-linear
        direct = constant-.5*float(np.sum(linear*inverse_linear))
        quadratic_value = (.5*float(np.sum((self.factor@inverse_linear)**2))
                           -float(np.sum(linear*inverse_linear)))
        residual_penalty = .5*float(np.sum(stationarity**2))/self.full_eigenvalue_lower_diagnostic
        corrected = constant+quadratic_value-residual_penalty
        lower = min(direct, corrected, spectral)
        tangent_minimizer = -inverse_linear
        protection_residual = float(np.max(np.abs(self.p@tangent_minimizer), initial=0.))
        solve_residual = float(np.linalg.norm(stationarity)/max(1., float(np.linalg.norm(linear))))
        scale = max(1., abs(spectral), abs(direct), abs(corrected))
        disagreement = max(abs(spectral-direct), abs(spectral-corrected))
        xi_l1 = float(np.sum(np.abs(xi)))
        accepted = bool(np.isfinite([lower, xi_l1, solve_residual]).all()
            and disagreement <= 1e-8*scale and solve_residual <= 1e-9
            and protection_residual <= 1e-8*max(1., float(np.linalg.norm(tangent_minimizer))))
        diagnostics = dict(schema="hepta.pft.joint-coverage-risk-bound.v1", accepted=accepted,
            probability_multiplier=mu, alpha=float(alpha), anchor_loss=float(loss), **parameters,
            joint_dual_lower_bound=lower, spectral_dual_lower_bound=spectral,
            original_formula_dual_lower_bound=direct, original_residual_corrected_lower_bound=corrected,
            original_spectral_disagreement=disagreement, original_relative_solve_residual=solve_residual,
            original_stationarity_norm=float(np.linalg.norm(stationarity)),
            original_protection_residual=protection_residual, residual_penalty=residual_penalty,
            equality_multiplier_l1=xi_l1, protection_tolerance=tau,
            relaxed_protection_penalty=tau*xi_l1, relaxed_protection_joint_lower=lower-tau*xi_l1,
            ordinary_F64_diagnostic=True, strict_interval_lower_bound=False,
            quadratic_tangent_minimizer_is_not_a_probability_candidate=True,
            candidate_refitted=False, new_model_calls=0)
        return JointBound(diagnostics, xi, tangent_minimizer)
