"""Finite positive-risk dual bounds at a retained probability tangent.

Only one scalar risk multiplier is optimized. No candidate is refit, and no
model or data loader is used. All reported bounds are ordinary F64 diagnostics.
"""
from dataclasses import dataclass
import math
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.optimize import brentq


def real_matrix(value, name):
    raw = np.asarray(value)
    if raw.ndim != 2 or raw.dtype.kind not in "fiu" or not np.isfinite(raw).all():
        raise ValueError(name + ": finite real matrix required")
    return raw.astype(float, copy=True)


def direct_path_loss_gradient(hidden, writable_logits, frozen_logits, targets, update):
    """Direct class sums. Frozen columns may be individual classes or exact buckets."""
    hidden = real_matrix(hidden, "hidden")
    writable_logits = real_matrix(writable_logits, "writable_logits")
    frozen_logits = real_matrix(frozen_logits, "frozen_logits")
    update = real_matrix(update, "update")
    raw_targets = np.asarray(targets)
    if raw_targets.ndim != 1 or raw_targets.dtype.kind not in "iu":
        raise ValueError("targets must be an integer vector")
    targets = raw_targets.astype(np.int64)
    n, q = writable_logits.shape
    if (not n or not q or hidden.shape[0] != n or frozen_logits.shape[0] != n
            or not frozen_logits.shape[1] or update.shape != (hidden.shape[1], q)
            or targets.shape != (n,) or np.any(targets < 0) or np.any(targets >= q)):
        raise ValueError("incompatible probability geometry")
    current = np.column_stack((writable_logits + hidden @ update, frozen_logits))
    shift_gradient = np.empty((n, q))
    losses = []
    for i, row in enumerate(current):
        relative = row-row[targets[i]]
        alternatives = math.fsum(math.exp(float(value)) for j, value in enumerate(relative)
                                 if j != targets[i])
        denominator = 1. + alternatives
        losses.append(math.log1p(alternatives))
        shift_gradient[i] = np.exp(relative[:q])/denominator
        shift_gradient[i, targets[i]] -= 1.
    gradient = hidden.T @ shift_gradient
    loss = math.fsum(losses)
    if not np.isfinite(loss) or not np.isfinite(gradient).all():
        raise ValueError("nonfinite direct probability evaluation")
    return loss, gradient


@dataclass
class TangentBound:
    diagnostics: dict
    equality_multiplier: np.ndarray
    quadratic_surrogate_minimizer: np.ndarray


def positive_risk_tangent_bound(protection, risk_factor, anchor, loss, gradient,
                                multiplier, alpha, budget, *, protection_tolerance=1e-5,
                                max_bracket_doublings=80, max_root_iterations=256):
    """Optimize eta for a fixed nonnegative probability multiplier and tangent.

    Protection must have independent rows. Degenerate protection is rejected,
    rather than silently changing its equality multiplier or relaxed norm.
    """
    p, f = real_matrix(protection, "protection"), real_matrix(risk_factor, "risk_factor")
    u, g = real_matrix(anchor, "anchor"), real_matrix(gradient, "gradient")
    d, q = u.shape
    if not d or not q or g.shape != u.shape or p.shape[1] != d or f.shape[1] != d:
        raise ValueError("incompatible tangent geometry")
    scalars = [loss, multiplier, alpha, budget, protection_tolerance]
    if any(isinstance(value, (bool, complex)) or not np.isfinite(value) for value in scalars):
        raise ValueError("finite real scalar parameters required")
    loss, mu, alpha, budget, tau = map(float, scalars)
    if mu < 0 or budget <= 0 or tau < 0 or alpha < 0 or loss < 0:
        raise ValueError("nonnegative multiplier/tolerance/loss and positive risk budget required")
    if p.shape[0] > d:
        raise ValueError("protection must have independent rows")
    if len(p):
        _, singular_p, right_p = np.linalg.svd(p, full_matrices=True)
        rank_cutoff = 64*np.finfo(float).eps*max(p.shape)*singular_p[0]
        if singular_p[-1] <= rank_cutoff:
            raise ValueError("protection rows are dependent or numerically unresolved")
        null = right_p[len(p):].T
    else:
        singular_p, rank_cutoff, null = np.empty(0), 0., np.eye(d)
    free = null.shape[1]
    projected_gradient = null.T @ g
    if free:
        _, singular_f, right_f = np.linalg.svd(f @ null, full_matrices=True)
        coefficients = right_f @ projected_gradient
        squared_singular = np.zeros(free)
        squared_singular[:len(singular_f)] = singular_f**2
        weights = np.sum(coefficients**2, axis=1)
    else:
        singular_f, squared_singular, weights = np.empty(0), np.empty(0), np.empty(0)
    derivative_calls = 0

    def derivative(eta):
        nonlocal derivative_calls
        derivative_calls += 1
        denominator = 1.+eta*squared_singular
        return float(budget-.5*mu**2*np.sum(weights*squared_singular/denominator**2))

    initial_derivative = derivative(0.)
    brackets = []
    if initial_derivative >= 0:
        eta, root_iterations, root_calls = 0., 0, 0
    else:
        upper = 1.
        for _ in range(max_bracket_doublings+1):
            upper_derivative = derivative(upper)
            brackets.append(dict(eta=upper, derivative=upper_derivative))
            if upper_derivative >= 0:
                break
            upper *= 2.
        else:
            raise ValueError("bounded scalar multiplier bracket was not found")
        eta, root = brentq(derivative, 0., upper, xtol=1e-14, rtol=1e-12,
                          maxiter=max_root_iterations, full_output=True, disp=True)
        root_iterations, root_calls = int(root.iterations), int(root.function_calls)
    final_derivative = derivative(eta)
    spectral_norm = float(np.sum(weights/(1.+eta*squared_singular)))
    constant = mu*(loss-float(np.sum(g*u))-alpha)
    spectral_lower = constant-eta*budget-.5*mu**2*spectral_norm

    # Recompute the chosen multiplier in original coordinates. No ridge/jitter.
    metric = np.eye(d)+eta*(f.T @ f)
    factor = cho_factor(metric, lower=True, check_finite=True)
    inv_g = cho_solve(factor, g)
    if len(p):
        inv_pt = cho_solve(factor, p.T)
        gram = p @ inv_pt
        gram_factor = cho_factor((gram+gram.T)/2, lower=True, check_finite=True)
        xi = -mu*cho_solve(gram_factor, p @ inv_g)
        gram_residual = float(np.linalg.norm(gram @ xi+mu*(p @ inv_g)))
    else:
        gram, xi, gram_residual = np.empty((0, 0)), np.empty((0, q)), 0.
    linear = mu*g+p.T @ xi
    inverse_linear = cho_solve(factor, linear)
    residual = metric @ inverse_linear-linear
    quadratic_linear = float(np.sum(linear*inverse_linear))
    formula_lower = constant-eta*budget-.5*quadratic_linear
    # A 1-strong-convex quadratic correction is valid at any approximate solve.
    surrogate_value = (.5*float(np.sum(inverse_linear**2))
        + .5*eta*float(np.sum((f @ inverse_linear)**2))-quadratic_linear)
    corrected_lower = constant-eta*budget+surrogate_value-.5*float(np.sum(residual**2))
    lower = min(formula_lower, corrected_lower)
    xi_l1 = float(np.sum(np.abs(xi)))
    relaxed_lower = lower-tau*xi_l1
    solve_relative_residual = float(np.linalg.norm(residual)/max(1., np.linalg.norm(linear)))
    spectral_disagreement = abs(formula_lower-spectral_lower)
    scale = max(1., abs(formula_lower), abs(spectral_lower))
    scalar_ok = (final_derivative >= -1e-10*max(budget, 1e-30) if eta == 0.
                 else abs(final_derivative) <= 1e-9*max(budget, 1e-30))
    eigenvalues = np.linalg.eigvalsh(metric)
    accepted = bool(np.isfinite([lower, relaxed_lower, spectral_lower, xi_l1]).all()
        and solve_relative_residual <= 1e-8 and spectral_disagreement <= 1e-8*scale
        and scalar_ok and gram_residual <= 1e-8*max(1., float(np.linalg.norm(linear))))
    diagnostics = dict(schema="hepta.pft.positive-risk-tangent-bound.v1", accepted=accepted,
        ordinary_F64_diagnostic=True, strict_interval_bound=False,
        exact_positive_risk_optimum_claim=False, candidate_refitted=False,
        probability_multiplier=mu, risk_multiplier=float(eta), original_alpha=alpha,
        risk_budget=budget, protection_tolerance=tau, anchor_loss=loss,
        anchor_gradient_inner_product=float(np.sum(g*u)), tangent_constant=constant,
        dual_lower_bound=lower, formula_dual_lower_bound=formula_lower,
        residual_corrected_dual_lower_bound=corrected_lower,
        spectral_dual_lower_bound=spectral_lower, spectral_disagreement=spectral_disagreement,
        relaxed_protection_dual_lower_bound=relaxed_lower, equality_multiplier_l1=xi_l1,
        relaxed_protection_penalty=tau*xi_l1,
        original_solve_relative_residual=solve_relative_residual,
        original_surrogate_stationarity_norm=float(np.linalg.norm(residual)),
        original_equality_gram_residual=gram_residual,
        surrogate_protection_max=float(np.max(np.abs(p @ inverse_linear), initial=0.)),
        scalar_derivative_at_zero=initial_derivative, scalar_derivative_at_solution=final_derivative,
        scalar_derivative_calls=derivative_calls, root_iterations=root_iterations,
        root_function_calls=root_calls, bracket_trace=brackets,
        maximum_bracket_doublings=max_bracket_doublings, maximum_root_iterations=max_root_iterations,
        original_width=d, outputs=q, protection_rows=len(p), protection_free_width=free,
        protection_rank_cutoff=rank_cutoff, protection_singular_values=singular_p.tolist(),
        risk_singular_values_in_protection_null=singular_f.tolist(),
        spectral_gradient_null_squared=float(np.sum(weights[squared_singular == 0.])),
        original_metric_min_eigenvalue=float(eigenvalues[0]),
        original_metric_condition_diagnostic=float(eigenvalues[-1]/eigenvalues[0]),
        scalar_optimization_only=True, new_model_forward_calls=0, network_backprop_calls=0)
    return TangentBound(diagnostics, xi, -inverse_linear)
