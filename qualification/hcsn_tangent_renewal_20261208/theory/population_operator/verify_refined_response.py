"""Fine-grid renewal response using exact discrete age elimination.

This is a frequency-domain solve of the same complete linearized discrete map.
It is not a time-domain finite-state closure: every refractory bin is recovered
and checked against the original full JVP. Two tridiagonal right-hand sides
plus a scalar Sherman-Morrison correction replace a dense probability matrix.
"""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.linalg import solve_banded

from finite_volume import (
    Grid, Parameters, ParameterTangent, State, boundary_from_coordinate,
    stationary_state, step_jvp,
)
from verify_branch_response import continuum_response
from verify_renewal_response import flatten_probability


ROOT = Path(__file__).resolve().parent


def matrix_action(cache, vector):
    out = cache.diagonal[0]*vector
    out[1:] += cache.lower[0]*vector[:-1]
    out[:-1] += cache.upper[0]*vector[1:]
    return out


def shape_inputs(boundary, cells, ages):
    grid = Grid(cells=cells, delay_steps=ages, dt=1.755/ages,
                upper=1., reset=.9, lower_guard=-2., upper_guard=.8)
    p = Parameters([1.], [1.], [boundary], [[0.]])
    stationary, fixed = stationary_state([boundary], p, grid)
    p.baseline = fixed['controller_baseline']
    _, mobility = boundary_from_coordinate(stationary.coordinate, grid)
    dp = ParameterTangent.zeros(p)
    tangent_old = State.zeros_like(stationary)
    tangent_old.coordinate[0] = 1/mobility[0]
    _, _, old_input, _, cache = step_jvp(
        stationary, tangent_old, p, dp, grid,
        forcing_tangent=np.array([1-1/(grid.dt*mobility[0])]))
    _, _, new_input, _, _ = step_jvp(
        stationary, State.zeros_like(stationary), p, dp, grid,
        forcing_tangent=np.array([1/(grid.dt*mobility[0])]))
    if (np.max(abs(old_input.refractory[0, 1:])) > 1e-14
            or np.max(abs(new_input.refractory[0, 1:])) > 1e-14):
        raise ArithmeticError('Shape perturbation unexpectedly enters a nonzero age bin.')
    return grid, p, stationary, fixed, old_input, new_input, cache


def check_full_jvp(grid, p, stationary, probability, g_old, g_new, z):
    dp = ParameterTangent.zeros(p)
    F_action = np.zeros_like(probability)
    for scalar, part in [(1., probability.real), (1j, probability.imag)]:
        direction = State(part[:grid.cells][None, :], part[grid.cells:][None, :], [0.])
        _, _, after, _, _ = step_jvp(stationary, direction, p, dp, grid)
        F_action += scalar*flatten_probability(after)
    rhs = flatten_probability(g_old)+z*flatten_probability(g_new)
    residual = z*probability-F_action-rhs
    return float(abs(residual).max())


def response_grid(boundary, cells, ages, frequencies):
    grid, p, stationary, fixed, old_shape, new_shape, cache = shape_inputs(
        boundary, cells, ages)
    exit_rate = cache.exit_rate[0]
    alpha = grid.dt*exit_rate
    source = cache.source[0]
    Z = grid.upper-boundary
    exit_shape_derivative = 4/(Z**3*grid.h**2)
    rows = []
    for frequency in frequencies:
        z = np.exp(1j*frequency*grid.dt)
        g_active = old_shape.active[0]+z*new_shape.active[0]
        g_age_zero = old_shape.refractory[0, 0]+z*new_shape.refractory[0, 0]
        # Emission shape contribution beyond alpha times the new activity.
        zeta = g_age_zero-alpha*g_active[0]
        right = matrix_action(cache, g_active)+source*zeta*z**(-ages)
        rank_one_column = source*alpha*z**(-(ages-1))
        # T=z*K-I, where K=I-dt*A is the actual frozen implicit matrix.
        band = np.zeros((3, cells), dtype=complex)
        band[0, 1:] = z*cache.upper[0]
        band[1] = z*cache.diagonal[0]-1
        band[2, :-1] = z*cache.lower[0]
        solved = solve_banded((1, 1), band, np.column_stack([right, rank_one_column]),
                              check_finite=False)
        w, v = solved[:, 0], solved[:, 1]
        denominator = 1-v[0]
        active = w+v*w[0]/denominator
        first_age = alpha*active[0]+zeta/z
        age = first_age*z**(-np.arange(ages))
        probability = np.concatenate([active, age])
        discrete = exit_rate*active[0]+exit_shape_derivative*stationary.active[0, 0]
        exact, continuum_denominator, exact_rate = continuum_response(frequency, boundary)
        residual = check_full_jvp(grid, p, stationary, probability, old_shape, new_shape, z)
        rows.append({
            'frequency': frequency,
            'discrete_chi': [float(discrete.real), float(discrete.imag)],
            'continuum_chi': [float(exact.real), float(exact.imag)],
            'absolute_error': float(abs(discrete-exact)),
            'relative_error': float(abs(discrete-exact)/abs(exact)),
            'continuum_renewal_denominator_modulus': float(abs(continuum_denominator)),
            'discrete_rank_one_denominator_modulus': float(abs(denominator)),
            'full_original_JVP_resolvent_residual': residual,
            'reconstructed_age_bins': ages,
            'full_probability_tangent_total_mass': float(abs(probability.sum())),
        })
    return {
        'boundary': boundary, 'grid': asdict(grid),
        'activity_and_age_dimension': cells+ages,
        'method': 'Two tridiagonal RHS and exact rank-one correction; all age bins reconstructed',
        'stationary_rate': float(fixed['rate'][0]),
        'exact_stationary_rate': exact_rate,
        'responses': rows,
    }


def run(output):
    start = time.perf_counter()
    dense_path = ROOT/'BRANCH_RESPONSE.json'
    dense_reference = json.loads(dense_path.read_text())
    frequencies = dense_reference['frequencies']
    levels = [(256, 312), (512, 624), (1024, 1248), (2048, 2496)]
    branches = []
    dense_errors = []
    for branch_reference in dense_reference['branches']:
        boundary = branch_reference['boundary']
        rows = [response_grid(boundary, cells, ages, frequencies) for cells, ages in levels]
        for actual, reference in zip(rows[0]['responses'], branch_reference['rows'][-1]['responses']):
            actual_chi = complex(*actual['discrete_chi'])
            reference_chi = complex(*reference['discrete_chi'])
            dense_errors.append(abs(actual_chi-reference_chi))
        orders = {}
        for frequency_index, frequency in enumerate(frequencies):
            errors = [row['responses'][frequency_index]['absolute_error'] for row in rows]
            orders[str(frequency)] = [float(np.log2(a/b)) for a, b in zip(errors, errors[1:])]
        branches.append({'boundary': boundary, 'rows': rows, 'refinement_orders': orders})
    every_response = [response for branch in branches for row in branch['rows']
                      for response in row['responses']]
    gates = {
        'independent_full_dense_match': max(dense_errors) < 1e-8,
        'original_JVP_resolvent_residual': max(row['full_original_JVP_resolvent_residual']
                                              for row in every_response) < 1e-8,
        'zero_mass_response': max(row['full_probability_tangent_total_mass']
                                  for row in every_response) < 1e-7,
        'every_refinement_decreases_error': all(
            all(order > 0 for order in values) for branch in branches
            for values in branch['refinement_orders'].values()),
        'finest_all_points_below_one_percent': all(
            response['relative_error'] < .01 for branch in branches
            for response in branch['rows'][-1]['responses']),
    }
    result = {
        'scope': 'Fine-grid consistency study of the same full discrete renewal map at the two outer boundaries, including its narrow high-branch frequency response. Exact frequency-domain elimination is not a finite time-domain state closure.',
        'dense_reference_sha256': hashlib.sha256(dense_path.read_bytes()).hexdigest(),
        'maximum_dense_reference_error': float(max(dense_errors)),
        'frequencies': frequencies, 'branches': branches,
        'gates': gates, 'all_gates_passed': all(gates.values()),
        'verification_wall_seconds': time.perf_counter()-start,
        'source_sha256': {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
                          for name in ['finite_volume.py', 'verify_renewal_response.py',
                                       'verify_branch_response.py', 'verify_refined_response.py']},
    }
    output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({
        'dense_match_error': result['maximum_dense_reference_error'],
        'branches': [{
            'boundary': branch['boundary'], 'orders': branch['refinement_orders'],
            'finest_relative_errors': [response['relative_error']
                                      for response in branch['rows'][-1]['responses']],
        } for branch in branches], 'gates': gates,
        'verification_wall_seconds': result['verification_wall_seconds'],
    }, indent=2))
    if not all(gates.values()):
        raise ArithmeticError('Refined renewal check failed; outcome retained.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT/'REFINED_RESPONSE.json')
    arguments = parser.parse_args()
    run(arguments.output)
