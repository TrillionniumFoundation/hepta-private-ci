"""Post-hoc algebraic diagnostic; never imports or runs the population model."""
import argparse
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import time

import numpy as np

HERE = Path(__file__).resolve().parent


def rational(value):
    return Fraction(str(value))


def audit():
    started = time.perf_counter()
    protocol = json.loads((HERE/'PROTOCOL.json').read_text())
    for name, expected in protocol['inputs'].items():
        if hashlib.sha256((HERE/name).read_bytes()).hexdigest() != expected:
            raise RuntimeError('A frozen diagnostic input changed: '+name)
    source = HERE.parent/'delayed_population_operator'
    experiment = json.loads((source/'PROTOCOL.json').read_text())
    training = json.loads((source/'TRAINING.json').read_text())
    validation = json.loads((source/'VALIDATION.json').read_text())
    g, p = experiment['grid'], experiment['parameters']
    initial_b = np.asarray(p['initial_boundary'])
    boundary = np.vstack([initial_b, training['teacher']['boundary_trajectory']])
    rates = np.asarray(training['teacher']['emitted_rate_trajectory'])
    tau, D = np.asarray(p['controller_time']), np.asarray(p['diffusion'])
    baseline = np.asarray(validation['fixed_baseline'])
    dt, K, h = g['dt'], g['transmission_steps'], 1/g['cells']
    steps, units = rates.shape
    if units != 2 or boundary.shape != (steps+1, units):
        raise ValueError('The diagnostic is for the frozen two-population trajectory.')
    if not np.all(np.isfinite(boundary)) or not np.all(np.isfinite(rates)):
        raise ValueError('Recorded target arrays must be finite.')
    if np.any(boundary <= g['lower_guard']) or np.any(boundary >= g['upper_guard']):
        raise ValueError('Recorded boundaries must lie inside the known guard.')
    q = np.log((boundary-g['lower_guard'])/(g['upper_guard']-boundary))
    physical_d = g['refractory_steps']*dt
    initial_rate = 1/(physical_d+((g['upper']-initial_b)**2
                                  -(g['upper']-g['reset'])**2)/(2*D))
    first_cell_width = (g['upper']-initial_b)*h
    if np.any(first_cell_width > g['reset']-initial_b):
        raise ValueError('Initial first cell must lie below reset.')
    first_cell_mass = initial_rate/D*.5*first_cell_width**2
    flux = np.empty_like(boundary)
    flux[0] = 2*D/((g['upper']-initial_b)**2*h**2)*first_cell_mass
    midpoint_gap = g['upper']-.5*(boundary[:-1]+boundary[1:])
    endpoint_gap = g['upper']-boundary[1:]
    flux[1:] = rates*(midpoint_gap/endpoint_gap)**2
    history = np.repeat(initial_rate[:, None], K, axis=1)
    delayed = np.asarray([history[:, K-1-n] if n < K else flux[n-K]
                          for n in range(steps)])
    rhs = tau[None, :]*np.diff(q, axis=0)/dt+boundary[:-1]-baseline[None, :]
    design = np.zeros((steps*2, 3))
    design[0::2, 0] = delayed[:, 0]
    design[1::2, 1] = delayed[:, 1]
    design[1::2, 2] = boundary[:-1, 0]
    response = rhs.reshape(-1)
    singular = np.linalg.svd(design, full_matrices=False, compute_uv=False)
    rank = int(np.sum(singular > 1e-12*singular[0]))
    condition = float(singular[0]/singular[-1])
    recovered, least_squares_residuals, solver_rank, solver_singular = np.linalg.lstsq(
        design, response, rcond=1e-12)
    residual = design@recovered-response

    # Teacher coefficients are consulted only after the construction and solve.
    teacher = np.asarray(training['teacher']['parameters'])
    frozen_adam_final = np.asarray(training['all_iterates'][-1]['parameters'])
    adam_residual = design@frozen_adam_final-response
    minor = design[[0, 1, 3], :]
    minor_formula = initial_rate[0]*initial_rate[1]*(boundary[1, 0]-boundary[0, 0])
    determinant = float(np.linalg.det(minor))

    # Independent exact arithmetic checks the physical parameter correspondence.
    rdt, rL, ra = rational(dt), rational(g['upper']), rational(g['reset'])
    rd = g['refractory_steps']*rdt
    rb = [rational(value) for value in p['initial_boundary']]
    rD = [rational(value) for value in p['diffusion']]
    rtau = [rational(value) for value in p['controller_time']]
    rrate = [1/(rd+((rL-rb[i])**2-(rL-ra)**2)/(2*rD[i])) for i in range(2)]
    rW = [[rational(value) for value in row] for row in p['initial_weights']]
    rB = [[rational(value) for value in row] for row in p['initial_boundary_weights']]
    rbaseline = [rb[i]-sum(rW[i][j]*rrate[j]+rB[i][j]*rb[j] for j in range(2))
                 for i in range(2)]
    rteacher_w0 = rational(training['teacher']['parameters'][0])
    first_q_increment = rdt/rtau[0]*(rbaseline[0]+rteacher_w0*rrate[0]-rb[0])
    baseline_error = float(np.max(np.abs(baseline-np.asarray([float(x) for x in rbaseline]))))
    flux0_error = float(np.max(np.abs(flux[0]-np.asarray(validation['initial_numerical_flux']))))
    increment_error = abs(float(q[1, 0]-q[0, 0])-float(first_q_increment))
    columns = design[:, 1:]
    cosine = float(np.dot(columns[:, 0], columns[:, 1])
                   /(np.linalg.norm(columns[:, 0])*np.linalg.norm(columns[:, 1])))
    gates = {
        'input_hashes_match': True,
        'rank_three': rank == int(solver_rank) == 3,
        'single_least_squares_recovers_teacher': float(np.max(np.abs(recovered-teacher))) < 1e-9,
        'controller_residual_small': float(np.max(np.abs(residual))) < 1e-10,
        'positive_three_row_minor': determinant > 0 and minor_formula > 0,
        'exact_rational_rates': rrate == [Fraction(10, 27), Fraction(40, 63)],
        'exact_rational_baseline': rbaseline == [Fraction(-37, 270), Fraction(-169, 4200)],
        'baseline_matches_saved_experiment': baseline_error < 1e-15,
        'initial_flux_matches_saved_state': flux0_error < 1e-15,
        'exact_first_step_increment': first_q_increment == Fraction(1, 540),
        'recorded_first_step_matches_increment': increment_error < 1e-13}
    return {
        'status': protocol['status'], 'scope': protocol['scope'],
        'all_checks_passed': bool(all(gates.values())),
        'checks': {key: bool(value) for key, value in gates.items()},
        'matrix_shape': list(design.shape), 'rank': rank,
        'relative_rank_threshold': 1e-12, 'singular_values': singular.tolist(),
        'two_norm_condition_number': condition,
        'column_norms': np.linalg.norm(design, axis=0).tolist(),
        'unit1_design_column_cosine': cosine,
        'single_least_squares': {'recovered_order_W00_W11_B10': recovered.tolist(),
            'recorded_teacher': teacher.tolist(),
            'maximum_parameter_absolute_error': float(np.max(np.abs(recovered-teacher))),
            'residual_max_absolute': float(np.max(np.abs(residual))),
            'residual_rms': float(np.sqrt(np.mean(residual**2))),
            'residual_sum_squares_from_solver': least_squares_residuals.tolist(),
            'solver_rank': int(solver_rank), 'solver_singular_values': solver_singular.tolist()},
        'frozen_Adam_final_no_new_fit': {'parameters': frozen_adam_final.tolist(),
            'controller_residual_max_absolute': float(np.max(np.abs(adam_residual))),
            'controller_residual_rms': float(np.sqrt(np.mean(adam_residual**2))),
            'original_trajectory_loss': training['final_objective']},
        'analytic_rank_witness': {'rows': [0, 1, 3], 'matrix': minor.tolist(),
            'determinant': determinant, 'Phi0_Phi1_boundary_increment': float(minor_formula),
            'determinant_formula_absolute_difference': abs(determinant-float(minor_formula)),
            'initial_rates_exact': [str(x) for x in rrate],
            'baseline_exact': [str(x) for x in rbaseline],
            'first_unit_initial_q_exact': 'log(19/9)',
            'first_unit_first_q_increment_exact': str(first_q_increment),
            'recorded_q_increment_absolute_error': increment_error,
            'initial_first_cell_mass': first_cell_mass.tolist(),
            'initial_flux_matches_recorded_max_error': flux0_error,
            'baseline_matches_recorded_max_error': baseline_error},
        'complete_reconstruction': {'physical_boundary_including_initial': boundary.tolist(),
            'coordinate_including_initial': q.tolist(), 'endpoint_flux_including_initial': flux.tolist(),
            'controller_delayed_flux': delayed.tolist(), 'design_matrix': design.tolist(),
            'controller_rhs': response.tolist()},
        'interpretation': 'The exact full boundary/emitted-rate observation map is injective for these three unknown masked controller entries with all other declared quantities fixed. The frozen 30-step Adam trajectory did not recover its unique exact zero-error parameter. This does not prove optimizer convergence, identify the cause of finite-iteration failure, or extend to label-only/partial-observation or general parameter settings.',
        'no_population_model_import_or_execution': True,
        'number_of_least_squares_calls': 1,
        'number_of_new_training_runs': 0,
        'source_sha256': {'PROTOCOL.json': hashlib.sha256((HERE/'PROTOCOL.json').read_bytes()).hexdigest(),
                          'audit_identifiability.py': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                          **protocol['inputs']},
        'numpy_version': np.__version__, 'wall_seconds': time.perf_counter()-started}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default=str(HERE/'RESULTS.json'))
    arguments = parser.parse_args()
    output = Path(arguments.output)
    if output.exists():
        raise FileExistsError('Refusing to overwrite the post-hoc diagnostic receipt.')
    result = audit()
    output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+'\n')
    print({key: result[key] for key in ['all_checks_passed', 'rank', 'singular_values',
                                       'two_norm_condition_number', 'single_least_squares',
                                       'wall_seconds']})
