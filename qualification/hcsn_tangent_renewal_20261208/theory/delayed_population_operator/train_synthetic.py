"""One fixed 30-update synthetic trajectory fit, with every iterate retained."""
import argparse
import time

import numpy as np

import delayed_finite_volume as op
from experiment import (DIRECTORY, PROTOCOL, make_case, boundary_trajectory,
                        source_identity, save_receipt, all_finite)


def parameters_at(theta, initial):
    weights = initial.weights.copy()
    boundary_weights = initial.boundary_weights.copy()
    weights[0, 0], weights[1, 1], boundary_weights[1, 0] = theta
    return op.Parameters(initial.diffusion, initial.controller_time, initial.baseline,
                          weights, boundary_weights)


def objective(theta, initial_parameters, state, grid, steps, target_b, target_rate,
              with_gradient=True):
    parameters = parameters_at(theta, initial_parameters)
    final, emitted, tape = op.rollout(state, parameters, grid, steps, retain_tape=True)
    boundaries = boundary_trajectory(tape, grid)
    rates = emitted/grid.population.dt
    b_error, rate_error = boundaries-target_b, rates-target_rate
    boundary_loss = float(np.mean(b_error**2))
    rate_loss = float(np.mean(rate_error**2))
    loss = boundary_loss+.1*rate_loss
    gradient = None
    if with_gradient:
        local_bars = []
        for n, cache in enumerate(tape):
            bar = op.State.zeros_like(cache.new)
            _, mobility = op.fv.boundary_from_coordinate(cache.new.coordinate, grid.population)
            bar.coordinate = mobility*2*b_error[n]/b_error.size
            local_bars.append(bar)
        emission_bar = .2*rate_error/(rate_error.size*grid.population.dt)
        _, parameter_bar, _ = op.rollout_vjp(
            tape, grid, op.State.zeros_like(final), emission_bar, local_bars)
        gradient = np.array([parameter_bar.weights[0, 0], parameter_bar.weights[1, 1],
                             parameter_bar.boundary_weights[1, 0]])
        if not all_finite(parameter_bar) or not np.all(np.isfinite(gradient)):
            raise ArithmeticError('Nonfinite synthetic objective gradient.')
    if not np.isfinite(loss):
        raise ArithmeticError('Nonfinite synthetic objective.')
    states = [state, *[c.new for c in tape]]
    physical_diagnostics = {
        'max_mass_error': max(float(np.max(np.abs(s.mass()-1.))) for s in states),
        'minimum_active_or_age_mass': min(float(min(s.active.min(), s.refractory.min()))
                                        for s in states),
        'minimum_guard_gap': float(min(np.min(boundaries-grid.population.lower_guard),
                                      np.min(grid.population.upper_guard-boundaries)))}
    return loss, gradient, {
        'boundary_loss': boundary_loss, 'unweighted_rate_loss': rate_loss,
        'boundary_trajectory': boundaries.tolist(), 'emitted_rate_trajectory': rates.tolist(),
        'physical_diagnostics': physical_diagnostics}


def train():
    started = time.perf_counter()
    grid, state, initial, teacher, steps, _ = make_case()
    _, teacher_emissions, teacher_tape = op.rollout(state, teacher, grid, steps, retain_tape=True)
    teacher_boundaries = boundary_trajectory(teacher_tape, grid)
    teacher_rates = teacher_emissions/grid.population.dt
    theta = np.array([initial.weights[0, 0], initial.weights[1, 1],
                      initial.boundary_weights[1, 0]])
    config = PROTOCOL['synthetic_training']
    loss0, gradient0, details0 = objective(theta, initial, state, grid, steps,
                                          teacher_boundaries, teacher_rates)
    direction = np.array([.3, -.4, .5])
    fd_records = []
    for epsilon in PROTOCOL['validation']['joint_directional_fd_steps']:
        plus = objective(theta+epsilon*direction, initial, state, grid, steps,
                          teacher_boundaries, teacher_rates, False)[0]
        minus = objective(theta-epsilon*direction, initial, state, grid, steps,
                           teacher_boundaries, teacher_rates, False)[0]
        central = (plus-minus)/(2*epsilon)
        analytic = float(np.dot(gradient0, direction))
        fd_records.append({'epsilon': epsilon, 'central': central, 'analytic': analytic,
                           'absolute_error': abs(central-analytic)})
    first_moment, second_moment = np.zeros_like(theta), np.zeros_like(theta)
    records = []
    loss, gradient, details = loss0, gradient0, details0
    for iteration in range(config['iterations']+1):
        records.append({'iteration': iteration, 'parameters': theta.tolist(),
                         'objective': loss, 'gradient': gradient.tolist(), **details})
        if iteration == config['iterations']:
            break
        t = iteration+1
        first_moment = config['beta1']*first_moment+(1-config['beta1'])*gradient
        second_moment = config['beta2']*second_moment+(1-config['beta2'])*gradient**2
        unbiased_first = first_moment/(1-config['beta1']**t)
        unbiased_second = second_moment/(1-config['beta2']**t)
        theta = theta-config['learning_rate']*unbiased_first/(
            np.sqrt(unbiased_second)+config['epsilon'])
        loss, gradient, details = objective(theta, initial, state, grid, steps,
                                            teacher_boundaries, teacher_rates)
    gates = {
        'retained_all_initial_plus_30_updates': len(records) == 31,
        'final_objective_below_initial': records[-1]['objective'] < records[0]['objective'],
        'full_objective_gradient_fd': max(row['absolute_error'] for row in fd_records) < 2e-7,
        'mass_positive_guard_at_every_iterate': all(
            record['physical_diagnostics']['max_mass_error'] < 2e-11
            and record['physical_diagnostics']['minimum_active_or_age_mass'] >= 0
            and record['physical_diagnostics']['minimum_guard_gap'] > 0 for record in records)}
    return {'scope': 'One synthetic full-trajectory training demonstration with no holdout, classification or generalization claim.',
            'all_gates_passed': bool(all(gates.values())),
            'gates': {key: bool(value) for key, value in gates.items()},
            'teacher': {'parameters': [float(teacher.weights[0, 0]), float(teacher.weights[1, 1]),
                                      float(teacher.boundary_weights[1, 0])],
                        'boundary_trajectory': teacher_boundaries.tolist(),
                        'emitted_rate_trajectory': teacher_rates.tolist()},
            'objective_gradient_checks': fd_records,
            'initial_objective': records[0]['objective'], 'final_objective': records[-1]['objective'],
            'final_over_initial': records[-1]['objective']/records[0]['objective'],
            'selected_iteration': 30, 'selection': 'Final prescribed iterate, not minimum loss.',
            'all_iterates': records,
            'source_sha256': source_identity(['train_synthetic.py']),
            'wall_seconds': time.perf_counter()-started}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default=str(DIRECTORY/'TRAINING.json'))
    arguments = parser.parse_args()
    result = train()
    save_receipt(arguments.output, result)
    print({'all_gates_passed': result['all_gates_passed'], 'gates': result['gates'],
           'initial_objective': result['initial_objective'],
           'final_objective': result['final_objective'],
           'final_over_initial': result['final_over_initial'],
           'wall_seconds': result['wall_seconds']})
