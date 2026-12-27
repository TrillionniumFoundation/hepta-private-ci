"""Execute the prespecified two-channel common-descent trial once."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
import time
import traceback

import numpy as np

from pareto import AlgorithmWork, channel_losses, minimum_norm, train, update
import tangent as tangent_module
from tangent import MovingImplicit, Work, forward, json_value, problem

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
spec = importlib.util.spec_from_file_location('_hcsn_frozen_feasible_meter',
    BASE / 'feasible_target_control_20261227/run.py')
meter_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(meter_module)
Meter = meter_module.Meter


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def qualify(destination):
    started = time.perf_counter()
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((HERE / 'PROTOCOL.json').read_text())
    parent_path, array_path = (BASE / protocol[key] for key in ('parent_qualification', 'parent_arrays'))
    if (digest(parent_path) != protocol['parent_qualification_sha256']
            or digest(array_path) != protocol['parent_arrays_sha256']):
        raise ValueError('Frozen feasible-target evidence changed')
    parent = json.loads(parent_path.read_text())
    sources = dict(parent['source_identities'])
    if not all(digest(BASE / name) == value for name, value in sources.items()):
        raise ValueError('Frozen inherited source or evidence changed')
    for path in [HERE / name for name in ('pareto.py', 'qualify.py', 'PROTOCOL.json', 'THEORY.md', 'README.md')] + [parent_path, array_path]:
        sources[str(path.relative_to(BASE))] = digest(path)
    with np.load(array_path, allow_pickle=False) as arrays:
        inputs, goals, theta = (arrays[key].copy() for key in ('inputs', 'goals', 'initial_theta'))
    work, algorithm_work, checks = Work(), AlgorithmWork(), {}
    tolerance = protocol['numerical_tolerance']
    options = {key: protocol[key] for key in ('armijo', 'max_halvings', 'min_improvement')}
    try:
        with Meter(work, destination) as meter:
            operator = MovingImplicit()
            task = problem(operator, inputs, protocol['initial_state'], protocol['head_rows'], goals,
                           retained_design=protocol['retained_design'])
            meter.role = 'training'
            training_start = time.perf_counter()
            fit = train(task, theta, work, algorithm_work, iterations=protocol['iteration_budget'], **options)
            training_seconds = time.perf_counter()-training_start
            training_work = dict(roles=work.snapshot(), totals=work.totals(),
                root_accounting=work.root_accounting(), algorithm_totals=algorithm_work.totals(),
                elapsed_seconds=training_seconds)
            before, after = fit['initial'], fit['final']
            before_losses, after_losses = channel_losses(task, before), channel_losses(task, after)
            accepted = [row for row in fit['history'] if row['accepted']]
            checks['same_fixed_data_budget'] = inputs.shape == (64, 2) and goals.shape == (64, 2) and theta.shape == (3, 2)
            checks['same_original_initial_theta'] = np.array_equal(theta, np.asarray(protocol['initial_theta']))
            checks['four_free_parameters'] = all(row['free_parameters'] == 4 for row in fit['history'])
            checks['linearizations_separated_from_upper_clip'] = all(row['minimum_upper_branch_distance'] > tolerance for row in fit['history'])
            checks['per_channel_sum_matches_trace'] = max(abs(float(np.sum(before_losses))-before.loss), abs(float(np.sum(after_losses))-after.loss)) <= tolerance
            checks['both_actual_final_losses_do_not_increase'] = bool(np.all(after_losses <= before_losses+tolerance))
            checks['each_accepted_update_decreases_both_channels'] = all(np.all(row['losses_after'] < row['losses_before']) for row in accepted)
            checks['each_accepted_trial_passes_both_actual_gates'] = all(all(row['trials'][-1]['armijo_pass']) and all(row['trials'][-1]['resolved_pass']) for row in accepted)
            checks['accepted_projection_inequalities_resolved'] = all(row['projection_inequality_excess'] <= row['projection_roundoff_tolerance'] and np.all(row['directional_slopes'] < 0) for row in accepted)
            checks['fixed_intercepts_unchanged'] = np.array_equal(theta[-1], fit['theta'][-1])
            checks['training_tangent_columns_accounted'] = training_work['totals']['tangent_columns'] == 64*6*len(fit['history'])

            meter.role = 'retention_replay'
            retained_task = problem(operator, np.zeros((16, 2)), task.initial, task.head,
                                    np.zeros((16, 2)), retained_design=task.retained_design)
            retained_before = forward(retained_task, theta, work, role='retained_before')
            retained_after = forward(retained_task, fit['theta'], work, role='retained_after')
            drift = float(np.max(np.abs(retained_after.states-retained_before.states)))
            leakage = float(np.max(np.abs(task.retained_design @ (fit['theta']-theta))))
            checks['retained_free_trajectory_unchanged'] = drift == 0
            checks['retained_action_unchanged'] = leakage == 0

            algorithm_work.add('opposing_gradients', combinations=1)
            opposing = minimum_norm(np.array([[1., 0.], [-1., 0.]]))
            checks['opposing_gradients_zero_direction'] = opposing['coefficient'] == .5 and opposing['computed_zero'] and opposing['norm_squared'] == 0
            meter.role = 'faulted_derivative_linearization'
            original_local = tangent_module.local_jacobians
            def wrong_observation(*args):
                a, b, observation, slope = original_local(*args)
                return a, b, -observation, slope
            tangent_module.local_jacobians = wrong_observation
            try:
                faulty = forward(task, theta, work, role='faulted_derivative_linearization', linearize=True)
            finally:
                tangent_module.local_jacobians = original_local
            meter.role = 'faulted_derivative_gate'
            negative = update(task, theta, faulty, work, algorithm_work, role='faulted_derivative_gate', **options)
            checks['faulted_tangent_rejected_by_actual_replay'] = (not negative['accepted']
                and negative['reason'] == 'no_acceptable_both_channel_decrease' and len(negative['trials']) > 0
                and np.array_equal(negative['theta'], theta))
            checks['negative_candidate_losses_preserved'] = all('actual_losses' in row or 'reason' in row for row in negative['trials'])
            totals, independent = work.totals(), meter.totals()
            checks['independent_step_root_ledger_matches'] = all(totals[key] == independent[key] for key in ('step_calls', 'completed_steps', 'failed_steps', 'successful_step_root_evaluations'))
            checks['no_unknown_failed_step_roots'] = totals['failed_steps'] == 0
            checks['no_pullback_calls'] = independent['pullback_calls'] == 0
            checks['phase_channel_calls_accounted'] = independent['channel_calls'] == totals['successful_step_root_evaluations']+3*totals['completed_steps']+totals['local_jacobians']
            checks['model_setup_accounted'] = independent['cost_inverse_calls'] == 4 and independent['cost_excess_evaluations'] > 0
            checks['algorithm_combinations_accounted'] = algorithm_work.totals() == dict(gradient_pairs=len(fit['history'])+1, combinations=len(fit['history'])+2)
            checks['no_least_squares_optimizer_calls'] = totals['least_squares_solves'] == 0
    except Exception:
        (destination / 'ABORTED_ALGORITHM_WORK.json').write_text(json.dumps(dict(roles=algorithm_work.roles, totals=algorithm_work.totals()), indent=2)+'\n')
        raise
    checks['source_identities_unchanged'] = all(digest(BASE / name) == value for name, value in sources.items())
    losses_path = np.asarray([before_losses]+[row['losses_after'] for row in accepted])
    weights_path = np.asarray([theta]+[row['theta'] for row in accepted])
    np.savez_compressed(destination / 'TRAJECTORIES.npz', inputs=inputs, goals=goals,
        initial_theta=theta, final_theta=fit['theta'], initial_states=before.states,
        final_states=after.states, initial_predictions=before.predictions, final_predictions=after.predictions,
        channel_loss_path=losses_path, weights_path=weights_path,
        mixing_coefficients=np.asarray([row.get('coefficient', np.nan) for row in fit['history']]),
        retained_before=retained_before.states, retained_after=retained_after.states)
    loss_summary = {name: dict(before=float(before_losses[i]), after=float(after_losses[i]),
        improved=bool(after_losses[i] < before_losses[i]), worsened=bool(after_losses[i] > before_losses[i]))
        for i, name in enumerate(('margin', 'Risk'))}
    loss_summary['total'] = dict(before=float(np.sum(before_losses)), after=float(np.sum(after_losses)))
    result = dict(schema='hepta.hcsn.pareto-shared-control.qualification.v1', passed=all(checks.values()),
        pass_meaning='Protocol, per-channel acceptance and accounting checks, including fixed negative controls; does not require an accepted main update or establish global Pareto optimality.',
        checks={key: bool(value) for key, value in checks.items()}, source_identities=sources,
        environment=dict(python=platform.python_version(), numpy=np.__version__), protocol=protocol,
        operator=operator.configuration(), problem_identity=task.identity, channel_losses=loss_summary,
        accepted_updates=fit['accepted_updates'], training_history=json_value(fit['history']),
        negative_controls=dict(opposing_gradients=json_value(opposing), faulted_derivative=json_value(negative)),
        initial_theta=theta.tolist(), final_theta=fit['theta'].tolist(),
        retention=dict(zero_input_steps=16, state_drift=drift, raw_action_leakage=leakage),
        training_work=training_work, complete_work=dict(roles=work.snapshot(), totals=totals,
            root_accounting=work.root_accounting(), algorithm_roles=algorithm_work.roles,
            algorithm_totals=algorithm_work.totals(), independent_roles=dict(meter.roles),
            independent_totals=independent, elapsed_seconds=time.perf_counter()-started),
        artifacts=dict(trajectories_sha256=digest(destination / 'TRAJECTORIES.npz')),
        scope=['Known two-objective minimum-norm gradient combination in retained parameter coordinates, not representation-level MGDA upper-bound approximation.',
            'Uses analytic forward derivatives. Zero VJP does not mean gradient-free training.',
            'Two actual Armijo and resolved-decrease conditions protect the recorded channels; failed search makes no update.',
            'A zero exact gradient combination is only first-order Pareto stationarity on the retained affine subspace.',
            'No global NDU/optimality, real-data, generalization, speed or multimodal superiority claim.',
            'Binary64 root and derivative diagnostics do not establish a new interval enclosure.'])
    (destination / 'QUALIFICATION.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    existed = args.out.exists()
    try:
        result = qualify(args.out)
    except Exception as error:
        if not existed and args.out.is_dir() and not (args.out / 'QUALIFICATION.json').exists():
            (args.out / 'FAILURE.json').write_text(json.dumps(dict(error=str(error), traceback=traceback.format_exc()), indent=2)+'\n')
        raise
    print(json.dumps(dict(passed=result['passed'], checks=len(result['checks']),
        channel_losses=result['channel_losses'], accepted_updates=result['accepted_updates'],
        coefficients=[row.get('coefficient') for row in result['training_history']],
        accepted_alphas=[row.get('alpha') for row in result['training_history']],
        negative_rejection=result['negative_controls']['faulted_derivative']['reason'],
        complete_work=result['complete_work']['totals']), indent=2))
