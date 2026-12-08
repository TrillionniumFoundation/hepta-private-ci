"""Compare the full discrete density/age resolvent with analytic population chi.

No long simulation or fitted transient is used. The discrete map is linearized
by the already verified analytic JVP, including every deterministic-age bin.
Its finite-dimensional resolvent is compared to an independent continuum
closed form, and grid/time refinements test consistency of reset/delay/shape.
"""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.linalg import solve

from finite_volume import (
    Grid, Parameters, ParameterTangent, State, boundary_from_coordinate,
    stationary_state, step_jvp,
)


ROOT = Path(__file__).resolve().parent


def flatten_probability(state):
    return np.concatenate([state.active.ravel(), state.refractory.ravel()])


def continuum_chi(frequency, diffusion, upper, reset, delay, boundary):
    s = 1j*frequency
    Z, A = upper-boundary, upper-reset
    rate = 1/(delay+(Z*Z-A*A)/(2*diffusion))
    k = np.sqrt(s/diffusion)
    return rate*k*np.tanh(k*Z)/(1-np.exp(-s*delay)*np.cosh(k*A)/np.cosh(k*Z))


def discrete_resolvent(grid, frequencies):
    p = Parameters([.7], [1.], [0.], [[0.]])
    stationary, fixed = stationary_state([0.], p, grid)
    p.baseline = fixed['controller_baseline']
    dp = ParameterTangent.zeros(p)
    size = grid.cells+grid.delay_steps
    matrix = np.empty((size, size))
    for column in range(size):
        direction = State.zeros_like(stationary)
        if column < grid.cells:
            direction.active[0, column] = 1
        else:
            direction.refractory[0, column-grid.cells] = 1
        _, _, following, _, _ = step_jvp(stationary, direction, p, dp, grid)
        matrix[:, column] = flatten_probability(following)

    _, mobility = boundary_from_coordinate(stationary.coordinate, grid)
    direction_old = State.zeros_like(stationary)
    direction_old.coordinate[0] = 1/mobility[0]
    # Prescribe boundary perturbations (old,new)=(1,0), then (0,1).
    forcing_old = np.array([1-p.controller_time[0]/(grid.dt*mobility[0])])
    _, _, effect_old, _, _ = step_jvp(
        stationary, direction_old, p, dp, grid, forcing_tangent=forcing_old)
    forcing_new = np.array([p.controller_time[0]/(grid.dt*mobility[0])])
    _, _, effect_new, _, _ = step_jvp(
        stationary, State.zeros_like(stationary), p, dp, grid,
        forcing_tangent=forcing_new)
    old_input = flatten_probability(effect_old)
    new_input = flatten_probability(effect_new)
    boundary_old_check = float(mobility[0]*effect_old.coordinate[0])
    boundary_new_check = float(mobility[0]*effect_new.coordinate[0])
    column_mass_error = float(abs(matrix.sum(axis=0)-1).max())
    input_mass_error = float(max(abs(old_input.sum()), abs(new_input.sum())))
    response_rows = []
    Z = grid.upper
    exit_rate = 2*p.diffusion[0]/(Z*Z*grid.h**2)
    exit_derivative = 4*p.diffusion[0]/(Z**3*grid.h**2)
    for frequency in frequencies:
        z = np.exp(1j*frequency*grid.dt)
        rhs = old_input+z*new_input
        response = solve(z*np.eye(size)-matrix, rhs, assume_a='gen', check_finite=False)
        actual = exit_rate*response[0]+exit_derivative*stationary.active[0, 0]
        expected = continuum_chi(frequency, p.diffusion[0], grid.upper,
                                 grid.reset, grid.delay, 0.)
        error = abs(actual-expected)
        residual = (z*np.eye(size)-matrix) @ response-rhs
        response_rows.append({
            'frequency': frequency,
            'discrete_chi': [float(actual.real), float(actual.imag)],
            'continuum_chi': [float(expected.real), float(expected.imag)],
            'absolute_error': float(error), 'relative_error': float(error/abs(expected)),
            'linear_solve_residual_max': float(abs(residual).max()),
            'probability_tangent_total_mass': float(abs(response.sum())),
        })
    return {
        'grid': asdict(grid), 'complete_probability_state_dimension': size,
        'stationary_rate': float(fixed['rate'][0]),
        'map_column_mass_error': column_mass_error,
        'boundary_input_total_mass_error': input_mass_error,
        'boundary_input_calibration': {'old_input_next_b': boundary_old_check,
                                       'new_input_next_b': boundary_new_check},
        'responses': response_rows,
    }


def run(output):
    start = time.perf_counter()
    frequencies = [.3, 1.2, 3.]
    rows = []
    for cells, ages in [(16, 10), (32, 20), (64, 40), (128, 80)]:
        grid = Grid(cells=cells, delay_steps=ages, dt=.4/ages,
                    reset=.6, lower_guard=-.2, upper_guard=.4)
        rows.append(discrete_resolvent(grid, frequencies))
    orders = {}
    for index, frequency in enumerate(frequencies):
        errors = [row['responses'][index]['absolute_error'] for row in rows]
        orders[str(frequency)] = [float(np.log2(a/b)) for a, b in zip(errors, errors[1:])]
    gates = {
        'mass_columns': max(row['map_column_mass_error'] for row in rows) < 1e-10,
        'boundary_inputs_zero_mass': max(row['boundary_input_total_mass_error']
                                        for row in rows) < 1e-10,
        'every_frequency_error_decreases': all(
            all(v > 0 for v in orders[str(frequency)]) for frequency in frequencies),
        'last_refinement_order_at_least_point_8': all(
            orders[str(frequency)][-1] > .8 for frequency in frequencies),
        'finest_relative_error_below_2_percent': all(
            response['relative_error'] < .02 for response in rows[-1]['responses']),
        'resolvent_solves': max(response['linear_solve_residual_max']
                               for row in rows for response in row['responses']) < 1e-10,
        'zero_mass_probability_response': max(response['probability_tangent_total_mass']
            for row in rows for response in row['responses']) < 1e-9,
    }
    result = {
        'scope': 'Discrete complete-population linear response converges to the analytic zero-drift moving-boundary renewal susceptibility at three fixed nonzero frequencies; not a proof of arbitrary nonlinear PDE or gradient convergence.',
        'continuum': {'diffusion': .7, 'upper': 1., 'reset': .6, 'delay': .4,
                       'boundary': 0., 'exact_stationary_rate': 1.},
        'resolvent_equation': '(z I-F) delta_probability=g_old+z*g_new, z=exp(i*omega*dt)',
        'probability_state': 'All activity cell masses and all deterministic-refractory age bin masses',
        'observed_flux': 'Old-state instantaneous physical flux used by the controller, not interval emission divided by dt',
        'frequencies': frequencies, 'rows': rows, 'refinement_orders': orders,
        'gates': gates, 'all_gates_passed': all(gates.values()),
        'verification_wall_seconds': time.perf_counter()-start,
        'source_sha256': {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
                          for name in ['finite_volume.py', 'verify_renewal_response.py']},
    }
    output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({'orders': orders,
                      'finest_relative_errors': [r['relative_error']
                                                for r in rows[-1]['responses']],
                      'gates': gates, 'wall_seconds': result['verification_wall_seconds']},
                     indent=2))
    if not all(gates.values()):
        raise ArithmeticError('Full renewal response check failed; outcome retained.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT/'RENEWAL_RESPONSE.json')
    arguments = parser.parse_args()
    run(arguments.output)
