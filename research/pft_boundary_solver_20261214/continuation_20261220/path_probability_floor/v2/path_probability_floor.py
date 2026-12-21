"""Fixed-feature, minimum-energy whole-path probability floor.

V2: bounded L-BFGS-B with residual-merit Newton/PCG refinement.
The parent V1 source remains unchanged. No model loader or network backprop.
"""
from dataclasses import dataclass
import math
import time
import numpy as np
from scipy.linalg import solve_triangular
from scipy.optimize import minimize
from scipy.special import logsumexp
from newton_cg_refinement import refine_inner


class ReductionRejected(ValueError):
    pass


class EvaluationBudgetReached(RuntimeError):
    pass


@dataclass
class PreparedProblem:
    hidden: np.ndarray
    logits: np.ndarray
    targets: np.ndarray
    writable: np.ndarray
    protection: np.ndarray
    metric: np.ndarray
    cholesky: np.ndarray
    null_basis: np.ndarray
    row_basis: np.ndarray
    full_protected_hidden: np.ndarray
    lift: np.ndarray
    reduced_hidden: np.ndarray
    writable_baseline: np.ndarray
    frozen_logmass: np.ndarray
    target_columns: np.ndarray
    rho: float
    alpha: float
    reduction: dict


def _real_matrix(value, name):
    raw = np.asarray(value)
    if raw.ndim != 2 or raw.dtype.kind not in 'fiu':
        raise ValueError(name+': real matrix required')
    array = np.array(raw, dtype=np.float64, copy=True)
    if not np.isfinite(array).all():
        raise ValueError(name+': finite matrix required')
    return array


def _svd_rank(singular, shape, tolerance, name):
    scale = float(singular[0]) if len(singular) else 0.
    zero = 64*np.finfo(float).eps*max(shape)*scale
    cutoff = max(tolerance*scale, 4*zero)
    if np.any((singular > zero) & (singular <= cutoff)):
        raise ReductionRejected(name+': ambiguous numerical rank')
    rank = int(np.count_nonzero(singular > cutoff))
    return rank, {'rank': rank, 'largest_singular_value': scale,
                  'zero_tolerance': zero, 'rank_cutoff': cutoff,
                  'rank_is_floating_point_diagnostic': True}


def prepare_problem(hidden, logits, targets, writable, protection=None, metric=None,
                    *, rho=.95, rank_rtol=1e-12):
    h, z = _real_matrix(hidden, 'hidden'), _real_matrix(logits, 'logits')
    if not all(h.shape) or z.shape[0] != h.shape[0] or z.shape[1] < 2:
        raise ValueError('nonempty compatible target, hidden and vocabulary dimensions required')
    y, tokens = np.asarray(targets), np.asarray(writable)
    if (y.ndim != 1 or tokens.ndim != 1 or y.dtype.kind not in 'iu'
            or tokens.dtype.kind not in 'iu'):
        raise ValueError('integer target and writable vectors required')
    y, tokens = y.astype(np.int64), tokens.astype(np.int64)
    if (y.shape != (len(h),) or not 0 < len(tokens) < z.shape[1]
            or len(set(tokens.tolist())) != len(tokens)
            or np.any(y < 0) or np.any(y >= z.shape[1])
            or np.any(tokens < 0) or np.any(tokens >= z.shape[1])
            or not set(y).issubset(set(tokens))):
        raise ValueError('proper unique writable subset must contain every valid target')
    if (not np.isfinite(rho) or not 0 < rho < 1 or not np.isfinite(rank_rtol)
            or not 0 < rank_rtol < 1):
        raise ValueError('rho and rank_rtol must be finite and strictly between zero and one')
    width = h.shape[1]
    p = np.empty((0, width)) if protection is None else _real_matrix(protection, 'protection')
    q = np.eye(width) if metric is None else _real_matrix(metric, 'metric')
    if p.shape[1] != width or q.shape != (width, width):
        raise ValueError('protection/metric width differs')
    if np.max(np.abs(q-q.T)) > 1e-12*max(1., float(np.max(np.abs(q)))):
        raise ValueError('metric must be symmetric')
    # Symmetrization is bounded by the preceding input gate; no spectral jitter.
    q = q/2+q.T/2
    try:
        chol = np.linalg.cholesky(q)
    except np.linalg.LinAlgError as error:
        raise ValueError('metric must be positive definite; no jitter is added') from error
    white_h = solve_triangular(chol, h.T, lower=True).T
    white_p = solve_triangular(chol, p.T, lower=True).T
    if not np.isfinite(white_h).all() or not np.isfinite(white_p).all():
        raise ReductionRejected('nonfinite whitened features')
    if len(p):
        _, ps, pv = np.linalg.svd(white_p, full_matrices=True)
        protection_rank, pd = _svd_rank(ps, white_p.shape, rank_rtol, 'protection')
        null = pv[protection_rank:].T
    else:
        protection_rank, pd, null = 0, {'rank': 0}, np.eye(width)
    protected_h = white_h@null
    if protected_h.shape[1]:
        _, hs, hv = np.linalg.svd(protected_h, full_matrices=False)
        rank, hd = _svd_rank(hs, protected_h.shape, rank_rtol, 'target rowspace')
        row = hv[:rank].T
    else:
        rank, hd, row = 0, {'rank': 0}, np.empty((0, 0))
    lift = solve_triangular(chol.T, null@row, lower=False)
    reduced_h = h@lift
    metric_error = float(np.linalg.norm(lift.T@q@lift-np.eye(rank)))
    protection_error = float(np.linalg.norm(p@lift))
    row_error = float(np.linalg.norm(protected_h-(protected_h@row)@row.T))
    null_error = float(np.linalg.norm(white_p@null))
    if (not all(np.isfinite([metric_error, protection_error, row_error, null_error]))
            or metric_error > 1e-9 or protection_error > 1e-10*max(1., float(np.linalg.norm(p)))
            or null_error > 1e-10*max(1., float(np.linalg.norm(white_p)))
            or row_error > 1e-10*max(1., float(np.linalg.norm(protected_h)))):
        raise ReductionRejected('whitened protection/rowspace reduction checks failed')
    frozen = np.ones(z.shape[1], dtype=bool)
    frozen[tokens] = False
    offset = np.max(z, axis=1, keepdims=True)
    with np.errstate(over='raise', invalid='raise'):
        writable_base = z[:, tokens]-offset
        frozen_mass = logsumexp(z[:, frozen]-offset, axis=1)
    if not np.isfinite(writable_base).all() or not np.isfinite(frozen_mass).all():
        raise ValueError('parent logit differences are not representable in ordinary F64')
    index = {int(token): i for i, token in enumerate(tokens)}
    columns = np.array([index[int(target)] for target in y])
    reduction = {'protection_spectrum': pd, 'target_spectrum': hd,
                 'original_width': width, 'protected_free_width': null.shape[1],
                 'target_rank': rank, 'variables': rank*len(tokens),
                 'Q_orthonormality_error': metric_error, 'P_lift_norm': protection_error,
                 'whitened_P_null_norm': null_error, 'rowspace_residual_norm': row_error,
                 'cholesky_calls': 1, 'svd_calls': int(bool(len(p)))+int(bool(protected_h.shape[1])),
                 'jitter_added': False, 'discarded_singular_modes_use_registered_numerical_rank': True}
    return PreparedProblem(h, z, y, tokens, p, q, chol, null, row, protected_h,
                           lift, reduced_h, writable_base, frozen_mass, columns,
                           float(rho), float(-math.log(rho)), reduction)


def grouped_loss_gradient(problem, coordinates):
    """Exact frozen-group aggregation in real arithmetic; ordinary F64 here."""
    v = np.asarray(coordinates, dtype=np.float64)
    if v.shape != (problem.lift.shape[1], len(problem.writable)) or not np.isfinite(v).all():
        raise ValueError('finite reduced coordinates with the registered shape required')
    with np.errstate(over='raise', invalid='raise'):
        current = problem.writable_baseline+problem.reduced_hidden@v
        target_value = current[np.arange(len(current)), problem.target_columns]
        relative = current-target_value[:, None]
        frozen_relative = problem.frozen_logmass-target_value
        conditional_ce = logsumexp(np.column_stack((relative, frozen_relative)), axis=1)
        probabilities = np.exp(relative-conditional_ce[:, None])
        shift_gradient = probabilities.copy()
        shift_gradient[np.arange(len(current)), problem.target_columns] -= 1.
        gradient = problem.reduced_hidden.T@shift_gradient
        loss = float(np.sum(conditional_ce))
    if not np.isfinite(loss) or not np.isfinite(gradient).all():
        raise FloatingPointError('nonfinite grouped loss or analytic gradient')
    return loss, gradient, shift_gradient, conditional_ce


def full_loss_gradient(problem, update):
    """Independent original-coordinate full-vocabulary CE, not a grouped replay."""
    u = np.asarray(update, dtype=np.float64)
    if u.shape != (problem.hidden.shape[1], len(problem.writable)) or not np.isfinite(u).all():
        raise ValueError('finite original update with the registered shape required')
    with np.errstate(over='raise', invalid='raise'):
        current = problem.logits.copy()
        current[:, problem.writable] += problem.hidden@u
        relative = current-current[np.arange(len(current)), problem.targets, None]
        conditional_ce = logsumexp(relative, axis=1)
        shift_gradient = np.exp(relative[:, problem.writable]-conditional_ce[:, None])
        shift_gradient[np.arange(len(current)), problem.target_columns] -= 1.
        gradient = problem.hidden.T@shift_gradient
        loss = float(np.sum(conditional_ce))
    if not np.isfinite(loss) or not np.isfinite(gradient).all():
        raise FloatingPointError('nonfinite full-vocabulary loss or analytic gradient')
    return loss, gradient, conditional_ce


def solve_probability_floor(hidden, logits, targets, writable, protection=None, metric=None,
                            *, rho=.95, rank_rtol=1e-12, initial_lambda=1., max_lambda=2.**40,
                            max_bracket_steps=41, max_bisections=60, inner_maxiter=2000,
                            inner_maxfun=4000, inner_maxls=50, inner_gtol=1e-10,
                            inner_ftol=1e-15, relative_gap_tolerance=1e-6,
                            stationarity_tolerance=1e-7, refinement_max_steps=8,
                            refinement_max_cg_iterations=128, refinement_max_backtracks=24,
                            refinement_armijo=1e-4, retain_candidate=False):
    """Return a numerically verified U, or a bounded-search rejection record.

    The reported lower value is an ordinary-F64 diagnostic, not an interval or
    exact-arithmetic guarantee. A search rejection is not general infeasibility.
    """
    started = time.monotonic()
    integer_options = {'max_bracket_steps': max_bracket_steps, 'max_bisections': max_bisections,
                       'inner_maxiter': inner_maxiter, 'inner_maxfun': inner_maxfun,
                       'inner_maxls': inner_maxls, 'refinement_max_steps': refinement_max_steps,
                       'refinement_max_cg_iterations': refinement_max_cg_iterations,
                       'refinement_max_backtracks': refinement_max_backtracks}
    if any(isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer))
            or value < (0 if name in ('max_bisections', 'refinement_max_steps') else 1)
            for name, value in integer_options.items()):
        raise ValueError('iteration/evaluation limits must be positive integers; bisections may be zero')
    for name, value in [('initial_lambda', initial_lambda), ('max_lambda', max_lambda),
                        ('inner_gtol', inner_gtol), ('relative_gap_tolerance', relative_gap_tolerance),
                        ('stationarity_tolerance', stationarity_tolerance)]:
        if not np.isfinite(value) or value <= 0:
            raise ValueError(name+' must be positive and finite')
    if max_lambda < initial_lambda or not np.isfinite(inner_ftol) or inner_ftol < 0:
        raise ValueError('invalid multiplier interval or inner_ftol')
    if not np.isfinite(refinement_armijo) or not 0 < refinement_armijo < .5:
        raise ValueError('refinement_armijo must lie strictly between zero and one half')
    if not isinstance(retain_candidate, (bool, np.bool_)):
        raise ValueError('retain_candidate must be Boolean')
    counts = {'inner_solves': 0, 'lbfgs_objective_requests': 0,
              'lbfgs_objective_gradient_evaluations': 0, 'grouped_loss_gradient_evaluations': 0,
              'lower_diagnostic_evaluations': 0, 'full_vocabulary_loss_gradient_evaluations': 0,
              'lbfgs_reported_iterations': 0, 'lbfgs_reported_nfev': 0, 'lbfgs_reported_njev': 0,
              'lbfgs_callback_iterations': 0,
              'inner_budget_exhaustions': 0, 'bracket_evaluations': 0, 'bisection_evaluations': 0,
              'network_forward_calls': 0, 'network_backprop_calls': 0,
              'refinement_calls': 0, 'refinement_grouped_loss_gradient_evaluations': 0,
              'refinement_probability_evaluations': 0, 'refinement_hvp_evaluations': 0,
              'refinement_jacobi_builds': 0, 'refinement_cg_iterations': 0,
              'refinement_newton_steps_attempted': 0, 'refinement_newton_steps_accepted': 0,
              'refinement_backtracking_evaluations': 0, 'refinement_calls_converged': 0}
    report = {'schema': 'pft.path-probability-floor.v2', 'accepted': False, 'rho': float(rho),
              'parent_v1_source_sha256': '22c3bd99789fe503bb687e6a42cecd43c1cb499cef6b2be5d0867bd527ceca57',
              'general_infeasibility_proven': False, 'ordinary_F64_diagnostics_only': True,
              'counts': counts, 'inner_trace': [],
              'options': {**integer_options, 'initial_lambda': initial_lambda, 'max_lambda': max_lambda,
                          'inner_gtol': inner_gtol, 'inner_ftol': inner_ftol,
                          'rank_rtol': rank_rtol, 'relative_gap_tolerance': relative_gap_tolerance,
                           'stationarity_tolerance': stationarity_tolerance,
                           'refinement_armijo': refinement_armijo, 'retain_candidate': bool(retain_candidate)},
              'maximum_inner_solves': max_bracket_steps+max_bisections,
              'maximum_lbfgs_objective_gradient_evaluations': (max_bracket_steps+max_bisections)*inner_maxfun,
              'maximum_refinement_hvp_evaluations': (max_bracket_steps+max_bisections)*refinement_max_steps*(refinement_max_cg_iterations+1),
              'maximum_refinement_grouped_loss_gradient_evaluations': (max_bracket_steps+max_bisections)*(1+refinement_max_steps*refinement_max_backtracks),
              'maximum_grouped_loss_gradient_evaluations': (max_bracket_steps+max_bisections)*(inner_maxfun+2+refinement_max_steps*refinement_max_backtracks),
              'counter_identity': 'grouped = lbfgs_objective_gradient + inner_solves + refinement_grouped; refinement counts are included subsets',
              'outer_probability_protection_stationarity_gap_gates_unchanged_from_v1': True,
              'low_level_BLAS_operations_not_instrumented': True}
    try:
        problem = prepare_problem(hidden, logits, targets, writable, protection, metric,
                                  rho=rho, rank_rtol=rank_rtol)
        report.update(alpha=problem.alpha, reduction=problem.reduction, frozen_logmass_builds=1)
        shape = (problem.lift.shape[1], len(problem.writable))
        zero = np.zeros(shape)
        counts['full_vocabulary_loss_gradient_evaluations'] += 1
        initial_loss, _, _ = full_loss_gradient(problem, np.zeros((problem.hidden.shape[1], shape[1])))
        report['initial_full_vocabulary_loss'] = initial_loss
        best_lower = 0.0  # lambda=0, U=0 is an exact mathematical lower bound.
        best = None

        def grouped(value):
            counts['grouped_loss_gradient_evaluations'] += 1
            return grouped_loss_gradient(problem, value)

        def diagnose(value, multiplier):
            loss, _, shift_gradient, _ = grouped(value)
            with np.errstate(over='raise', invalid='raise'):
                energy = float(np.sum(value*value)/2)
                full_gradient = problem.row_basis@value+multiplier*(problem.full_protected_hidden.T@shift_gradient)
                residual = float(np.linalg.norm(full_gradient))
                lower = energy+multiplier*(loss-problem.alpha)-residual*residual/2
            if not all(np.isfinite([loss, energy, residual, lower])):
                raise FloatingPointError('nonfinite lower diagnostic')
            counts['lower_diagnostic_evaluations'] += 1
            return {'loss': loss, 'energy': energy, 'stationarity_norm': residual,
                    'dual_lower_diagnostic': lower, 'multiplier': multiplier}

        def inner(multiplier, start, stage):
            nonlocal best_lower, best
            counts['inner_solves'] += 1
            calls, requests, callback_iterations, best_fun, best_x = 0, 0, 0, math.inf, None
            optimizer, termination = None, 'returned'

            def objective(flat):
                nonlocal calls, requests, best_fun, best_x
                requests += 1
                counts['lbfgs_objective_requests'] += 1
                if calls >= inner_maxfun:
                    raise EvaluationBudgetReached('hard per-inner evaluation budget reached')
                calls += 1
                counts['lbfgs_objective_gradient_evaluations'] += 1
                value = np.asarray(flat).reshape(shape)
                loss, gradient, _, _ = grouped(value)
                with np.errstate(over='raise', invalid='raise'):
                    fun = float(np.sum(value*value)/2+multiplier*loss)
                    derivative = value+multiplier*gradient
                if not np.isfinite(fun) or not np.isfinite(derivative).all():
                    raise FloatingPointError('nonfinite L-BFGS-B objective or derivative')
                if fun < best_fun:
                    best_fun, best_x = fun, value.copy()
                return fun, derivative.ravel()

            def iteration_callback(_flat):
                nonlocal callback_iterations
                callback_iterations += 1
                counts['lbfgs_callback_iterations'] += 1

            try:
                optimizer = minimize(objective, start.ravel(), method='L-BFGS-B', jac=True,
                                     callback=iteration_callback,
                                     options={'maxiter': inner_maxiter, 'maxfun': inner_maxfun,
                                              'maxls': inner_maxls, 'gtol': inner_gtol, 'ftol': inner_ftol})
                value = np.asarray(optimizer.x).reshape(shape).copy()
                counts['lbfgs_reported_iterations'] += int(optimizer.nit)
                counts['lbfgs_reported_nfev'] += int(optimizer.nfev)
                counts['lbfgs_reported_njev'] += int(optimizer.njev)
            except EvaluationBudgetReached:
                termination = 'hard_evaluation_budget'
                counts['inner_budget_exhaustions'] += 1
                if best_x is None:
                    raise FloatingPointError('no finite point before inner evaluation budget')
                value = best_x
            counts['refinement_calls'] += 1
            value, refined = refine_inner(
                problem, value, multiplier, lambda _problem, point: grouped(point),
                gradient_rtol=inner_gtol, max_steps=refinement_max_steps,
                max_cg_iterations=refinement_max_cg_iterations,
                max_backtracks=refinement_max_backtracks, armijo=refinement_armijo)
            for name, count in refined['counts'].items():
                counts['refinement_'+name] += count
            counts['refinement_calls_converged'] += int(refined['converged'])
            details = diagnose(value, multiplier)
            details.update(stage=stage, objective_requests=requests, objective_gradient_evaluations=calls,
                           refinement=refined,
                           reduced_gradient_norm_after_refinement=refined.get('final_gradient_norm'),
                           full_numerical_null_grouped_stationarity_norm=details['stationarity_norm'],
                           callback_iterations=callback_iterations,
                           termination=termination, optimizer_success=bool(optimizer.success) if optimizer is not None else False,
                           optimizer_status=int(optimizer.status) if optimizer is not None else None,
                           optimizer_message=str(optimizer.message) if optimizer is not None else termination,
                           optimizer_nit=int(optimizer.nit) if optimizer is not None else None,
                           optimizer_nfev=int(optimizer.nfev) if optimizer is not None else None,
                           optimizer_njev=int(optimizer.njev) if optimizer is not None else None)
            report['inner_trace'].append(details)
            best_lower = max(best_lower, details['dual_lower_diagnostic'])
            if details['loss'] <= problem.alpha and (best is None or details['energy'] < best['details']['energy']):
                best = {'coordinates': value.copy(), 'details': details.copy()}
            return value, details

        def ready():
            if best is None:
                return False
            item = best['details']
            scale = max(1., item['energy'])
            gap = item['energy']-best_lower
            return (0. <= gap <= relative_gap_tolerance*scale
                    and item['stationarity_norm'] <= stationarity_tolerance*max(1., math.sqrt(2*item['energy'])))

        if initial_loss <= problem.alpha:
            best = {'coordinates': zero, 'details': {'multiplier': 0., 'energy': 0., 'loss': initial_loss}}
            search_status = 'zero_update_already_feasible'
        elif not shape[0]:
            report.update(status='zero_target_rank_cannot_meet_boundary_in_registered_space',
                          exact_zero_protected_effect=bool(np.all(problem.full_protected_hidden == 0)),
                          wall_seconds=time.monotonic()-started)
            return None, report
        else:
            low, low_value, high, high_value = 0., zero, None, None
            multiplier, start = float(initial_lambda), zero
            for _ in range(max_bracket_steps):
                counts['bracket_evaluations'] += 1
                value, item = inner(multiplier, start, 'bracket')
                if item['loss'] <= problem.alpha:
                    high, high_value = multiplier, value
                    break
                low, low_value, start = multiplier, value, value
                if multiplier >= max_lambda:
                    break
                multiplier = min(max_lambda, 2*multiplier)
            if high is None:
                report.update(status='bounded_multiplier_search_found_no_feasible_point',
                              best_dual_lower_diagnostic=best_lower, wall_seconds=time.monotonic()-started)
                return None, report
            search_status = 'bisection_limit_or_stationarity_gate'
            for _ in range(max_bisections):
                if ready():
                    search_status = 'diagnostic_gap_and_stationarity_reached'
                    break
                midpoint = (low+high)/2
                if midpoint == low or midpoint == high:
                    search_status = 'floating_point_multiplier_interval_exhausted'
                    break
                counts['bisection_evaluations'] += 1
                value, item = inner(midpoint, high_value, 'bisection')
                if item['loss'] <= problem.alpha:
                    high, high_value = midpoint, value
                else:
                    low, low_value = midpoint, value
            report['terminal_multiplier_bracket'] = [low, high]
        report['search_status'] = search_status
        value, multiplier = best['coordinates'], best['details']['multiplier']
        with np.errstate(over='raise', invalid='raise'):
            update = problem.lift@value
            counts['full_vocabulary_loss_gradient_evaluations'] += 1
            loss, loss_gradient, conditional_ce = full_loss_gradient(problem, update)
            qu = problem.metric@update
            energy = float(np.sum(update*qu)/2)
            reduced_energy = float(np.sum(value*value)/2)
            original_gradient = qu+multiplier*loss_gradient
            tangent_gradient = problem.null_basis.T@solve_triangular(problem.cholesky, original_gradient, lower=True)
            stationarity = float(np.linalg.norm(tangent_gradient))
            final_lower = energy+multiplier*(loss-problem.alpha)-stationarity*stationarity/2
            protection_max = float(np.max(np.abs(problem.protection@update), initial=0.))
            range_error = float(np.linalg.norm(problem.hidden@update-problem.reduced_hidden@value))
        counts['lower_diagnostic_evaluations'] += 1
        best_lower = max(best_lower, final_lower)
        gap = energy-best_lower
        energy_scale = max(1., energy, reduced_energy)
        roundoff_allowance = 64*np.finfo(float).eps*sum(problem.hidden.shape)*energy_scale
        finite = all(np.isfinite([loss, energy, reduced_energy, stationarity, final_lower,
                                  best_lower, gap, protection_max, range_error]))
        accepted = (finite and loss <= problem.alpha and protection_max <= 1e-8
                    and abs(energy-reduced_energy) <= 1e-8*energy_scale
                    and range_error <= 1e-8*max(1., float(np.linalg.norm(problem.hidden@update)))
                    and stationarity <= stationarity_tolerance*max(1., math.sqrt(max(0., 2*energy)))
                    and -roundoff_allowance <= gap <= relative_gap_tolerance*energy_scale)
        report.update(accepted=bool(accepted), status='accepted' if accepted else 'final_original_coordinate_gates_rejected',
                      energy=energy, reduced_energy=reduced_energy, energy_identity_error=abs(energy-reduced_energy),
                      original_full_vocabulary_loss=loss, alpha=problem.alpha,
                      path_probability_F64=float(math.exp(-loss)), conditional_target_probabilities_F64=np.exp(-conditional_ce).tolist(),
                      original_protection_max=protection_max, original_range_error=range_error,
                      selected_reduced_gradient_norm_after_refinement=best['details'].get('reduced_gradient_norm_after_refinement'),
                      selected_full_numerical_null_grouped_stationarity_norm=best['details'].get('full_numerical_null_grouped_stationarity_norm'),
                      original_tangent_stationarity_norm=stationarity, multiplier=multiplier,
                      final_dual_lower_diagnostic=final_lower, best_dual_lower_diagnostic=best_lower,
                      ordinary_F64_duality_gap=gap, relative_duality_gap=gap/energy_scale,
                      negative_gap_roundoff_allowance=roundoff_allowance,
                      new_actual_greedy_or_quality_evaluation=False, wall_seconds=time.monotonic()-started)
        if retain_candidate:
            if np.isfinite(update).all() and np.isfinite(value).all():
                report['terminal_candidate_audit'] = {
                    'available': True, 'accepted': bool(accepted),
                    'update': update.tolist(), 'reduced_coordinates': value.tolist(),
                    'not_model_installed': True,
                    'scope': 'terminal finite candidate retained even on rejection; not an acceptance override'}
            else:
                report['terminal_candidate_audit'] = {'available': False, 'reason': 'nonfinite terminal arrays'}
        return (update if accepted else None), report
    except (ReductionRejected, np.linalg.LinAlgError, FloatingPointError, OverflowError) as error:
        report.update(status='numerical_rejection', error=repr(error), wall_seconds=time.monotonic()-started)
        return None, report
