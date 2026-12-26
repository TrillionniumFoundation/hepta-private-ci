"""Bounded Newton/PCG with a gradient-residual merit search; F64 diagnostics only."""
import math
import numpy as np
from scipy.special import logsumexp


def _matrix(value, name):
    raw = np.asarray(value)
    if raw.ndim != 2 or raw.dtype.kind not in 'fiu':
        raise ValueError(name+': finite real matrix required')
    out = np.asarray(raw, dtype=np.float64)
    if not np.isfinite(out).all():
        raise ValueError(name+': finite real matrix required')
    return out


def writable_probabilities(problem, coordinates):
    """Recompute p_S from logits and frozen mass, never from gradient+onehot."""
    value = _matrix(coordinates, 'coordinates')
    a = problem.reduced_hidden
    if value.shape != (a.shape[1], problem.writable_baseline.shape[1]):
        raise ValueError('coordinate dimensions differ')
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        current = problem.writable_baseline+a@value
        target = current[np.arange(len(current)), problem.target_columns]
        relative = current-target[:, None]
        frozen = problem.frozen_logmass-target
        denominator = logsumexp(np.column_stack((relative, frozen)), axis=1)
        probabilities = np.exp(relative-denominator[:, None])
    allowance = 32*np.finfo(float).eps*max(1, probabilities.shape[1])
    if (not np.isfinite(probabilities).all() or np.any(probabilities < 0)
            or np.any(probabilities > 1) or np.any(np.sum(probabilities, axis=1) > 1+allowance)):
        raise FloatingPointError('generated writable probabilities lost full-distribution qualification')
    return probabilities


def _hessian_inputs(reduced_hidden, probabilities, multiplier):
    a, p = _matrix(reduced_hidden, 'reduced_hidden'), _matrix(probabilities, 'probabilities')
    if len(a) != len(p) or not p.shape[1] or not a.shape[1]:
        raise ValueError('nonempty compatible Hessian dimensions required')
    # This is approximate simplex admission, never renormalization or clipping.
    allowance = 32*np.finfo(float).eps*max(1, p.shape[1])
    if np.any(p < 0) or np.any(p > 1) or np.any(np.sum(p, axis=1) > 1+allowance):
        raise ValueError('probabilities are not a subset of a full distribution')
    if not np.isfinite(multiplier) or multiplier < 0:
        raise ValueError('finite nonnegative multiplier required')
    return a, p, float(multiplier)


def hessian_vector(reduced_hidden, probabilities, multiplier, direction):
    """D + lambda A.T [(diag(p_S)-p_S p_S.T) (A D)], row by row."""
    a, p, lam = _hessian_inputs(reduced_hidden, probabilities, multiplier)
    d = _matrix(direction, 'direction')
    if d.shape != (a.shape[1], p.shape[1]):
        raise ValueError('Hessian direction dimensions differ')
    with np.errstate(over='raise', invalid='raise'):
        ad = a@d
        result = d+lam*(a.T@(p*(ad-np.sum(p*ad, axis=1, keepdims=True))))
    if not np.isfinite(result).all():
        raise FloatingPointError('nonfinite Hessian-vector product')
    return result


def jacobi_diagonal(reduced_hidden, probabilities, multiplier):
    """Exact-real Hessian diagonal; no jitter or clipping."""
    a, p, lam = _hessian_inputs(reduced_hidden, probabilities, multiplier)
    with np.errstate(over='raise', invalid='raise'):
        diagonal = 1+lam*((a*a).T@(p*(1-p)))
    if not np.isfinite(diagonal).all() or np.any(diagonal <= 0):
        raise FloatingPointError('nonpositive/nonfinite Jacobi diagonal')
    return diagonal


def pcg_direction(gradient, diagonal, apply_hessian, *, relative_residual, max_iterations):
    """Zero-start PCG; actual unpreconditioned residual and merit slope admit d."""
    g, m = _matrix(gradient, 'gradient'), _matrix(diagonal, 'diagonal')
    if m.shape != g.shape or np.any(m <= 0):
        raise ValueError('positive diagonal with gradient shape required')
    if (not np.isfinite(relative_residual) or not 0 < relative_residual < 1
            or isinstance(max_iterations, (bool, np.bool_))
            or not isinstance(max_iterations, (int, np.integer)) or max_iterations < 1):
        raise ValueError('invalid PCG controls')
    norm_g = float(np.linalg.norm(g))
    if not np.isfinite(norm_g) or norm_g == 0:
        raise ValueError('finite nonzero gradient required for PCG')
    result = {'iterations': 0, 'completed_iterations': 0, 'accepted': False,
              'forcing_eta': float(relative_residual), 'iterations_count_attempted_steps': True,
              'recursive_residual_is_not_the_admission_gate': True, 'phase': 'initialization'}
    try:
        d, residual = np.zeros_like(g), -g.copy()
        z = residual/m
        direction = z.copy()
        rz = float(np.sum(residual*z))
        if not np.isfinite(rz) or rz <= 0:
            result['status'] = 'nonpositive_initial_preconditioned_product'
            return None, None, result
        for iteration in range(min(int(max_iterations), g.size)):
            result['iterations'] = iteration+1
            result['phase'] = 'CG_direction_HVP'
            hp = apply_hessian(direction)
            curvature = float(np.sum(direction*hp))
            if not np.isfinite(curvature) or curvature <= 0:
                result['status'] = 'nonpositive_or_nonfinite_curvature'
                return None, None, result
            alpha = rz/curvature
            d = d+alpha*direction
            residual = residual-alpha*hp
            if not np.isfinite(d).all() or not np.isfinite(residual).all():
                raise FloatingPointError('nonfinite PCG state')
            result['completed_iterations'] = iteration+1
            # The recursive norm is only a stopping hint.
            if np.linalg.norm(residual) <= relative_residual*norm_g:
                break
            z = residual/m
            next_rz = float(np.sum(residual*z))
            if not np.isfinite(next_rz) or next_rz <= 0:
                result['status'] = 'nonpositive_or_nonfinite_PCG_residual_product'
                return None, None, result
            direction = z+(next_rz/rz)*direction
            rz = next_rz
        result['phase'] = 'actual_residual_HVP'
        hd = apply_hessian(d)
        actual_residual = float(np.linalg.norm(hd+g))
        relative_actual = actual_residual/norm_g
        slope_ratio = float(np.sum((g/norm_g)*(hd/norm_g)))
        accepted = (np.isfinite(relative_actual) and np.isfinite(slope_ratio)
                    and relative_actual <= relative_residual and slope_ratio < 0.)
        result.update(accepted=bool(accepted), actual_unpreconditioned_residual=actual_residual,
                      actual_relative_residual=relative_actual, merit_slope_over_gradient_norm_squared=slope_ratio,
                      status='accepted' if accepted else 'actual_residual_or_merit_descent_rejected')
        return (d if accepted else None), (hd if accepted else None), result
    except (FloatingPointError, OverflowError, np.linalg.LinAlgError) as error:
        result.update(status='PCG_numerical_rejection', error=repr(error))
        return None, None, result


def refine_inner(problem, coordinates, multiplier, grouped_evaluator, *, gradient_rtol=1e-10,
                 max_steps=8, max_cg_iterations=128, max_backtracks=24, armijo=1e-4):
    """Return the last merit-admitted point and a complete bounded trace.

    No unaccepted trial replaces the current point. A stopped refinement is not
    an infeasibility proof; all original outer acceptance gates remain required.
    """
    value = _matrix(coordinates, 'coordinates').copy()
    if (not np.isfinite(multiplier) or multiplier < 0 or not np.isfinite(gradient_rtol)
            or gradient_rtol <= 0 or not np.isfinite(armijo) or not 0 < armijo < .5):
        raise ValueError('invalid refinement scalar control')
    for name, option, minimum in [('max_steps', max_steps, 0), ('max_cg_iterations', max_cg_iterations, 1),
                                   ('max_backtracks', max_backtracks, 1)]:
        if isinstance(option, (bool, np.bool_)) or not isinstance(option, (int, np.integer)) or option < minimum:
            raise ValueError('invalid integer refinement control: '+name)
    counts = {'grouped_loss_gradient_evaluations': 0, 'probability_evaluations': 0,
              'hvp_evaluations': 0, 'jacobi_builds': 0, 'cg_iterations': 0,
              'newton_steps_attempted': 0, 'newton_steps_accepted': 0, 'backtracking_evaluations': 0}
    report = {'schema': 'pft.bounded-newton-cg-refinement.v1', 'converged': False,
              'ordinary_F64_diagnostics_only': True, 'counts': counts, 'steps': [],
              'gradient_rtol': float(gradient_rtol), 'maximum_steps': int(max_steps),
              'maximum_cg_iterations_per_step': int(max_cg_iterations),
              'maximum_backtracking_evaluations_per_step': int(max_backtracks),
              'maximum_hvp_evaluations': int(max_steps)*(min(int(max_cg_iterations), value.size)+1),
              'maximum_grouped_loss_gradient_evaluations': 1+int(max_steps)*int(max_backtracks),
              'armijo': float(armijo), 'backtracking_factor': .5,
              'forcing_rule': 'min(0.25,sqrt(||g||_2/max(1,||V||_F)))',
              'inner_objective_decrease_not_used_as_stopping_gate': True,
              'probability_rho_or_outer_acceptance_gates_changed': False}

    def evaluate(point):
        counts['grouped_loss_gradient_evaluations'] += 1
        loss, gradient, _, _ = grouped_evaluator(problem, point)
        with np.errstate(over='raise', invalid='raise'):
            g = point+multiplier*gradient
            objective = float(np.sum(point*point)/2+multiplier*loss)
        norm = float(np.linalg.norm(g))
        if not np.isfinite(objective) or not np.isfinite(g).all() or not np.isfinite(norm):
            raise FloatingPointError('nonfinite inner objective/gradient')
        return objective, g, norm

    try:
        objective, gradient, norm_g = evaluate(value)
        report.update(initial_gradient_norm=norm_g, initial_objective=objective)
        for step in range(int(max_steps)):
            target = gradient_rtol*max(1., float(np.linalg.norm(value)))
            if norm_g <= target:
                report.update(converged=True, status='gradient_target_met')
                break
            counts['newton_steps_attempted'] += 1
            item = {'step': step+1, 'gradient_norm_before': norm_g,
                    'gradient_target_before': target, 'objective_before': objective, 'accepted': False}
            report['steps'].append(item)
            counts['probability_evaluations'] += 1
            probabilities = writable_probabilities(problem, value)
            counts['jacobi_builds'] += 1
            diagonal = jacobi_diagonal(problem.reduced_hidden, probabilities, multiplier)
            eta = min(.25, math.sqrt(norm_g/max(1., float(np.linalg.norm(value)))))

            def apply_hessian(direction):
                counts['hvp_evaluations'] += 1
                return hessian_vector(problem.reduced_hidden, probabilities, multiplier, direction)

            direction, hd, cg = pcg_direction(gradient, diagonal, apply_hessian,
                                              relative_residual=eta, max_iterations=max_cg_iterations)
            counts['cg_iterations'] += cg['iterations']
            item['pcg'] = cg
            if direction is None:
                report['status'] = 'PCG_direction_rejected'
                break
            slope_ratio = cg['merit_slope_over_gradient_norm_squared']
            accepted = False
            item['line_search'] = []
            for backtrack in range(int(max_backtracks)):
                length = math.ldexp(1., -backtrack)
                trial = value+length*direction
                if np.array_equal(trial, value):
                    item['line_search'].append({'step_length': length, 'coordinates_changed': False})
                    break
                counts['backtracking_evaluations'] += 1
                trial_objective, trial_gradient, trial_norm = evaluate(trial)
                ratio = trial_norm/norm_g
                right = 1+2*armijo*length*slope_ratio
                line_passed = bool(np.isfinite(ratio) and right >= 0 and ratio*ratio <= right)
                item['line_search'].append({'step_length': length, 'gradient_norm': trial_norm,
                    'squared_gradient_norm_ratio': ratio*ratio, 'armijo_right_ratio': right,
                    'objective': trial_objective, 'accepted': line_passed})
                if line_passed:
                    value, objective, gradient, norm_g = trial, trial_objective, trial_gradient, trial_norm
                    accepted = True
                    counts['newton_steps_accepted'] += 1
                    item['accepted'] = True
                    break
            if not accepted:
                report['status'] = 'bounded_residual_merit_line_search_rejected'
                break
        target = gradient_rtol*max(1., float(np.linalg.norm(value)))
        if norm_g <= target:
            report.update(converged=True, status='gradient_target_met')
        elif 'status' not in report:
            report['status'] = 'bounded_newton_step_limit'
        report.update(final_gradient_norm=norm_g, final_gradient_target=target, final_objective=objective)
    except (FloatingPointError, OverflowError, np.linalg.LinAlgError) as error:
        report.update(status='numerical_refinement_rejection', error=repr(error), converged=False)
        if 'norm_g' in locals():
            report.update(final_gradient_norm=norm_g, final_objective=objective,
                          final_gradient_target=gradient_rtol*max(1., float(np.linalg.norm(value))))
    return value, report
