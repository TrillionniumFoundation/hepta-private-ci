"""Explore direct controller compilation without changing the frozen BP study."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

from compile_controller import compile_controller


ROOT = Path(__file__).resolve().parent
POPULATION = ROOT.parent/'population_operator'
sys.path.insert(0, str(POPULATION))
from train_demonstration import fixed_inputs, invariants, trajectory


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(output):
    start = time.perf_counter()
    bp_result_path = POPULATION/'TRAINING_RESULT.json'
    bp_protocol_path = POPULATION/'TRAINING_PROTOCOL.json'
    fixed_result_hash = digest(bp_result_path)
    fixed_protocol_hash = digest(bp_protocol_path)
    result_bp = json.loads(bp_result_path.read_text())
    protocol = json.loads(bp_protocol_path.read_text())
    record_loading_seconds = time.perf_counter()-start
    grid, initial, forcing = fixed_inputs(protocol)
    observed_b = np.array(result_bp['trajectory']['teacher_boundaries'])
    observed_flux = np.array(result_bp['trajectory']['teacher_flux'])

    observation = {
        'scope': 'Public full trajectory observations for exploratory supervised controller compilation',
        'boundary_after': observed_b.tolist(), 'emitted_flux': observed_flux.tolist(),
        'forcing': result_bp['trajectory']['forcing'],
        'initial_boundary': protocol['initial_state']['boundaries'],
        'controller_time': protocol['controller_time'], 'baseline': protocol['baseline'],
        'dt': grid.dt, 'upper': grid.upper, 'lower_guard': grid.lower_guard,
        'upper_guard': grid.upper_guard,
        'topology': 'Unknown W00, W11, B10 only; all other W and B entries fixed zero',
        'source_target_sha256': fixed_result_hash,
    }
    input_path = ROOT/'PROGRAMMING_INPUT.json'
    input_path.write_text(json.dumps(observation, indent=2)+'\n')

    # Regeneration is a separately timed audit, not information given to compiler.
    start = time.perf_counter()
    teacher_theta = np.array(protocol['teacher_parameters'])
    _, _, generated_emissions, generated_b, teacher_tape = trajectory(
        teacher_theta, protocol, grid, initial, forcing)
    teacher_regeneration_seconds = time.perf_counter()-start
    generated_flux = generated_emissions/grid.dt
    source_b_error = float(abs(generated_b-observed_b).max())
    source_flux_error = float(abs(generated_flux-observed_flux).max())

    # Only this observation dictionary crosses the compiler API boundary.
    compiled = compile_controller(observation)
    compiled_theta = np.array(compiled['compiled_parameters'])
    true_old_flux = np.array([c.flux_old for c in teacher_tape])[1:]
    timing_correction_error = float(abs(
        np.array(compiled['controller_flux_reconstructed'])-true_old_flux).max())

    start = time.perf_counter()
    _, _, emitted, b_after, tape = trajectory(
        compiled_theta, protocol, grid, initial, forcing)
    full_forward_seconds = time.perf_counter()-start
    flux_after = emitted/grid.dt
    invariant_result = invariants(initial, tape, grid)
    maximum_boundary_error = float(abs(b_after-observed_b).max())
    maximum_flux_error = float(abs(flux_after-observed_flux).max())
    maximum_parameter_error = float(abs(compiled_theta-teacher_theta).max())
    replay_loss = float(np.mean(((b_after-observed_b)/.1)**2)/2
                        +np.mean(((flux_after-observed_flux)/.5)**2)/2)
    gates = {
        'rank_3': compiled['rank'] == 3,
        'frozen_target_reproduced': max(source_b_error, source_flux_error) < 1e-12,
        'correct_old_flux_reconstruction': timing_correction_error < 1e-12,
        'parameter_recovery': maximum_parameter_error < 1e-8,
        'full_trajectory_replay': max(maximum_boundary_error, maximum_flux_error) < 1e-10,
        'mass': invariant_result['maximum_mass_error'] < 1e-10,
        'nonnegative': (invariant_result['minimum_active_mass'] >= 0
                        and invariant_result['minimum_refractory_mass'] >= 0),
        'guard': invariant_result['minimum_guard_gap'] > 0,
        'frozen_BP_result_unchanged': digest(bp_result_path) == fixed_result_hash,
        'frozen_BP_protocol_unchanged': digest(bp_protocol_path) == fixed_protocol_hash,
    }
    result = {
        'study_type': 'Exploratory constructive system identification after observing the BP demonstration',
        'scope': 'Full trajectory supervised algebraic operator compiler; not strict WeightCode or terminal-label training',
        'compilation': compiled,
        'teacher_parameters_for_validation_only': teacher_theta.tolist(),
        'maximum_parameter_error': maximum_parameter_error,
        'frozen_target_regeneration': {
            'maximum_boundary_error': source_b_error,
            'maximum_emitted_flux_error': source_flux_error,
            'maximum_reconstructed_controller_flux_error': timing_correction_error,
        },
        'replay': {
            'maximum_boundary_error': maximum_boundary_error,
            'maximum_emitted_flux_error': maximum_flux_error,
            'same_trajectory_loss_as_BP_protocol': replay_loss,
            'invariants': invariant_result,
        },
        'separate_costs_seconds': {
            'read_existing_target_and_protocol': record_loading_seconds,
            'one_complete_teacher_regeneration': teacher_regeneration_seconds,
            'one_compilation_including_flux_reconstruction_and_rank_diagnostics':
                compiled['compile_wall_seconds'],
            'one_complete_population_forward_verification': full_forward_seconds,
        },
        'timing_scope': 'Single-run illustrative CPU wall times; no repeated timing distribution, quality-equivalent general learning comparison, or claim that complete target trajectories are free.',
        'prior_BP_result': {
            'initial_loss': result_bp['initial_loss'],
            'final_loss': result_bp['final_loss'],
            'updates': 30,
            'final_parameters': result_bp['final_parameters'],
            'reported_wall_seconds': result_bp['training_wall_seconds'],
            'wall_time_scope': result_bp['wall_time_scope'],
            'changed': False,
        },
        'success_gates': gates, 'all_gates_passed': all(gates.values()),
        'source_sha256': {
            'EXPLORATORY_PROTOCOL.json': digest(ROOT/'EXPLORATORY_PROTOCOL.json'),
            'PROGRAMMING_INPUT.json': digest(input_path),
            'compile_controller.py': digest(ROOT/'compile_controller.py'),
            'verify_programming.py': digest(ROOT/'verify_programming.py'),
            '../population_operator/finite_volume.py': digest(POPULATION/'finite_volume.py'),
            '../population_operator/train_demonstration.py': digest(POPULATION/'train_demonstration.py'),
            '../population_operator/TRAINING_PROTOCOL.json': fixed_protocol_hash,
            '../population_operator/TRAINING_RESULT.json': fixed_result_hash,
        },
    }
    output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({
        'compiled_parameters': compiled_theta.tolist(), 'rank': compiled['rank'],
        'singular_values': compiled['singular_values'],
        'condition': compiled['raw_condition_number'],
        'maximum_parameter_error': maximum_parameter_error,
        'replay_boundary_error': maximum_boundary_error,
        'replay_flux_error': maximum_flux_error,
        'costs': result['separate_costs_seconds'], 'all_gates_passed': all(gates.values()),
    }, indent=2))
    if not all(gates.values()):
        raise ArithmeticError('Exploratory compilation gate failed; results retained.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT/'PROGRAMMING_RESULT.json')
    arguments = parser.parse_args()
    run(arguments.output)
