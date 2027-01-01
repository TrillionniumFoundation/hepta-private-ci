"""Check saved Pareto JSON/NPZ only; never import or evaluate a cell."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np

REPO = Path(__file__).resolve().parents[3]
BASE = REPO / 'tools/hcsn'
MODULE = BASE / 'pareto_shared_control_20261227'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def review(destination):
    receipt = MODULE / 'results/prespecified/QUALIFICATION.json'
    array_file = MODULE / 'results/prespecified/TRAJECTORIES.npz'
    record = json.loads(receipt.read_text())
    protocol = record['protocol']
    sources = {name: digest(BASE / name) == expected for name, expected in record['source_identities'].items()}
    with np.load(array_file, allow_pickle=False) as saved:
        arrays = {name: saved[name].copy() for name in saved.files}
    with np.load(BASE / protocol['parent_arrays'], allow_pickle=False) as saved:
        parent = {name: saved[name].copy() for name in ('inputs', 'goals', 'initial_theta')}
    before = np.sum((arrays['initial_predictions'] - arrays['goals'])**2, axis=0)
    after = np.sum((arrays['final_predictions'] - arrays['goals'])**2, axis=0)
    checks = dict(all_22_sources_match=len(sources) == 22 and all(sources.values()),
        npz_hash_matches_receipt=digest(array_file) == record['artifacts']['trajectories_sha256'],
        parent_json_hash_matches=digest(BASE / protocol['parent_qualification']) == protocol['parent_qualification_sha256'],
        parent_npz_hash_matches=digest(BASE / protocol['parent_arrays']) == protocol['parent_arrays_sha256'],
        same_parent_arrays=all(np.array_equal(arrays[name], parent[name]) for name in parent),
        initial_state_unchanged=np.array_equal(arrays['initial_states'][0], protocol['initial_state']),
        before_sse_matches_json=np.array_equal(before, [record['channel_losses'][key]['before'] for key in ('margin', 'Risk')]),
        after_sse_matches_json=np.array_equal(after, [record['channel_losses'][key]['after'] for key in ('margin', 'Risk')]),
        retained_drift_zero=float(np.max(abs(arrays['retained_after'] - arrays['retained_before']))) == 0,
        intercepts_unchanged=np.array_equal(arrays['initial_theta'][-1], arrays['final_theta'][-1]))
    current, current_loss = arrays['initial_theta'].copy(), before.copy()
    weight_path, loss_path = [current.copy()], [current_loss.copy()]
    errors = dict(baseline_loss=0., armijo_limits=0., candidate_weights=0., slopes=0., declared_leakage=0.)
    trial_checks, contracts = [], []
    retained = np.asarray(protocol['retained_design'])

    def inspect_decision(row, old_theta, old_losses, label):
        old = np.asarray(row['losses_before'])
        errors['baseline_loss'] = max(errors['baseline_loss'], float(np.max(abs(old - old_losses))))
        if 'direction' in row:
            direction = np.asarray(row['direction'])
            slopes = -(np.asarray(row['gradients']) @ np.asarray(row['combination']))
            errors['slopes'] = max(errors['slopes'], float(np.max(abs(slopes - row['directional_slopes']))))
            leakage = float(np.max(abs(retained @ direction)))
            errors['declared_leakage'] = max(errors['declared_leakage'], abs(leakage - row['retained_update_leakage']))
            contracts.append(leakage <= protocol['numerical_tolerance'])
        accepted_positions = []
        for index, trial in enumerate(row['trials']):
            flags = [trial['alpha'] == 2.**(-index)]
            if 'actual_losses' in trial:
                actual = np.asarray(trial['actual_losses'])
                limits = old + protocol['armijo']*trial['alpha']*np.asarray(row['directional_slopes'])
                required = np.maximum(protocol['min_improvement'], 64*np.finfo(float).eps*np.maximum(1., old))
                armijo, resolved = actual <= limits, old - actual > required
                errors['armijo_limits'] = max(errors['armijo_limits'], float(np.max(abs(limits - trial['armijo_limits']))))
                flags.extend((np.array_equal(armijo, trial['armijo_pass']),
                    np.array_equal(resolved, trial['resolved_pass']),
                    bool(np.all(armijo & resolved)) == trial['accepted'],
                    np.array_equal(required, row['resolved_decrease_thresholds'])))
            else:
                flags.extend(('reason' in trial, not trial['accepted']))
            if trial['accepted']:
                accepted_positions.append(index)
            trial_checks.append(dict(scope=label, trial=index, consistent=bool(all(flags))))
        if row['accepted']:
            expected = old_theta + row['alpha']*np.asarray(row['direction'])
            errors['candidate_weights'] = max(errors['candidate_weights'], float(np.max(abs(expected - row['theta']))))
            contracts.extend((accepted_positions == [len(row['trials']) - 1],
                np.array_equal(row['losses_after'], row['trials'][-1]['actual_losses']),
                bool(np.all(np.asarray(row['losses_after']) < old))))
        else:
            contracts.extend((not accepted_positions, np.array_equal(row['theta'], old_theta),
                              np.array_equal(row['losses_after'], old)))

    for index, decision in enumerate(record['training_history']):
        inspect_decision(decision, current, current_loss, 'training/' + str(index))
        if decision['accepted']:
            current, current_loss = np.asarray(decision['theta']), np.asarray(decision['losses_after'])
            weight_path.append(current.copy())
            loss_path.append(current_loss.copy())
    negative = record['negative_controls']['faulted_derivative']
    inspect_decision(negative, arrays['initial_theta'], before, 'faulted_derivative')
    checks.update(all_recorded_candidate_gates_recomputed=all(row['consistent'] for row in trial_checks),
        accepted_and_rejected_weight_contracts=all(contracts),
        numeric_decision_records_consistent=all(value <= protocol['numerical_tolerance'] for value in errors.values()),
        accepted_paths_match_npz=np.array_equal(weight_path, arrays['weights_path']) and np.array_equal(loss_path, arrays['channel_loss_path']),
        final_weights_match_npz=np.array_equal(current, arrays['final_theta']),
        final_sse_matches_last_accept=np.max(abs(current_loss - after)) <= protocol['numerical_tolerance'],
        negative_weights_unchanged=np.array_equal(negative['theta'], arrays['initial_theta']),
        all_prescribed_negative_trials_retained=len(negative['trials']) == protocol['max_halvings'] + 1 and not negative['accepted'])
    work = record['complete_work']
    totals, independent = work['totals'], work['independent_totals']
    main_candidates = sum(len(row['trials']) for row in record['training_history'])
    checks['manual_role_sums_match_totals'] = all(sum(row[name] for row in work['roles'].values()) == value for name, value in totals.items())
    checks['independent_role_sums_match_totals'] = all(sum(row[name] for row in work['independent_roles'].values()) == value for name, value in independent.items())
    checks['independent_root_step_counts_match'] = all(totals[name] == independent[name] for name in ('step_calls', 'completed_steps', 'failed_steps', 'successful_step_root_evaluations'))
    checks['channel_partition_matches'] = independent['channel_calls'] == totals['successful_step_root_evaluations'] + 3*totals['completed_steps'] + totals['local_jacobians']
    checks['main_candidate_passes_counted'] = work['roles']['training/candidate_replay']['rollouts'] == main_candidates
    checks['negative_candidate_passes_counted'] = work['roles']['faulted_derivative_gate/candidate_replay']['rollouts'] == len(negative['trials'])
    checks['algorithm_counts_match_history'] = work['algorithm_totals'] == dict(gradient_pairs=len(record['training_history']) + 1, combinations=len(record['training_history']) + 2)
    report = dict(schema='hepta.hcsn.pareto.execution-review.v1', review_date='2026-12-27',
        method='Independent source review before the unique execution; source/artifact byte checks and arithmetic recalculation from saved JSON/NPZ after execution. No cell/forward function is imported or called by this reviewer.',
        qualification_path=str(receipt.relative_to(REPO)), qualification_sha256=digest(receipt),
        trajectory_sha256=digest(array_file), review_script_sha256=digest(Path(__file__)),
        qualification_passed=record['passed'], qualification_check_count=len(record['checks']),
        source_identities=record['source_identities'], source_checks=sources,
        independent_checks={name: bool(value) for name, value in checks.items()},
        independent_review_passed=all(checks.values()),
        recomputed_losses_before=before.tolist(), recomputed_losses_after=after.tolist(),
        decision_max_errors=errors, candidate_gate_checks=trial_checks,
        main_candidates=main_candidates, negative_candidates=len(negative['trials']),
        main_accepted_updates=record['accepted_updates'], main_accepted_alphas=[row.get('alpha') for row in record['training_history']],
        training_work=record['training_work'], complete_work=work,
        execution_contract=dict(original_saved_inputs_goals_initial_parameters=True,
            actual_free_candidate_replay=True, separate_Armijo_and_strict_decrease_gates=True,
            no_aggregate_loss_fallback=True, rejected_candidate_keeps_prior_weights=True,
            fixed_retained_nullspace=True, new_output_directory_required=True,
            failed_internal_root_cost_unknown_when_present=True,
            extra_negative_controls_fully_counted=True),
        scope=['Checks observed numerical decreases on this frozen synthetic task only.',
            'No global Pareto/NDU, optimization speed, generalization or large-model claim.',
            'Old target-generation and physical-witness work remains in the inherited receipt and is not rerun here.'],
        required_fixes_remaining=[])
    destination = Path(destination)
    with destination.open('x') as output:
        output.write(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print(json.dumps(dict(review_passed=report['independent_review_passed'], checks=len(checks),
        source_count=len(sources), losses_before=before.tolist(), losses_after=after.tolist(),
        decision_max_errors=errors, main_candidates=main_candidates, negative_candidates=len(negative['trials']),
        complete_totals=totals, independent_totals=independent,
        review_sha256=digest(destination), qualification_sha256=digest(receipt), trajectory_sha256=digest(array_file))))
    if not report['independent_review_passed']:
        raise AssertionError('Saved Pareto record consistency review failed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    review(parser.parse_args().out)
