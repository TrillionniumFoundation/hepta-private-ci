"""Common positive-definite metric for two retained-subspace gradients."""
from dataclasses import dataclass, field
import math
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import solve_triangular

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'pareto_shared_control_20261227'))
from pareto import channel_losses, minimum_norm
from tangent import (LOADED_SOURCES, Trace, check_problem, checked, forward, frozen,
                     nullspace, trace_identity)

METRIC_COUNTERS = ('gradient_pairs', 'gram_matrices', 'metric_requests', 'combinations',
    'cholesky_attempts', 'cholesky_successes', 'cholesky_failures',
    'triangular_solve_attempts', 'triangular_solve_successes', 'triangular_solve_failures',
    'rhs_columns_attempted', 'rhs_columns_completed')


@dataclass
class MetricWork:
    roles: dict = field(default_factory=dict)

    def add(self, role, **increments):
        row = self.roles.setdefault(role, dict.fromkeys(METRIC_COUNTERS, 0))
        for key, value in increments.items():
            if key not in METRIC_COUNTERS or not isinstance(value, int) or value < 0:
                raise ValueError('nonnegative integer metric work required')
            row[key] += value

    def snapshot(self):
        return {role: dict(row) for role, row in self.roles.items()}

    def totals(self):
        return {key: sum(row[key] for row in self.roles.values()) for key in METRIC_COUNTERS}


def metric_minimum(system, gradients, work, role, *, solve_tolerance=1e-10, factor_tolerance=1e-10):
    """One Cholesky and two explicit triangular solves, each with two RHS."""
    work.add(role, metric_requests=1)
    gradients = np.asarray(gradients, dtype=float)
    if gradients.ndim != 2 or gradients.shape[0] != 2 or gradients.shape[1] < 1:
        raise ValueError('two gradients in a nonempty common coordinate space required')
    gradients = checked(gradients, gradients.shape, 'objective gradients')
    size = gradients.shape[1]
    system = checked(system, (size, size), 'symmetric positive-definite system')
    if not np.array_equal(system, system.T):
        raise ValueError('exactly symmetric stored system required')
    if not all(math.isfinite(v) and v > 0 for v in (solve_tolerance, factor_tolerance)):
        raise ValueError('finite positive residual tolerances required')
    work.add(role, cholesky_attempts=1)
    try:
        factor = np.linalg.cholesky(system)
    except np.linalg.LinAlgError as error:
        work.add(role, cholesky_failures=1)
        raise ArithmeticError('numerical system is not resolved positive definite') from error
    work.add(role, cholesky_successes=1)
    if not np.isfinite(factor).all() or not np.all(np.diag(factor) > 0):
        raise ArithmeticError('finite positive Cholesky pivots required')
    def triangular(matrix, rhs, lower):
        work.add(role, triangular_solve_attempts=1, rhs_columns_attempted=rhs.shape[1])
        try:
            value = solve_triangular(matrix, rhs, lower=lower, check_finite=True)
            value = checked(value, rhs.shape, 'triangular solve result')
        except (ValueError, ArithmeticError, np.linalg.LinAlgError):
            work.add(role, triangular_solve_failures=1)
            raise
        work.add(role, triangular_solve_successes=1, rhs_columns_completed=rhs.shape[1])
        return value
    whitened = triangular(factor, gradients.T, True)
    solved = triangular(factor.T, whitened, False)
    system_norm = float(np.linalg.norm(system, ord=np.inf))
    factor_error = float(np.linalg.norm(factor @ factor.T-system, ord=np.inf))
    solve_error = float(np.linalg.norm(system @ solved-gradients.T, ord=np.inf))
    solve_scale = max(1., system_norm*float(np.linalg.norm(solved, ord=np.inf))
                      +float(np.linalg.norm(gradients.T, ord=np.inf)))
    if not all(math.isfinite(v) for v in (system_norm, factor_error, solve_error, solve_scale)):
        raise ArithmeticError('linear algebra residual scale is unresolved')
    factor_residual = factor_error/max(1., system_norm)
    solve_residual = solve_error/solve_scale
    if factor_residual > factor_tolerance or solve_residual > solve_tolerance:
        raise ArithmeticError('factorization or linear solve residual is unresolved')
    work.add(role, combinations=1)
    projected = minimum_norm(whitened.T)
    coefficient = projected['coefficient']
    combination = coefficient*gradients[0]+(1-coefficient)*gradients[1]
    metric_combination = coefficient*solved[:, 0]+(1-coefficient)*solved[:, 1]
    norm_squared = projected['norm_squared']
    slopes = -(gradients @ metric_combination)
    if not np.isfinite(np.r_[combination, metric_combination, slopes, norm_squared]).all():
        raise ArithmeticError('finite metric combination and slopes required')
    zero = projected['computed_zero']
    if zero and (np.any(combination != 0) or np.any(metric_combination != 0)):
        raise ArithmeticError('zero combination is numerically inconsistent across coordinates')
    excess = float(np.max(slopes+norm_squared))
    tolerance = float(256*np.finfo(float).eps*max(1., norm_squared, np.max(np.abs(slopes))))
    slope_difference = float(np.max(np.abs(slopes-projected['directional_slopes'])))
    if not all(math.isfinite(value) for value in (excess, tolerance, slope_difference)):
        raise ArithmeticError('metric projection diagnostic is outside finite range')
    return dict(coefficient=coefficient, combination=frozen(combination),
        metric_combination=frozen(metric_combination), metric_norm_squared=norm_squared,
        directional_slopes=frozen(slopes), computed_zero=zero,
        projection_inequality_excess=excess, projection_roundoff_tolerance=tolerance,
        whitened_slope_difference=slope_difference,
        system=system, cholesky_factor=frozen(factor), whitened_gradients=whitened,
        solved_gradients=solved, factorization_scaled_residual=factor_residual,
        linear_solve_scaled_residual=solve_residual,
        minimum_cholesky_diagonal=float(np.min(np.diag(factor))),
        maximum_cholesky_diagonal=float(np.max(np.diag(factor))))


def update(task, theta, trace, work, metric_work, *, metric_damping=.001,
           armijo=.0001, max_halvings=16, min_improvement=1e-12,
           solve_tolerance=1e-10, factor_tolerance=1e-10, role='curvature'):
    check_problem(task)
    theta = checked(theta, (3, 2), 'six shared parameters')
    if (not isinstance(trace, Trace) or trace.problem_identity != task.identity
            or trace.sources != LOADED_SOURCES or trace.jacobian is None
            or not np.array_equal(trace.theta, theta) or trace.identity != trace_identity(trace)):
        raise ValueError('stale, modified or missing forward tangent')
    if (not all(math.isfinite(v) and v > 0 for v in (metric_damping, min_improvement, solve_tolerance, factor_tolerance))
            or not math.isfinite(armijo) or not 0 < armijo < 1
            or isinstance(max_halvings, bool) or not isinstance(max_halvings, int)
            or not 0 <= max_halvings <= 40):
        raise ValueError('finite positive metric/acceptance settings required')
    losses = channel_losses(task, trace)
    basis, basis_info = nullspace(task, work, role+'/nullspace')
    branch_distance = float(np.min(np.abs(trace.states[1:, 0]-task.operator.phase.model.upper)))
    result = dict(accepted=False, reason='no_free_directions', theta=theta,
        losses_before=losses, losses_after=losses, trials=[],
        minimum_upper_branch_distance=branch_distance, **basis_info)
    if basis.shape[1] == 0:
        return result
    if branch_distance == 0:
        result['reason'] = 'unresolved_derivative_at_upper_clip'
        return result
    try:
        reduced = trace.jacobian.reshape(-1, 6) @ basis
        residual = trace.predictions-task.goals
        gradients = np.asarray([2*(trace.jacobian[:, i, :] @ basis).T @ residual[:, i] for i in range(2)])
        metric_work.add(role, gradient_pairs=1, gram_matrices=1)
        with np.errstate(over='raise', invalid='raise'):
            gram = reduced.T @ reduced
            system = .5*gram+.5*gram.T+metric_damping*np.eye(basis.shape[1])
        info = metric_minimum(system, gradients, metric_work, role,
                              solve_tolerance=solve_tolerance, factor_tolerance=factor_tolerance)
    except (ValueError, ArithmeticError) as error:
        result.update(reason='metric_rejected', metric_error=str(error))
        return result
    direction = -(basis @ info['metric_combination']).reshape(3, 2)
    leakage = float(np.max(np.abs(task.retained_design @ direction), initial=0.))
    result.update(info, gradients=frozen(gradients), direction=frozen(direction),
                  retained_update_leakage=leakage, metric_damping=float(metric_damping))
    if info['computed_zero']:
        result['reason'] = 'computed_zero_combination'
        return result
    if (info['projection_inequality_excess'] > info['projection_roundoff_tolerance']
            or not np.all(info['directional_slopes'] < 0)):
        result['reason'] = 'unresolved_common_descent_direction'
        return result
    if not np.isfinite(direction).all() or leakage > 1e-10:
        result['reason'] = 'unresolved_retained_direction'
        return result
    required = np.maximum(min_improvement, 64*np.finfo(float).eps*np.maximum(1., losses))
    result['resolved_decrease_thresholds'] = frozen(required)
    for attempt in range(max_halvings+1):
        alpha = 2.**(-attempt)
        candidate = theta+alpha*direction
        try:
            actual = forward(task, candidate, work, role=role+'/candidate_replay')
        except (ValueError, ArithmeticError) as error:
            result['trials'].append(dict(alpha=alpha, accepted=False, reason=str(error)))
            continue
        actual_losses = channel_losses(task, actual)
        limits = losses+armijo*alpha*info['directional_slopes']
        armijo_pass, resolved_pass = actual_losses <= limits, losses-actual_losses > required
        accepted = bool(np.all(armijo_pass & resolved_pass))
        result['trials'].append(dict(alpha=alpha, actual_losses=actual_losses,
            armijo_limits=frozen(limits), armijo_pass=armijo_pass.tolist(),
            resolved_pass=resolved_pass.tolist(), accepted=accepted))
        if accepted:
            result.update(accepted=True, reason='actual_both_channel_decrease',
                          theta=frozen(candidate), losses_after=actual_losses, alpha=alpha)
            return result
    result['reason'] = 'no_acceptable_both_channel_decrease'
    return result


def train(task, initial_theta, work, metric_work, *, iterations=8, **options):
    if isinstance(iterations, bool) or not isinstance(iterations, int) or not 1 <= iterations <= 100:
        raise ValueError('positive finite iteration budget required')
    theta = checked(initial_theta, (3, 2), 'initial weights')
    history, initial_trace = [], None
    for _ in range(iterations):
        trace = forward(task, theta, work, role='training_linearization', linearize=True)
        if initial_trace is None:
            initial_trace = trace
        decision = update(task, theta, trace, work, metric_work, role='training', **options)
        history.append(decision)
        if not decision['accepted']:
            break
        theta = decision['theta']
    final = forward(task, theta, work, role='final_replay')
    return dict(theta=theta, initial=initial_trace, final=final, history=history,
                accepted_updates=sum(row['accepted'] for row in history))
