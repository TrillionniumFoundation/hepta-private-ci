"""Precommitted synthetic multi-step population-network training demonstration.

This learns three network weights through all density, age, and moving-boundary
steps.  The same-scheme synthetic teacher is deliberately labelled as such.
The independent PDE references are in verify_population.py, not this experiment.
"""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from finite_volume import (
    Grid, Parameters, State, boundary_from_coordinate, coordinate_from_boundary,
    rollout, rollout_vjp,
)


ROOT = Path(__file__).resolve().parent


def source_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_parameters(theta, protocol):
    weights = np.diag(theta[:2])
    boundary_weights = np.zeros((2, 2))
    boundary_weights[1, 0] = theta[2]
    return Parameters(protocol['diffusion'], protocol['controller_time'],
                      protocol['baseline'], weights, boundary_weights)


def fixed_inputs(protocol):
    grid = Grid(**protocol['grid'])
    edges = np.linspace(0, 1, grid.cells+1)
    cell_mass = np.cos(np.pi*edges[:-1]/2)-np.cos(np.pi*edges[1:]/2)
    active_mass = protocol['initial_state']['active_mass']
    activity = np.repeat((active_mass*cell_mass)[None, :], 2, axis=0)
    refractory = np.full((2, grid.delay_steps),
                         protocol['initial_state']['refractory_mass']/grid.delay_steps)
    coordinate = coordinate_from_boundary(protocol['initial_state']['boundaries'], grid)
    initial = State(activity, refractory, coordinate)
    times = np.arange(protocol['steps'])*grid.dt
    forcing = np.column_stack((
        .12*np.sin(2*np.pi*times/.6)+.05*np.cos(2*np.pi*times/.23),
        .08*np.cos(2*np.pi*times/.7)))
    return grid, initial, forcing


def invariants(initial, tape, grid):
    masses = initial.mass()
    return {
        'maximum_mass_error': max(float(abs(c.new.mass()-masses).max()) for c in tape),
        'minimum_active_mass': min(float(c.new.active.min()) for c in tape),
        'minimum_refractory_mass': min(float(c.new.refractory.min()) for c in tape),
        'minimum_guard_gap': min(float(np.minimum(c.boundary_new-grid.lower_guard,
                                                  grid.upper_guard-c.boundary_new).min())
                                 for c in tape),
        'minimum_reset_gap': min(float((grid.reset-c.boundary_new).min()) for c in tape),
    }


def trajectory(theta, protocol, grid, initial, forcing):
    p = make_parameters(theta, protocol)
    final, emitted, tape = rollout(initial, p, grid, protocol['steps'],
                                  forcing, retain_tape=True)
    boundaries = np.array([c.boundary_new for c in tape])
    return p, final, emitted, boundaries, tape


def objective(theta, protocol, grid, initial, forcing, target_b, target_flux,
              need_gradient=True):
    p, final, emitted, boundaries, tape = trajectory(
        theta, protocol, grid, initial, forcing)
    delta_b = boundaries-target_b
    delta_flux = emitted/grid.dt-target_flux
    count = protocol['steps']*protocol['units']
    loss_boundary = float(np.sum((delta_b/.1)**2)/(2*count))
    loss_flux = float(np.sum((delta_flux/.5)**2)/(2*count))
    loss = loss_boundary+loss_flux
    gradient = None
    if need_gradient:
        local_bars = []
        for n, cache in enumerate(tape):
            local = State.zeros_like(cache.new)
            local.coordinate = delta_b[n]*cache.mobility_new/(count*.1**2)
            local_bars.append(local)
        emitted_bar = delta_flux/(count*.5**2*grid.dt)
        _, parameter_bar, _ = rollout_vjp(
            tape, p, grid, State.zeros_like(final), emitted_bar, local_bars)
        gradient = np.array([parameter_bar.weights[0, 0],
                             parameter_bar.weights[1, 1],
                             parameter_bar.boundary_weights[1, 0]])
    return loss, gradient, {
        'boundary_loss': loss_boundary,
        'flux_loss': loss_flux,
        'invariants': invariants(initial, tape, grid),
        'boundaries': boundaries,
        'flux': emitted/grid.dt,
    }


def run(output):
    protocol_path = ROOT/'TRAINING_PROTOCOL.json'
    protocol = json.loads(protocol_path.read_text())
    protocol_hash = source_hash(protocol_path)
    grid, initial, forcing = fixed_inputs(protocol)
    teacher_theta = np.array(protocol['teacher_parameters'])
    _, _, teacher_emitted, target_b, teacher_tape = trajectory(
        teacher_theta, protocol, grid, initial, forcing)
    target_flux = teacher_emitted/grid.dt
    theta = np.array(protocol['initial_parameters'])
    t_start = time.perf_counter()
    initial_loss, initial_gradient, first = objective(
        theta, protocol, grid, initial, forcing, target_b, target_flux)
    direction = np.array(protocol['pre_fit_gradient_check']['direction'])
    analytic = float(initial_gradient @ direction)
    finite_differences = []
    for epsilon in protocol['pre_fit_gradient_check']['central_difference_epsilons']:
        plus = objective(theta+epsilon*direction, protocol, grid, initial,
                         forcing, target_b, target_flux, False)[0]
        minus = objective(theta-epsilon*direction, protocol, grid, initial,
                          forcing, target_b, target_flux, False)[0]
        fd = (plus-minus)/(2*epsilon)
        finite_differences.append({'epsilon': epsilon, 'value': fd,
                                   'analytic': analytic, 'absolute_error': abs(fd-analytic)})
    gradient_pass = max(row['absolute_error'] for row in finite_differences) < 1e-7
    result = {
        'scope': protocol['scope'],
        'protocol_sha256_before_optimizer': protocol_hash,
        'grid': asdict(grid),
        'trajectory_steps': protocol['steps'],
        'delay_cycles_crossed': protocol['steps']/grid.delay_steps,
        'trainable_parameter_order': protocol['trainable_parameter_order'],
        'teacher_parameters': teacher_theta.tolist(),
        'initial_parameters': theta.tolist(),
        'initial_loss': initial_loss,
        'initial_gradient': initial_gradient.tolist(),
        'pre_fit_finite_differences': finite_differences,
        'gradient_gate_passed': gradient_pass,
        'teacher_invariants': invariants(initial, teacher_tape, grid),
        'updates': [],
        'source_sha256': {name: source_hash(ROOT/name) for name in
                          ['finite_volume.py', 'train_demonstration.py',
                           'TRAINING_PROTOCOL.json']},
        'implementation': 'Hand-derived full reverse accumulation; transposed implicit solve, density, age history, moving reset and B boundary messages all differentiated.',
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    if not gradient_pass:
        result['failure'] = 'Pre-fit full-objective gradient gate failed; optimizer was not run.'
        output.write_text(json.dumps(result, indent=2)+'\n')
        raise ArithmeticError(result['failure'])
    setting = protocol['optimizer']
    first_moment = np.zeros(3)
    second_moment = np.zeros(3)
    loss, gradient, evaluation = initial_loss, initial_gradient, first
    for update in range(setting['updates']+1):
        result['updates'].append({
            'update': update, 'parameters': theta.tolist(), 'loss': loss,
            'boundary_loss': evaluation['boundary_loss'],
            'flux_loss': evaluation['flux_loss'], 'gradient': gradient.tolist(),
            'invariants': evaluation['invariants'],
        })
        output.write_text(json.dumps(result, indent=2)+'\n')
        if update == setting['updates']:
            break
        number = update+1
        first_moment = setting['beta_1']*first_moment+(1-setting['beta_1'])*gradient
        second_moment = setting['beta_2']*second_moment+(1-setting['beta_2'])*gradient**2
        first_corrected = first_moment/(1-setting['beta_1']**number)
        second_corrected = second_moment/(1-setting['beta_2']**number)
        theta -= setting['learning_rate']*first_corrected/(np.sqrt(second_corrected)
                                                         +setting['epsilon'])
        loss, gradient, evaluation = objective(
            theta, protocol, grid, initial, forcing, target_b, target_flux)
    records = result['updates']
    worst_mass = max(row['invariants']['maximum_mass_error'] for row in records)
    minimum_active = min(row['invariants']['minimum_active_mass'] for row in records)
    minimum_age = min(row['invariants']['minimum_refractory_mass'] for row in records)
    minimum_guard = min(row['invariants']['minimum_guard_gap'] for row in records)
    changes = abs(theta-np.array(protocol['initial_parameters']))
    gates = {
        'loss_decreased_at_final_update': loss < .5*initial_loss,
        'each_W_and_B_weight_changed': bool(np.all(changes > 1e-6)),
        'mass': worst_mass < 1e-10,
        'nonnegative': minimum_active >= 0 and minimum_age >= 0,
        'strict_guard': minimum_guard > 0,
        'protocol_unchanged': protocol_hash == source_hash(protocol_path),
    }
    result.update({
        'final_parameters': theta.tolist(), 'final_loss': loss,
        'final_to_initial_loss_ratio': loss/initial_loss,
        'final_parameter_error_to_teacher': (theta-teacher_theta).tolist(),
        'training_wall_seconds': time.perf_counter()-t_start,
        'wall_time_scope': 'One CPU implementation demonstration including pre-fit finite differences and all updates; not a comparative speed claim.',
        'success_gates': gates, 'all_fixed_gates_passed': all(gates.values()),
        'trajectory': {
            'forcing': forcing.tolist(), 'teacher_boundaries': target_b.tolist(),
            'teacher_flux': target_flux.tolist(),
            'final_boundaries': evaluation['boundaries'].tolist(),
            'final_flux': evaluation['flux'].tolist(),
        },
        'best_checkpoint_substituted': False,
        'mass_renormalization_or_negative_clipping': False,
        'test_data_accessed': False,
    })
    output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({key: result[key] for key in
                      ['initial_loss', 'final_loss', 'final_to_initial_loss_ratio',
                       'final_parameters', 'all_fixed_gates_passed',
                       'training_wall_seconds']}, indent=2))
    if not all(gates.values()):
        raise ArithmeticError('A precommitted demonstration gate failed; outcome retained.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT/'TRAINING_RESULT.json')
    arguments = parser.parse_args()
    run(arguments.output)
