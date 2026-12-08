"""Full renewal frequency-response refinement at both published outer branches.

Uses D=1,L=1,a=.9,d=1.755 and b=-1 or .5, but no closed-loop W/B feedback.
Forcing prescribes a unit physical-boundary perturbation. The measured output
is the controller's old-state instantaneous flux. Every activity and age bin
is retained in the discrete resolvent, including the probability mass mode.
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
from verify_renewal_response import flatten_probability


ROOT = Path(__file__).resolve().parent


def continuum_response(frequency, boundary):
    s = 1j*frequency
    Z, A, D, delay = 1-boundary, .1, 1., 1.755
    rate = 1/(delay+(Z*Z-A*A)/(2*D))
    k = np.sqrt(s/D)
    cycle_transform = np.exp(-s*delay)*np.cosh(k*A)/np.cosh(k*Z)
    denominator = 1-cycle_transform
    chi = rate*k*np.tanh(k*Z)/denominator
    return chi, denominator, rate


def response_at_grid(boundary, cells, ages, frequencies):
    grid = Grid(cells=cells, delay_steps=ages, dt=1.755/ages,
                upper=1., reset=.9, lower_guard=-2., upper_guard=.8)
    p = Parameters([1.], [1.], [boundary], [[0.]])
    stationary, fixed = stationary_state([boundary], p, grid)
    p.baseline = fixed['controller_baseline']
    dp = ParameterTangent.zeros(p)
    dimension = cells+ages
    F = np.empty((dimension, dimension))
    for column in range(dimension):
        tangent = State.zeros_like(stationary)
        if column < cells:
            tangent.active[0, column] = 1
        else:
            tangent.refractory[0, column-cells] = 1
        _, _, following, _, _ = step_jvp(stationary, tangent, p, dp, grid)
        F[:, column] = flatten_probability(following)
    _, mobility = boundary_from_coordinate(stationary.coordinate, grid)
    tangent_old = State.zeros_like(stationary)
    tangent_old.coordinate[0] = 1/mobility[0]
    old_forcing = np.array([1-1/(grid.dt*mobility[0])])
    new_forcing = np.array([1/(grid.dt*mobility[0])])
    _, _, old_effect, _, _ = step_jvp(
        stationary, tangent_old, p, dp, grid, forcing_tangent=old_forcing)
    _, _, new_effect, _, _ = step_jvp(
        stationary, State.zeros_like(stationary), p, dp, grid,
        forcing_tangent=new_forcing)
    g_old = flatten_probability(old_effect)
    g_new = flatten_probability(new_effect)
    Z = grid.upper-boundary
    exit_rate = 2/(Z**2*grid.h**2)
    exit_shape_derivative = 4/(Z**3*grid.h**2)
    responses = []
    for frequency in frequencies:
        z = np.exp(1j*frequency*grid.dt)
        right = g_old+z*g_new
        pencil = z*np.eye(dimension)-F
        activity_age_response = solve(pencil, right, assume_a='gen', check_finite=False)
        discrete = (exit_rate*activity_age_response[0]
                    +exit_shape_derivative*stationary.active[0, 0])
        exact, denominator, exact_rate = continuum_response(frequency, boundary)
        linear_residual = pencil @ activity_age_response-right
        responses.append({
            'frequency': frequency,
            'discrete_chi': [float(discrete.real), float(discrete.imag)],
            'continuum_chi': [float(exact.real), float(exact.imag)],
            'continuum_chi_modulus': float(abs(exact)),
            'absolute_error': float(abs(discrete-exact)),
            'relative_error': float(abs(discrete-exact)/abs(exact)),
            'continuum_renewal_denominator': [float(denominator.real), float(denominator.imag)],
            'continuum_renewal_denominator_modulus': float(abs(denominator)),
            'distance_z_from_mass_eigenvalue': float(abs(z-1)),
            'linear_resolvent_residual': float(abs(linear_residual).max()),
            'probability_tangent_total_mass': float(abs(activity_age_response.sum())),
            'prescribed_physical_boundary_amplitude': 1.,
        })
    return {
        'boundary': boundary, 'grid': asdict(grid),
        'activity_and_age_dimension': dimension,
        'stationary_rate': float(fixed['rate'][0]),
        'exact_stationary_rate': exact_rate,
        'stationary_rate_absolute_error': float(abs(fixed['rate'][0]-exact_rate)),
        'mass_column_error': float(abs(F.sum(axis=0)-1).max()),
        'forcing_total_mass_error': float(max(abs(g_old.sum()), abs(g_new.sum()))),
        'input_physical_boundary_calibration': {
            'old_input_next_boundary': float(mobility[0]*old_effect.coordinate[0]),
            'new_input_next_boundary': float(mobility[0]*new_effect.coordinate[0]),
        },
        'responses': responses,
    }


def run(output):
    start = time.perf_counter()
    frequencies = [.3, 1.71, 3.35, 6.]
    levels = [(32, 39), (64, 78), (128, 156), (256, 312)]
    branches = []
    for boundary in [-1., .5]:
        rows = [response_at_grid(boundary, cells, ages, frequencies)
                for cells, ages in levels]
        orders = {}
        for frequency_index, frequency in enumerate(frequencies):
            errors = [row['responses'][frequency_index]['absolute_error'] for row in rows]
            orders[str(frequency)] = [float(np.log2(a/b)) for a, b in zip(errors, errors[1:])]
        branches.append({'boundary': boundary, 'rows': rows, 'refinement_orders': orders})
    all_rows = [row for branch in branches for row in branch['rows']]
    all_responses = [response for row in all_rows for response in row['responses']]
    gates = {
        'mass_columns': max(row['mass_column_error'] for row in all_rows) < 1e-10,
        'zero_mass_shape_inputs': max(row['forcing_total_mass_error'] for row in all_rows) < 1e-10,
        'physical_boundary_calibration': max(
            max(abs(row['input_physical_boundary_calibration']['old_input_next_boundary']),
                abs(row['input_physical_boundary_calibration']['new_input_next_boundary']-1))
            for row in all_rows) < 1e-12,
        'nonzero_distance_from_mass_eigenvalue': min(
            row['distance_z_from_mass_eigenvalue'] for row in all_responses) > 0,
        'linear_solve_residual': max(row['linear_resolvent_residual']
                                     for row in all_responses) < 1e-10,
        'zero_mass_response': max(row['probability_tangent_total_mass']
                                  for row in all_responses) < 1e-8,
        'final_refinement_error_decreases_at_all_points': all(
            values[-1] > 0 for branch in branches
            for values in branch['refinement_orders'].values()),
    }
    result = {
        'scope': 'Open-loop full-population shape susceptibility, at both original outer boundaries and frequencies including 3.35; finite-grid numerical convergence evidence, not nonlinear closed-loop stability or a uniform spectral theorem.',
        'physical_constants': {'diffusion': 1., 'upper': 1., 'reset': .9, 'delay': 1.755},
        'feedback': {'W': 0., 'B': 0., 'controller_time': 1.,
                     'input': 'Known external forcing calibrates the physical boundary perturbation'},
        'frequency_units': 'radians per model-time unit',
        'frequencies': frequencies,
        'linearization': 'Full discrete JVP on all density and refractory-age masses; (zI-F)^-1(g_old+z*g_new), z=exp(i*omega*dt).',
        'flux_time_level': 'Old-state instantaneous J_n; interval E_n/dt is not used as the measured output.',
        'mass_mode': 'Retained in the probability map; z differs from 1 at every tested nonzero frequency. Response is checked to have zero total probability tangent.',
        'branches': branches, 'gates': gates, 'all_gates_passed': all(gates.values()),
        'verification_wall_seconds': time.perf_counter()-start,
        'source_sha256': {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
                          for name in ['finite_volume.py', 'verify_renewal_response.py',
                                       'verify_branch_response.py']},
    }
    output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({
        'branches': [{
            'boundary': branch['boundary'], 'refinement_orders': branch['refinement_orders'],
            'finest_relative_errors': [row['relative_error']
                                      for row in branch['rows'][-1]['responses']],
            'denominator_moduli': [row['continuum_renewal_denominator_modulus']
                                  for row in branch['rows'][-1]['responses']],
        } for branch in branches], 'gates': gates,
        'verification_wall_seconds': result['verification_wall_seconds'],
    }, indent=2))
    if not all(gates.values()):
        raise ArithmeticError('Branch response verification gate failed; results retained.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT/'BRANCH_RESPONSE.json')
    arguments = parser.parse_args()
    run(arguments.output)
