"""Full original-space path-floor dual diagnostic, independent of numerical N.

The mathematical bound is in exact real arithmetic. Returned values are F64.
"""
import math
import numpy as np
from scipy.linalg import solve_triangular
from scipy.special import logsumexp


def original_space_dual(hidden, logits, targets, writable, update, multiplier,
                        protection=None, metric=None, *, rho=.95,
                        protection_tolerance=1e-8, normal_lstsq_rcond=1e-12):
    h, z, u = [np.asarray(a, dtype=np.float64) for a in (hidden, logits, update)]
    y, tokens = np.asarray(targets), np.asarray(writable)
    if (h.ndim != 2 or not all(h.shape) or z.ndim != 2 or z.shape[0] != len(h)
            or y.shape != (len(h),) or y.dtype.kind not in 'iu'
            or tokens.ndim != 1 or tokens.dtype.kind not in 'iu'
            or not 0 < len(tokens) < z.shape[1] or len(set(tokens.tolist())) != len(tokens)
            or np.any(tokens < 0) or np.any(tokens >= z.shape[1])
            or np.any(y < 0) or np.any(y >= z.shape[1])
            or not set(y).issubset(set(tokens)) or u.shape != (h.shape[1], len(tokens))):
        raise ValueError('invalid original-coordinate array contract')
    p = np.empty((0, h.shape[1])) if protection is None else np.asarray(protection, dtype=np.float64)
    q = np.eye(h.shape[1]) if metric is None else np.asarray(metric, dtype=np.float64)
    if p.ndim != 2 or p.shape[1] != h.shape[1] or q.shape != (h.shape[1], h.shape[1]):
        raise ValueError('invalid protection/metric dimensions')
    if not all(np.isfinite(a).all() for a in (h, z, u, p, q)):
        raise ValueError('all arrays must be finite')
    if (not np.isfinite(multiplier) or multiplier < 0 or not np.isfinite(rho)
            or not 0 < rho < 1 or not np.isfinite(protection_tolerance)
            or protection_tolerance < 0 or not np.isfinite(normal_lstsq_rcond)
            or not 0 < normal_lstsq_rcond < 1):
        raise ValueError('invalid scalar option')
    metric_asymmetry = float(np.max(np.abs(q-q.T), initial=0.))
    if metric_asymmetry > 1e-12*max(1., float(np.max(np.abs(q), initial=0.))):
        raise ValueError('metric must be symmetric')
    q = q/2+q.T/2
    chol = np.linalg.cholesky(q)
    lookup = {int(t): j for j, t in enumerate(tokens)}
    columns = np.array([lookup[int(t)] for t in y])
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        current = z.copy()
        current[:, tokens] += h@u
        relative = current-current[np.arange(len(h)), y, None]
        conditional_nll = logsumexp(relative, axis=1)
        probabilities = np.exp(relative[:, tokens]-conditional_nll[:, None])
        derivative = probabilities.copy()
        derivative[np.arange(len(h)), columns] -= 1.
        loss_gradient = h.T@derivative
        loss, alpha = float(np.sum(conditional_nll)), -math.log(rho)
        white_u = chol.T@u
        energy = float(np.sum(white_u*white_u)/2)
        constraint = p@u
        white_p = solve_triangular(chol, p.T, lower=True).T
        white_loss_gradient = solve_triangular(chol, loss_gradient, lower=True)
        if len(p):
            # Any finite zeta is valid; this approximate solve improves tightness.
            zeta, _, rank, singular = np.linalg.lstsq(
                white_p.T, -multiplier*white_loss_gradient, rcond=normal_lstsq_rcond)
        else:
            zeta, rank, singular = np.empty((0, len(tokens))), 0, np.empty(0)
        original_gradient = q@u+multiplier*loss_gradient+p.T@zeta
        residual_original = solve_triangular(chol, original_gradient, lower=True)
        residual_expanded = white_u+multiplier*white_loss_gradient+white_p.T@zeta
        norm_original = float(np.linalg.norm(residual_original))
        norm_expanded = float(np.linalg.norm(residual_expanded))
        residual_norm = max(norm_original, norm_expanded)
        equality_term = float(np.sum(zeta*constraint))
        lower = energy+multiplier*(loss-alpha)+equality_term-residual_norm**2/2
        tolerance_penalty = float(protection_tolerance*np.sum(np.abs(zeta)))
        relaxed_lower = lower-tolerance_penalty
        constraint_max = float(np.max(np.abs(constraint), initial=0.))
        difference = float(np.linalg.norm(residual_original-residual_expanded))
    result = {
        'schema': 'pft.original-space-path-dual.v1',
        'ordinary_F64_diagnostics_only': True,
        'bound_derivation_space': 'all_original_output_head_coordinates',
        'depends_on_numerical_null_basis_or_target_rank': False,
        'original_complete_vocabulary_nll': loss, 'alpha': alpha,
        'rho': float(rho), 'path_probability_F64': float(math.exp(-loss)),
        'energy_cholesky_metric_F64': energy, 'multiplier': float(multiplier),
        'max_abs_P_U_F64': constraint_max,
        'equality_multiplier_rank_diagnostic': int(rank),
        'equality_multiplier_singular_values': singular.tolist(),
        'equality_multiplier_l1': float(np.sum(np.abs(zeta))),
        'equality_multiplier_dot_P_U': equality_term,
        'original_white_stationarity_norm': norm_original,
        'expanded_white_stationarity_norm': norm_expanded,
        'white_stationarity_expression_difference_norm': difference,
        'strict_equality_lower_diagnostic': lower,
        'strict_equality_gap_diagnostic': energy-lower,
        'protection_tolerance': float(protection_tolerance),
        'protection_tolerance_dual_penalty': tolerance_penalty,
        'protection_tolerance_lower_diagnostic': relaxed_lower,
        'protection_tolerance_gap_diagnostic': energy-relaxed_lower,
        'relative_strict_equality_gap_diagnostic': (energy-lower)/max(1., energy),
        'relative_protection_tolerance_gap_diagnostic': (energy-relaxed_lower)/max(1., energy),
        'F64_probability_gate': bool(loss <= alpha),
        'F64_protection_tolerance_gate': bool(constraint_max <= protection_tolerance),
        'strict_original_feasibility_machine_proven': False,
        'finite_precision_lower_bound_machine_proven': False,
        'metric_input_max_asymmetry': metric_asymmetry,
        'normal_lstsq_rcond': float(normal_lstsq_rcond),
    }
    numbers = [v for v in result.values() if isinstance(v, (int, float)) and not isinstance(v, bool)]
    if not all(np.isfinite(numbers)):
        raise FloatingPointError('nonfinite original-space dual diagnostic')
    return result
