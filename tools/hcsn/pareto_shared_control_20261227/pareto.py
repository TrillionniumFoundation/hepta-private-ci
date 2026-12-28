"""Two-objective minimum-norm gradient descent in a fixed retained subspace.

This is derivative-based MGDA with actual per-channel free-run acceptance.
It reuses, and does not modify, the frozen moving-implicit forward sensitivities.
"""
from dataclasses import dataclass, field
import math
from pathlib import Path
import sys

import numpy as np

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'forward_tangent_edit_20261227'))
from tangent import (LOADED_SOURCES, Trace, check_problem, checked, forward, frozen,
                     nullspace, trace_identity)


@dataclass
class AlgorithmWork:
    roles: dict = field(default_factory=dict)

    def add(self, role, *, gradient_pairs=0, combinations=0):
        row = self.roles.setdefault(role, dict(gradient_pairs=0, combinations=0))
        row['gradient_pairs'] += gradient_pairs
        row['combinations'] += combinations

    def totals(self):
        return {key: sum(row[key] for row in self.roles.values())
                for key in ('gradient_pairs', 'combinations')}


def minimum_norm(gradients):
    gradients = np.asarray(gradients, dtype=float)
    if gradients.ndim != 2 or gradients.shape[0] != 2 or gradients.shape[1] < 1:
        raise ValueError('two finite gradients with a nonempty common coordinate space required')
    gradients = checked(gradients, gradients.shape, 'objective gradients')
    scale = float(np.max(np.abs(gradients)))
    if scale == 0:
        coefficient, combination = .5, np.zeros(gradients.shape[1])
    else:
        first, second = gradients / scale
        difference = first-second
        denominator = float(difference @ difference)
        coefficient = .5 if denominator == 0 else float(np.clip(-(second @ difference)/denominator, 0., 1.))
        combination = scale*(coefficient*first+(1-coefficient)*second)
    norm_squared = float(combination @ combination)
    slopes = -(gradients @ combination)
    if not np.isfinite(np.r_[combination, slopes, norm_squared]).all():
        raise ArithmeticError('minimum-norm combination exceeds finite numerical range')
    zero = bool(np.all(combination == 0))
    if not zero and norm_squared == 0:
        raise ArithmeticError('nonzero combination norm underflow is unresolved')
    excess = float(np.max(slopes+norm_squared))
    tolerance = float(256*np.finfo(float).eps*max(1., norm_squared, np.max(np.abs(slopes))))
    return dict(coefficient=coefficient, combination=frozen(combination),
        norm_squared=norm_squared, directional_slopes=frozen(slopes), computed_zero=zero,
        projection_inequality_excess=excess, projection_roundoff_tolerance=tolerance,
        common_scale=scale)


def channel_losses(task, trace):
    if task.goals.shape[1] != 2 or trace.predictions.shape != task.goals.shape:
        raise ValueError('two actual output channels required')
    return checked(np.sum((trace.predictions-task.goals)**2, axis=0), (2,), 'channel SSE')


def update(task, theta, trace, work, algorithm_work, *, armijo=.0001,
           max_halvings=16, min_improvement=1e-12, role='pareto'):
    """Return a stateless suggestion; only actual joint descent changes theta."""
    check_problem(task)
    theta = checked(theta, (3, 2), 'six shared parameters')
    if (not isinstance(trace, Trace) or trace.problem_identity != task.identity
            or trace.sources != LOADED_SOURCES or trace.jacobian is None
            or not np.array_equal(trace.theta, theta) or trace.identity != trace_identity(trace)):
        raise ValueError('stale, modified or missing forward tangent')
    if (not math.isfinite(armijo) or not 0 < armijo < 1
            or not math.isfinite(min_improvement) or min_improvement <= 0
            or isinstance(max_halvings, bool) or not isinstance(max_halvings, int)
            or not 0 <= max_halvings <= 40):
        raise ValueError('finite valid Armijo/decrease and integer halving budget required')
    losses = channel_losses(task, trace)
    basis, info = nullspace(task, work, role+'/nullspace')
    branch_distance = float(np.min(np.abs(trace.states[1:, 0]-task.operator.phase.model.upper)))
    result = dict(accepted=False, reason='no_free_directions', theta=theta,
                  losses_before=losses, losses_after=losses, trials=[],
                  minimum_upper_branch_distance=branch_distance, **info)
    if basis.shape[1] == 0:
        return result
    if branch_distance == 0:
        result['reason'] = 'unresolved_derivative_at_upper_clip'
        return result
    residual = trace.predictions-task.goals
    gradients = np.asarray([2*(trace.jacobian[:, i, :] @ basis).T @ residual[:, i]
                            for i in range(2)])
    algorithm_work.add(role, gradient_pairs=1, combinations=1)
    info = minimum_norm(gradients)
    direction = -(basis @ info['combination']).reshape(3, 2)
    leakage = float(np.max(np.abs(task.retained_design @ direction), initial=0.))
    result.update(info, gradients=frozen(gradients), direction=frozen(direction),
                  retained_update_leakage=leakage)
    if info['computed_zero']:
        result['reason'] = 'computed_zero_combination'
        return result
    if (info['projection_inequality_excess'] > info['projection_roundoff_tolerance']
            or not np.all(info['directional_slopes'] < 0)):
        result['reason'] = 'unresolved_common_descent_direction'
        return result
    if not np.isfinite(direction).all() or leakage > 1e-10:
        raise ArithmeticError('finite retained-subspace direction unresolved')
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
        armijo_limits = losses+armijo*alpha*info['directional_slopes']
        armijo_pass = actual_losses <= armijo_limits
        resolved_pass = losses-actual_losses > required
        accept = bool(np.all(armijo_pass & resolved_pass))
        result['trials'].append(dict(alpha=alpha, actual_losses=actual_losses,
            armijo_limits=frozen(armijo_limits), armijo_pass=armijo_pass.tolist(),
            resolved_pass=resolved_pass.tolist(), accepted=accept))
        if accept:
            result.update(accepted=True, reason='actual_both_channel_decrease',
                          theta=frozen(candidate), losses_after=actual_losses, alpha=alpha)
            return result
    result['reason'] = 'no_acceptable_both_channel_decrease'
    return result


def train(task, initial_theta, work, algorithm_work, *, iterations=8, **options):
    if isinstance(iterations, bool) or not isinstance(iterations, int) or not 1 <= iterations <= 100:
        raise ValueError('positive finite iteration budget required')
    theta = checked(initial_theta, (3, 2), 'initial weights')
    history, initial_trace = [], None
    for _ in range(iterations):
        trace = forward(task, theta, work, role='training_linearization', linearize=True)
        if initial_trace is None:
            initial_trace = trace
        decision = update(task, theta, trace, work, algorithm_work, role='training', **options)
        history.append(decision)
        if not decision['accepted']:
            break
        theta = decision['theta']
    final = forward(task, theta, work, role='final_replay')
    return dict(theta=theta, initial=initial_trace, final=final, history=history,
                accepted_updates=sum(row['accepted'] for row in history))
