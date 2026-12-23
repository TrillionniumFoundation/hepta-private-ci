"""Three fixed shared-image credit fits, with the original cost-matched endpoints."""
import argparse
import gzip
import json
from pathlib import Path
import time
import traceback

import numpy as np
import torch

from coupled_training_step import failure_snapshot, observed_evaluate
from shared_training_gate import gate, unshared_reference
from credit_training_state import (baseline, checkpoint, digest, identity, initial_state,
                                   initialization, load_closed, load_inputs, verify, write)
from shared_training_step import draw_record, update
from selected_state import named_parameters


PLAN = dict(seeds=[7103, 8207, 9301], fits=3, steps=600, batch_size=32, draws=4,
            updates=1800, selected_paths=230400, training_inputs=512,
            scheme='iid_grid', profile='midpoint_q_integrand', risk_aversion=5,
            learning_rates=[1e-4, 3e-4, 1e-3], baseline_arm='iid_zero',
            baseline_forward_budgets={'7103': 298757024, '8207': 297792896, '9301': 299500256},
            primary_endpoint='largest_closed_prefix_with_forward_macs_at_most_baseline',
            secondary_endpoint=600, maximum_new_diagnostic_endpoints=6,
            maximum_training_forward_macs=2927001600, old_baseline_reruns=0,
            implementation='batch_local_correct_image_union')


def changes(model, critic, initial):
    return {name: dict(changed=digest(parameter) != digest(initial[name]),
                       max_absolute=float((parameter.detach()-initial[name]).abs().max()), sha256=digest(parameter))
            for name, parameter in named_parameters(model, critic).items()}


def fit(root, output, data, generator, actor, seed, retained, batches):
    output.mkdir(exist_ok=False)
    old, baseline_folder = retained
    budget = PLAN['baseline_forward_budgets'][str(seed)]
    model, critic, optimizer, sampling = initialization(generator, actor, seed)
    metadata, initial = initial_state(output/'INITIAL_STATE.npz', baseline_folder/'INITIAL_STATE.npz',
                                      model, critic, optimizer, sampling, batches)
    if metadata != old['initial_state']:
        raise ValueError('Retained baseline RESULT disagrees with its initial arrays')
    prior_credit = unshared_reference(root, seed, metadata)
    write(output/'BASELINE_BINDING.json', dict(seed=seed, arm='iid_zero', budget=budget,
          result=identity(baseline_folder/'RESULT.json'), manifest=identity(baseline_folder/'MANIFEST.json'),
          initial_metrics_reused=old['initial'], scope='Initial full state verified; no repeated old model evaluation'))
    rows, matched, cumulative, trace = [], None, 0, {}
    totals = dict(draw_serialization_ns=0, updates_journal_ns=0, attempts_journal_ns=0)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    try:
        with (output/'updates.jsonl').open('x') as journal, (output/'attempts.jsonl').open('x') as attempts, \
                (output/'timings.jsonl').open('x') as timings, gzip.open(output/'draws.jsonl.gz', 'xt', compresslevel=3) as draws:
            for step, indices in enumerate(batches, 1):
                trace = dict(stage='step_entered', current_forward_accounted=False,
                             global_before=torch.get_rng_state().clone())
                stamp = time.perf_counter_ns()
                attempts.write(json.dumps(dict(step=step, stage='started'))+'\n'); attempts.flush()
                totals['attempts_journal_ns'] += time.perf_counter_ns()-stamp
                def budget_hook(cost, rng_before):
                    nonlocal matched
                    if matched is None and cumulative+cost > budget:
                        if cumulative > budget or len(rows) != step-1:
                            raise AssertionError('Budget crossing is not a closed update prefix')
                        if not torch.equal(torch.get_rng_state(), trace['global_before']):
                            raise AssertionError('Forward changed the preceding closed global RNG')
                        live_rng = sampling.get_state().clone()
                        saved_rng = torch.Generator(); saved_rng.set_state(rng_before)
                        matched = checkpoint(output, 'MATCHED_BUDGET', model, critic, optimizer,
                                             saved_rng, batches, step-1, seed)
                        matched.update(stem='MATCHED_BUDGET', closed_forward_macs=cumulative, budget=budget,
                                       first_excluded_step=step, first_excluded_forward_cost=cost,
                                       already_paid_forward_macs_at_save=cumulative+cost)
                        if not torch.equal(live_rng, sampling.get_state()):
                            raise AssertionError('Matched checkpoint changed the live sampling stream')
                row, summary = update(model, critic, optimizer, sampling, data, indices, step, trace, budget_hook)
                cost = row['generator_actor_forward_macs']+row['critic_forward_macs']
                cumulative += cost
                trace['current_forward_accounted'] = True
                row.update(seed=seed, arm='iid_credit_shared', step=step, cumulative_forward_macs=cumulative,
                           within_fixed_baseline_budget=cumulative <= budget,
                           rng_sha256=digest(sampling.get_state()), leaf_sha256=digest(summary['leaf']))
                stamp = time.perf_counter_ns()
                draws.write(json.dumps(draw_record(step, indices, summary, trace), separators=(',', ':'), allow_nan=False)+'\n')
                draws.flush(); draw_ns = time.perf_counter_ns()-stamp
                totals['draw_serialization_ns'] += draw_ns
                stamp = time.perf_counter_ns()
                journal.write(json.dumps(row, sort_keys=True, allow_nan=False)+'\n'); journal.flush()
                journal_ns = time.perf_counter_ns()-stamp; totals['updates_journal_ns'] += journal_ns
                stamp = time.perf_counter_ns()
                attempts.write(json.dumps(dict(step=step, stage='completed_and_logged'))+'\n'); attempts.flush()
                totals['attempts_journal_ns'] += time.perf_counter_ns()-stamp
                timings.write(json.dumps(dict(step=step, draw_serialization_ns=draw_ns, updates_journal_ns=journal_ns))+'\n')
                timings.flush(); rows.append(row)
    except BaseException as error:
        failure = dict(stage=trace.get('stage'), completed_logged_updates=len(rows), accounted_forward_macs=cumulative,
                       current_forward_already_accounted=trace.get('current_forward_accounted', False),
                       current_returned_generator_actor_macs=trace['work'].macs if 'work' in trace else None,
                       current_critic_forward_macs=32*4128 if 'credit' in trace else None,
                       incomplete_costs_are_unknown_not_zero=True,
                       traceback=traceback.format_exc(), partial_batch_available='batch' in trace)
        try:
            failure_snapshot(output/'FIRST_FAILURE.npz', model, critic, optimizer, sampling, trace, error)
            if 'work' in trace:
                write(output/'PARTIAL_WORK.json', dict(calls=trace['work'].calls, attempts=trace['work'].attempts))
        except BaseException:
            failure['snapshot_failure'] = traceback.format_exc()
        write(output/'FAILED.json', failure)
        raise
    loop_ns, loop_cpu_ns = time.perf_counter_ns()-started, time.process_time_ns()-cpu
    save_start = time.perf_counter_ns()
    final_checkpoint = checkpoint(output, 'STEP600', model, critic, optimizer, sampling, batches, 600, seed)
    generator_out, actor_out = model.exported()
    for name, arrays in (('generator', generator_out), ('actor', actor_out),
                         ('critic', {n: p.detach().numpy() for n, p in critic.named_parameters()})):
        with (output/(name+'.npz')).open('xb') as stream:
            np.savez_compressed(stream, **arrays)
    final_save_ns = time.perf_counter_ns()-save_start
    final_changes = changes(model, critic, initial)
    image_names = [name for name in final_changes if 'image_refiner' in name]
    if len(image_names) != 4:
        raise ValueError('Image parameter inventory differs')
    final_image_moments = {name: {field: float(optimizer.state[p][field].abs().max())
                                  for field in ('exp_avg', 'exp_avg_sq')}
                           for name, p in named_parameters(model, critic).items() if name in image_names}
    final = observed_evaluate(model, data, critic)
    write(output/'FINAL_DIAGNOSTIC.json', final)
    if matched is None:
        if cumulative > budget:
            raise AssertionError('Missed budget crossing')
        matched = dict(**final_checkpoint, stem='STEP600', closed_forward_macs=cumulative, budget=budget,
                       first_excluded_step=None, first_excluded_forward_cost=0,
                       already_paid_forward_macs_at_save=cumulative)
        matched_diagnostic, matched_changes = final, final_changes
    elif matched['step'] == 0:
        matched_diagnostic = dict(metrics=old['initial'], wall_ns=0, cpu_ns=0, calls=[], generator_actor_macs=0,
                                  critic_macs=0, backward_macs=0, scope='Reused verified retained initial endpoint')
        matched_changes = {name: dict(changed=False, max_absolute=0.0, sha256=metadata['parameters'][name]) for name in initial}
    else:
        closed_model, closed_critic = load_closed(output, matched['stem'], matched['step'], generator, actor, seed, batches)
        matched_diagnostic = observed_evaluate(closed_model, data, closed_critic)
        matched_changes = changes(closed_model, closed_critic, initial)
    write(output/'MATCHED_DIAGNOSTIC.json', matched_diagnostic)
    prefix = rows[:matched['step']]
    if (sum(x['generator_actor_forward_macs']+x['critic_forward_macs'] for x in prefix) != matched['closed_forward_macs']
            or matched['closed_forward_macs'] > budget or len(rows) != 600):
        raise AssertionError('Saved matched prefix does not implement the declared budget')
    totals.update({key: sum(row[key] for row in rows) for key in (
        'sampled_forward_ns', 'critic_forward_ns', 'credit_forward_ns', 'forward_ns', 'sampling_table_ns',
        'categorical_choice_ns', 'forward_excluding_table_and_choice_ns', 'bookkeeping_before_backward_ns',
        'matched_checkpoint_hook_ns', 'backward_ns', 'gradient_validation_ns', 'optimizer_ns', 'state_validation_ns',
        'sampled_forward_macs', 'credit_forward_macs', 'generator_actor_forward_macs', 'critic_forward_macs',
        'inference_macs_sum', 't_prefixes', 'correct_ti_samples', 'positive_correct_ti_weights', 'positive_p_zero_q',
        'unique_t_rows', 'credit_actor_forward_macs', 'credit_image_forward_macs', 'removed_image_rows',
        'avoided_duplicate_image_macs', 'unshared_reference_credit_macs')})
    diagnostics = [final] if matched_diagnostic is final else [final, matched_diagnostic]
    result = dict(seed=seed, arm='iid_credit_shared', completed=True, updates=600, selected_paths=76800,
                  initial=old['initial'], initial_state=metadata, baseline_final=old['final'],
                  matched=matched, matched_metrics=matched_diagnostic['metrics'], final=final['metrics'],
                  parameter_changes=final_changes, matched_parameter_changes=matched_changes,
                  image_nonzero_gradient_steps={name: sum(row['gradient_max_absolute'][name] > 0 for row in rows) for name in image_names},
                  matched_image_nonzero_gradient_steps={name: sum(row['gradient_max_absolute'][name] > 0 for row in prefix) for name in image_names},
                  final_image_adam_moment_maximum=final_image_moments, totals=totals,
                  route_counts=[sum(row['route_counts'][index] for row in rows) for index in range(5)],
                  training_loop_ns=loop_ns, training_loop_cpu_ns=loop_cpu_ns, final_save_ns=final_save_ns,
                  final_checkpoint=final_checkpoint, selected_update_full_tree_calls=sum(row['full_tree_calls'] for row in rows),
                  diagnostic_generator_actor_macs=sum(x['generator_actor_macs'] for x in diagnostics),
                  diagnostic_critic_macs=sum(x['critic_macs'] for x in diagnostics),
                  diagnostic_wall_ns=sum(x['wall_ns'] for x in diagnostics),
                  actual_new_diagnostic_endpoints=sum(bool(x['calls']) for x in diagnostics), backward_macs=None)
    result['paired'] = {name: {key: values[key]-old['final'][key] for key in values}
                        for name, values in (('matched_minus_retained_iid600', result['matched_metrics']),
                                             ('step600_minus_retained_iid600', result['final']))}
    result['paired'].update(
        shared600_minus_retained_credit600={k: v-prior_credit['final'][k] for k, v in result['final'].items()},
        shared_matched_minus_retained_credit_matched={k: v-prior_credit['matched_metrics'][k]
                                                    for k, v in result['matched_metrics'].items()})
    result['retained_credit'] = dict(result=identity(root/'unshared_baselines'/str(seed)/'RESULT.json'),
        matched=prior_credit['matched'], totals=prior_credit['totals'], training_loop_ns=prior_credit['training_loop_ns'],
        loop_wall_ratio_shared_over_historical_unshared=loop_ns/prior_credit['training_loop_ns'],
        scope='Frozen historical run; not simultaneous controlled throughput. Each matched endpoint is its own last closed prefix under the same cap.')
    write(output/'RESULT.json', result)
    write(output/'MANIFEST.json', {p.name: identity(p) for p in sorted(output.iterdir()) if p.is_file()})
    return result


def run(root, output, qualification, terminal, publication):
    before = verify(root)
    if before['plan'] != PLAN:
        raise ValueError('Frozen training PLAN differs')
    qualification_gate = gate(root, qualification, terminal)
    output.mkdir(parents=True, exist_ok=False)
    result = dict(schema='hepta.ndu.shared-credit-training.v1', completed=False, publication=publication,
                  plan=PLAN, identity_before=before, qualification=qualification_gate, fits=[],
                  evaluation='same 512 training inputs; no holdout', finite_grid_bias_corrected=False,
                  empirical_full_model_variance_measured=False, universal_speedup_claim=False)
    started = time.perf_counter_ns(); code = 1
    try:
        torch.set_num_threads(1); torch.use_deterministic_algorithms(True)
        data, generator, actor = load_inputs(root)
        if len(data['x']) != 512 or len(set(data['id'].tolist())) != 512:
            raise ValueError('Frozen training input inventory differs')
        for seed in PLAN['seeds']:
            retained = baseline(root, seed, PLAN['baseline_forward_budgets'][str(seed)])
            batches = np.random.default_rng(seed).integers(0, 512, size=(600, 32), dtype=np.int64)
            current = fit(root, output/str(seed), data, generator, actor, seed, retained, batches)
            result['fits'].append(current)
            write(output/('COMPLETED_'+str(seed)+'.json'), dict(seed=seed, completed=True, result=identity(output/str(seed)/'RESULT.json')))
            print(json.dumps(dict(seed=seed, completed=True, matched_step=current['matched']['step'], final=current['final'])), flush=True)
        result['identity_after'] = verify(root)
        if result['identity_after'] != before or len(result['fits']) != 3:
            raise ValueError('Source or closed fit inventory differs')
        result.update(completed=True, updates=sum(x['updates'] for x in result['fits']),
                      selected_paths=sum(x['selected_paths'] for x in result['fits']))
        if (result['updates'] != 1800 or result['selected_paths'] != 230400
                or any(x['selected_update_full_tree_calls'] for x in result['fits'])):
            raise ValueError('Declared selected-only training scope differs')
        code = 0
    except BaseException:
        result['failure'] = traceback.format_exc()
        (output/'FAILED.txt').write_text(result['failure'])
    result['whole_run_ns_including_setup_diagnostics_saves'] = time.perf_counter_ns()-started
    write(output/'RESULT.json', result)
    write(output/'MANIFEST.json', {str(p.relative_to(output)): identity(p) for p in sorted(output.rglob('*')) if p.is_file()})
    print(json.dumps(dict(completed=result['completed'], exit_code=code)), flush=True)
    return code


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('output', 'qualification', 'qualification-terminal', 'publication'):
        parser.add_argument('--'+name, required=True)
    args = parser.parse_args()
    if len(args.publication) != 40 or any(c not in '0123456789abcdef' for c in args.publication):
        raise ValueError('Fixed publication identity required')
    raise SystemExit(run(Path(__file__).resolve().parent, Path(args.output).resolve(), Path(args.qualification).resolve(),
                         Path(args.qualification_terminal).resolve(), args.publication))
