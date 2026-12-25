"""Fixed nine-fit selected-only study after the real qualification process exits."""
import datetime
import hashlib
import json
import math
from pathlib import Path
import resource
import time
import traceback
import numpy as np
import torch
from complete_diagnostics import complete
from estimators import ARMS, objective, sample_pair, streams
from experiment_io import (PLAN, SEEDS, batch, dump, initial, manifest, model_class, new_output, npz,
                           options, read_training, runtime, state_arrays, state_identity, verify)
from path_math import LAYERS, require
from training_state import (failure_evidence, parameter_evidence, qualification_gate, rng_states,
                            snapshot, write_row)


def clock():
    return time.monotonic(), time.process_time()


def duration(start):
    return dict(wall_seconds=time.monotonic()-start[0], cpu_seconds=time.process_time()-start[1])


def add_time(total, phase, start):
    value = duration(start)
    item = total.setdefault(phase, dict(wall_seconds=0., cpu_seconds=0.))
    for name in value:
        item[name] += value[name]
    return value


@torch.no_grad()
def score_training(model, data, deadline):
    collected, calls, macs = {}, [], 0
    for offset in range(0, len(data['id']), 64):
        require(time.monotonic() < deadline, 'Deadline before complete training diagnostic')
        result = complete(model, *batch(data, slice(offset, offset+64)))
        values = {mode+'_'+name: result[mode][name] for mode in ('stochastic', 'greedy')
                  for name in ('utility', 'quality', 'macs', 'route_probability')}
        values.update({name: result[name] for name in ('h', 'h_greedy', 'tv', 'tv_l1', 'lower', 'mass',
            'greedy_mass', 'leaf_quality', 'minimum_greedy_gap', 'minimum_confidence_gap')})
        # T and TI sum removes the second actor; divide the positive first-T probability.
        # This is the same current generator's static T, not the retained trained static_T model.
        first_t = result['actor_probabilities'][0][..., 1].repeat_interleave(10, -1)
        static_mass = (result['mass'][:, 10:110]+result['mass'][:, 110:210])/first_t
        require(torch.isfinite(static_mass).all() and (static_mass > 0).all()
                and ((static_mass.sum(-1)-1).abs() <= 2e-12).all(), 'Same-generator static T law')
        static_quality = (static_mass*result['leaf_quality'][:, 10:110]).sum(-1)
        values.update(same_generator_static_mass=static_mass, same_generator_static_quality=static_quality,
                      same_generator_static_utility=static_quality-PLAN['fee']*8992)
        for mode in ('stochastic', 'greedy'):
            values[mode+'_minus_same_generator_static'] = result[mode]['utility']-values['same_generator_static_utility']
        for name, value in values.items():
            collected.setdefault(name, []).append(value.cpu().numpy().copy())
        calls.extend([dict(row, input_offset=offset) for row in result['work_calls']])
        macs += result['actual_diagnostic_forward_macs']
    arrays = {name: np.concatenate(parts) for name, parts in collected.items()}
    arrays['id'] = data['id'].copy()
    summary = {name: float(value.mean()) for name, value in arrays.items()
               if value.shape == (len(data['id']),) and name != 'id'}
    for mode in ('stochastic', 'greedy'):
        summary[mode+'_route_probability'] = arrays[mode+'_route_probability'].mean(0).tolist()
    return arrays, summary, dict(actual_diagnostic_forward_macs=macs, work_calls=calls,
        full_input_passes=1, categorical_samples=0, static_comparison='same current generator; 8992 MAC',
        retained_exact_joint_and_trained_static_T_were_not_loaded=True)


def compact_path(path):
    keys = ('token', 'used', 'route', 'actor_decisions', 'inference_macs', 'pi_logp', 'token_logp',
            'actor_logp', 'pi_probability', 'actor_probability_product', 'agrees_with_greedy', 'forced_stop')
    decision_keys = ('rows', 'step', 'action', 'greedy', 'legal', 'used', 'spent_before', 'confidence_gap', 'greedy_gap')
    return dict(**{key: path[key] for key in keys}, draws=path['draws'],
                decisions=[{key: row[key] for key in decision_keys} for row in path['decisions']])


def checked_gradients(model, work):
    executed = {row['layer'] for row in work.calls}
    zero_materialized, squared = [], 0.
    for name, parameter in model.named_parameters():
        if parameter.grad is None:
            layer = name.removeprefix('theta.').replace('__', '.').rsplit('.', 1)[0]
            require(name.startswith('theta.') and layer in LAYERS and layer not in executed
                    and layer.startswith(('text_refiner.', 'image_refiner.')),
                    'Disconnected executed parameter', parameter=name, executed_layers=sorted(executed))
            # Zero gradient advances Adam's moments/step. None would skip both.
            parameter.grad = torch.zeros_like(parameter)
            zero_materialized.append(name)
        require(torch.isfinite(parameter.grad).all(), 'Nonfinite training gradient', parameter=name)
        squared += float(parameter.grad.square().sum())
    require(math.isfinite(squared), 'Gradient norm overflow')
    return math.sqrt(squared), zero_materialized


def fit(args, seed, arm, data, batches, cls, common_initial, deadline, progress):
    output = args.output/f'{seed}_{arm}'
    output.mkdir()
    trace_root = output/'paths'
    trace_root.mkdir()
    started, timings = clock(), {}
    phase = clock()
    model, generators = initial(args.inputs, seed, cls), streams(seed)
    require(state_identity(model) == common_initial['state_identity'], 'Arms must start at the same exact parameters')
    buffers = {name: value.detach().clone() for name, value in model.named_buffers()}
    optimizer = torch.optim.Adam([dict(params=list(model.theta.values()), lr=PLAN['theta_lr']),
        dict(params=[model.alpha, model.beta], lr=PLAN['phi_lr'])], betas=tuple(PLAN['adam_betas']),
        eps=PLAN['adam_epsilon'], weight_decay=0, foreach=False, fused=False, amsgrad=False)
    initial_rng = rng_states(generators)
    info = dict(seed=seed, arm=arm, initial_reference=common_initial, optimizer_state_reinitialized=True,
        trainable_parameters={name: p.numel() for name, p in model.named_parameters()},
        zero_gradient_semantics='unexecuted refiner only: materialized zero; all 18 Adam clocks advance',
        gradient_validity='fixed-support local formula; visited margins do not establish global smoothness')
    add_time(timings, 'initialization', phase)
    phase = clock()
    snapshot(output, 'initial_rng', initial_rng)
    dump(output/'START.json', info)
    add_time(timings, 'recording', phase)
    pair, rng_before, before_state, step, optimizer_entered = None, initial_rng, None, 0, False
    try:
        with (output/'updates.jsonl').open('x', encoding='utf-8') as journal, (output/'attempts.jsonl').open('x', encoding='utf-8') as attempts:
            for step, indices in enumerate(batches, 1):
                require(time.monotonic() < deadline, 'Deadline before selected update')
                progress['attempted_updates'] += 1
                update_started, pair, optimizer_entered = clock(), None, False
                rng_before = rng_states(generators)
                phase = clock()
                before_state, before_identity = state_arrays(model), state_identity(model)
                add_time(timings, 'hashing_and_failure_state_copy', phase)
                phase = clock()
                write_row(attempts, dict(event='update_started', seed=seed, arm=arm, step=step))
                add_time(timings, 'journaling', phase)
                optimizer.zero_grad(set_to_none=True)
                phase = clock()
                inputs, target, label = batch(data, indices)
                add_time(timings, 'data_conversion', phase)
                phase = clock()
                pair = sample_pair(model, inputs, generators)
                outcome = objective(pair, target, label, arm)
                forward = add_time(timings, 'selected_forward_and_return', phase)
                progress['completed_pi_paths'] += sum(len(path['token']) for path in pair['paths'])
                progress['actual_training_forward_macs'] += pair['actual_training_forward_macs']
                progress['logical_inference_macs'] += pair['logical_inference_macs']
                phase = clock()
                progress['backward_attempts'] += 1
                outcome['loss'].backward()
                progress['backward_returned'] += 1
                backward = add_time(timings, 'backward', phase)
                phase = clock()
                norm, unused = checked_gradients(model, pair['work'])
                gradient_validation = add_time(timings, 'gradient_validation_and_zero_materialization', phase)
                require(time.monotonic() < deadline, 'Deadline before optimizer')
                phase = clock()
                write_row(attempts, dict(event='optimizer_entered', seed=seed, arm=arm, step=step))
                add_time(timings, 'journaling', phase)
                optimizer_entered = True
                progress['optimizer_attempts'] += 1
                phase = clock()
                optimizer.step()
                progress['optimizer_returned'] += 1
                optimizer_time = add_time(timings, 'optimizer', phase)
                phase = clock()
                require(all(torch.isfinite(p).all() for p in model.parameters()), 'Nonfinite updated parameter')
                require(all(torch.isfinite(v).all() for state in optimizer.state.values()
                            for v in state.values() if isinstance(v, torch.Tensor)), 'Nonfinite Adam state')
                adam_steps = {name: float(optimizer.state[p]['step']) for name, p in model.named_parameters()}
                require(len(adam_steps) == 18 and all(value == step for value in adam_steps.values()), 'Unequal Adam parameter clocks')
                add_time(timings, 'parameter_and_optimizer_validation', phase)
                phase = clock()
                after_identity = state_identity(model)
                gradient_identity = {name: hashlib.sha256(p.grad.detach().numpy().tobytes()).hexdigest()
                                     for name, p in model.named_parameters()}
                hashing = add_time(timings, 'hashing_and_failure_state_copy', phase)
                phase = clock()
                trace = snapshot(trace_root, f'{step:04d}', dict(batch_indices=indices,
                    before_rng=rng_before, after_rng=rng_states(generators),
                    paths=[compact_path(path) for path in pair['paths']], scored=outcome['scored'],
                    estimates={name: outcome[name] for name in
                        ('ascent', 'direct', 'score_term', 'sampled_utility', 'sampled_objective')},
                    work_calls=pair['work'].calls, work_attempts=pair['work'].attempts))
                recording = add_time(timings, 'recording', phase)
                visited = [event for path in pair['paths'] for event in path['decisions']]
                row = dict(seed=seed, arm=arm, step=step, batch_indices_sha256=hashlib.sha256(indices.tobytes()).hexdigest(),
                    before={name: float(outcome[name].detach().mean()) for name in
                        ('sampled_utility', 'sampled_objective', 'ascent', 'direct', 'score_term')},
                    loss_gradient_norm=norm, zero_materialized_parameters=unused, adam_steps=adam_steps,
                    parameter_before=before_identity, parameter_after=after_identity, gradient_sha256=gradient_identity,
                    actual_training_forward_macs=pair['actual_training_forward_macs'],
                    logical_inference_macs=pair['logical_inference_macs'], shared_draft_saved_macs=pair['shared_draft_saved_macs'],
                    forward=forward, backward=backward, gradient_validation=gradient_validation,
                    optimizer=optimizer_time, post_update_hashing=hashing, recording=recording, traces=trace,
                    observed_greedy_ties=sum(int((event['greedy_gap'] == 0).sum()) for event in visited),
                    observed_confidence_ties=sum(int((event['confidence_gap'] == 0).sum()) for event in visited),
                    minimum_visited_greedy_gap=min(float(event['greedy_gap'].min()) for event in visited),
                    minimum_visited_confidence_gap=min(float(event['confidence_gap'].min()) for event in visited),
                    all_support_smoothness_established=False, elapsed_before_final_journal=duration(update_started))
                phase = clock()
                write_row(journal, row)
                write_row(attempts, dict(event='update_completed_and_logged', seed=seed, arm=arm, step=step))
                add_time(timings, 'journaling', phase)
                progress['closed_updates'] += 1
                if step % 100 == 0:
                    print(json.dumps(dict(seed=seed, arm=arm, closed_updates=step,
                        completed_pi_paths=progress['completed_pi_paths'],
                        actual_training_forward_macs=progress['actual_training_forward_macs'])), flush=True)
        require(progress['closed_updates'] == PLAN['steps'] and progress['completed_pi_paths'] == 76800,
                'Incomplete fixed selected fit')
        require(all(torch.equal(dict(model.named_buffers())[name], value) for name, value in buffers.items()),
                'Fixed normalization or route-cost buffer changed')
        phase = clock()
        generator, actor = model.exported()
        npz(output/'generator.npz', generator)
        npz(output/'actor.npz', actor)
        snapshot(output, 'final_checkpoint', dict(parameters=parameter_evidence(model, optimizer), rng=rng_states(generators)))
        add_time(timings, 'recording', phase)
        phase = clock()
        final_values, final_summary, diagnostic_work = score_training(model, data, deadline)
        add_time(timings, 'complete_training_diagnostic', phase)
        phase = clock()
        npz(output/'final_training.npz', final_values)
        dump(output/'DIAGNOSTIC_WORK.json', diagnostic_work)
        add_time(timings, 'recording', phase)
        after = state_identity(model)
        info.update(progress=dict(progress), final_training=final_summary, parameter_after=after,
            changed_parameters=[name for name, _ in model.named_parameters() if after[name] != common_initial['state_identity'][name]],
            fixed_buffers_unchanged=True, timings=timings, total_before_result_and_manifest=duration(started),
            actual_diagnostic_forward_macs=diagnostic_work['actual_diagnostic_forward_macs'], backward_macs=None,
            backward_macs_status='not measured; forward MAC is not used as a substitute',
            process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            peak_rss_scope='cumulative process high-water mark, not isolated per-fit memory')
        dump(output/'RESULT.json', info)
        manifest(output)
        return info
    except BaseException as error:
        failure = dict(step=step, optimizer_entered=optimizer_entered, progress=dict(progress),
            before_rng=rng_before, current_rng=rng_states(generators), parameter_state_before_attempt=before_state,
            current=parameter_evidence(model, optimizer), exception=failure_evidence(error),
            completed_paths=[] if pair is None else pair['paths'],
            work_calls=[] if pair is None else pair['work'].calls,
            work_attempts=[] if pair is None else pair['work'].attempts)
        try:
            snapshot(output, 'FIRST_FAILURE', failure)
            dump(output/'FAILED_STEP.json', dict(step=step, optimizer_entered=optimizer_entered,
                progress=dict(progress), timings=timings, failure=traceback.format_exc(), automatic_retry=False))
        except BaseException:
            print('Failure evidence write did not complete:\n'+traceback.format_exc(), flush=True)
        raise


def main():
    parser = options(__doc__)
    parser.add_argument('--qualification', type=Path, required=True)
    parser.add_argument('--qualification-receipt', type=Path, required=True)
    parser.add_argument('--qualification-receipt-sha256', required=True)
    args = parser.parse_args()
    new_output(args)
    started, code, cls = clock(), 1, None
    record = dict(schema='hepta.selected-trajectory-training.training.v1', plan=PLAN,
        publication=args.publication, started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        attempted=[], completed=[], progress={}, runs={}, initials={}, initial_timings={},
        evaluation_inputs_read=False, evaluation_targets_read=False, automatic_retry=False,
        checkpoint_selection='final fixed update 600; no selection', complete_diagnostics_in_updates=False,
        backward_macs=None, count_scope='returned operations plus closed update logs; partial failure separately retained')
    sequence = [[seed, arm] for seed in SEEDS for arm in ARMS]
    try:
        record['identity_before'] = verify(args)
        record['qualification_execution'] = qualification_gate(args)
        record['runtime'] = runtime(args.runtime_prefix)
        data, cls = read_training(args.inputs), model_class(args.reference_model)
        dump(args.output/'START.json', record)
        deadline = started[0]+PLAN['training_wait_seconds']
        for seed in SEEDS:
            phase = clock()
            initial_model = initial(args.inputs, seed, cls)
            initial_state = state_identity(initial_model)
            batches = np.random.default_rng(seed+PLAN['batch_seed_offset']).integers(1078, size=(600, 64))
            initialization = duration(phase)
            phase = clock()
            npz(args.output/f'{seed}_batches.npz', dict(indices=batches, train_ids=data['id']))
            npz(args.output/f'{seed}_initial_state.npz', state_arrays(initial_model))
            initial_recording = duration(phase)
            phase = clock()
            values, summary, work = score_training(initial_model, data, deadline)
            diagnostic_time = duration(phase)
            require(state_identity(initial_model) == initial_state, 'Initial diagnostic mutated parameters or buffers')
            phase = clock()
            npz(args.output/f'{seed}_initial_training.npz', values)
            dump(args.output/f'{seed}_INITIAL_DIAGNOSTIC_WORK.json', work)
            common = dict(state_identity=initial_state, training_summary=summary,
                training_arrays=f'{seed}_initial_training.npz',
                actual_diagnostic_forward_macs=work['actual_diagnostic_forward_macs'])
            record['initials'][str(seed)] = common
            record['initial_timings'][str(seed)] = dict(initialization=initialization, initial_recording=initial_recording,
                                                       complete_training_diagnostic=diagnostic_time, final_recording=duration(phase))
            del initial_model, values
            for arm in ARMS:
                key = f'{seed}_{arm}'
                record['attempted'].append([seed, arm])
                progress = {name: 0 for name in ('attempted_updates', 'closed_updates', 'completed_pi_paths',
                    'actual_training_forward_macs', 'logical_inference_macs', 'backward_attempts',
                    'backward_returned', 'optimizer_attempts', 'optimizer_returned')}
                record['progress'][key] = progress
                record['runs'][key] = fit(args, seed, arm, data, batches, cls, common, deadline, progress)
                record['completed'].append([seed, arm])
        require(record['completed'] == sequence, 'Incomplete nine-fit inventory')
        require(sum(v['closed_updates'] for v in record['progress'].values()) == PLAN['total_updates']
                and sum(v['completed_pi_paths'] for v in record['progress'].values()) == PLAN['total_pi_training_paths'],
                'Wrong fixed training work count')
        code = 0
    except BaseException as error:
        record['failure'] = traceback.format_exc()
        print(record['failure'], flush=True)
        try:
            snapshot(args.output, 'FIRST_TRAINING_FAILURE', failure_evidence(error))
        except BaseException:
            record['failure_evidence_error'] = traceback.format_exc()
    try:
        phase = clock()
        record['identity_after'] = verify(args)
        require(record['identity_after'] == record['identity_before']
                and qualification_gate(args) == record['qualification_execution'], 'Training dependency changed')
        record['final_dependency_verification'] = duration(phase)
    except BaseException:
        code = 1
        record['identity_failure'] = traceback.format_exc()
    counts = {name: sum(row[name] for row in record['progress'].values()) for name in
        ('attempted_updates', 'closed_updates', 'completed_pi_paths', 'actual_training_forward_macs',
         'logical_inference_macs', 'backward_attempts', 'backward_returned', 'optimizer_attempts', 'optimizer_returned')}
    record.update(passed=code == 0, exit_code=code, totals=counts,
        returned_full_training_diagnostics=len(record['initials'])+len(record['runs']),
        returned_diagnostic_forward_macs=sum(row['actual_diagnostic_forward_macs'] for row in
            (*record['initials'].values(), *record['runs'].values())),
        elapsed_before_result_and_manifest=duration(started),
        ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        not_started=[row for row in sequence if row not in record['attempted']],
        actual_os_exit_must_be_recorded_by_external_waiter=True)
    dump(args.output/'RESULT.json', record)
    manifest(args.output)
    print(json.dumps(dict(passed=code == 0, exit_code=code, completed_fits=len(record['completed']), totals=counts)), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
