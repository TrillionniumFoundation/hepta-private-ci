"""One fixed full-tree fit. Imported only after the stdlib identity gate."""
import hashlib
import math
from pathlib import Path
import resource
import time
import traceback
import numpy as np
import torch
from objectives import forward, loss, statistics
from paired_contract import PLAN, identity, require
from paired_state import (Timings, Trajectory, adam_steps, buffers, check_buffers, checkpoint,
                          dump, layout, npz, row, slices_identity, vector, vector_identity)


def failure_snapshot(root, model, optimizer, error, context):
    arrays = {}

    def pack(value):
        if isinstance(value, torch.Tensor):
            value = value.detach().cpu().numpy().copy()
        if isinstance(value, np.ndarray):
            require(value.dtype.kind != 'O', 'Object failure evidence')
            key = 'array_'+str(len(arrays)); arrays[key] = value
            return dict(array=key, shape=list(value.shape), dtype=value.dtype.str)
        if isinstance(value, np.generic):
            return pack(value.item())
        if isinstance(value, float) and not math.isfinite(value):
            return dict(nonfinite_float=repr(value))
        if value is None or isinstance(value, (str, bool, int, float)):
            return value
        if isinstance(value, dict):
            return {str(k): pack(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [pack(v) for v in value]
        raise TypeError('Unsupported owned failure evidence: '+type(value).__name__)

    evidence = dict(context=context, error=repr(error), traceback=traceback.format_exc(),
        state=dict(model.state_dict()), gradients={n: p.grad for n, p in model.named_parameters()},
        optimizer={n: dict(optimizer.state.get(p, {})) for n, p in model.named_parameters()},
        forward={k: getattr(error, k) for k in ('paired_forward_evidence', 'paired_diagnostic_context',
                    'evidence', 'shared_complete_evidence') if hasattr(error, k)})
    structure = pack(evidence)
    npz(root/'FIRST_FAILURE.npz', arrays); dump(root/'FIRST_FAILURE.json', structure)


@torch.no_grad()
def score_all(model, data, io, implementation, deadline, timings):
    values = {mode+'_'+key: [] for mode in ('stochastic', 'greedy') for key in ('utility', 'quality', 'macs')}
    values.update({k: [] for k in ('h', 'tv', 'lower', 'route_probability')})
    work, calls, cost = [], 0, 0
    for offset in range(0, 1078, 64):
        require(time.monotonic() < deadline, 'Deadline before training diagnostic')
        start = timings.begin(); arguments = io.batch(data, slice(offset, offset+64))
        timings.end('diagnostic_materialization', start)
        start = timings.begin()
        try:
            value = forward(model, *arguments, implementation)
        except BaseException as error:
            error.paired_diagnostic_context = dict(offset=offset, input_ids=data['id'][offset:offset+64],
                previous_returned_batches=calls, previous_returned_forward_macs=cost, previous_work=work)
            raise
        finally:
            timings.end('diagnostic_forward', start)
        start = timings.begin()
        for mode in ('stochastic', 'greedy'):
            for key in ('utility', 'quality', 'macs'):
                values[mode+'_'+key].append(value[mode][key].cpu().numpy().copy())
        for key in ('h', 'tv', 'lower', 'route_probability'):
            values[key].append(value[key].cpu().numpy().copy())
        work.append(dict(offset=offset, rows=len(arguments[0]), work_calls=value['work_calls'],
                         work_attempts=value['work_attempts'], forward_macs=value['actual_forward_macs']))
        calls += 1; cost += value['actual_forward_macs']
        timings.end('diagnostic_snapshot', start)
    result = {k: np.concatenate(v, axis=0) for k, v in values.items()}
    require(all(len(v) == 1078 and np.isfinite(v).all() for v in result.values()), 'Diagnostic output differs')
    summary = {k: v.mean(axis=0).tolist() for k, v in result.items()}
    return dict(id=data['id'].copy(), **result), summary, dict(batches=calls, forward_macs=cost, records=work)


def fit(args, seed, implementation, data, batches, io, cls, deadline):
    root = args.output/f'{seed}_{implementation}'; root.mkdir()
    timings = Timings(); begin = timings.begin()
    model = io.initial(args.inputs, seed, cls)
    description, fixed = layout(model), buffers(model)
    optimizer = torch.optim.Adam([
        dict(params=list(model.theta.values()), lr=PLAN['theta_lr']),
        dict(params=[model.alpha, model.beta], lr=PLAN['phi_lr'])],
        betas=tuple(PLAN['adam_betas']), eps=PLAN['adam_epsilon'], weight_decay=0,
        foreach=False, fused=False, amsgrad=False)
    info = dict(seed=seed, implementation=implementation, completed_updates=0, optimizer_calls_returned=0,
        diagnostic_passes=0, diagnostic_batches=0, diagnostic_forward_macs=0, training_forward_macs=0,
        plan=PLAN, parameter_layout=description, optimizer_reinitialized=True, categorical_draws=0,
        backward_macs=None, loss='negative mean stochastic utility; no additional term',
        checkpoint_coordinates='standard alpha/beta and fixed buffers; no raw-actor fold executed')
    info['optimizer_groups'] = [dict(parameters=[n for n, p in model.named_parameters()
        if any(p is q for q in group['params'])], lr=group['lr']) for group in optimizer.param_groups]
    trajectory, context = None, dict(stage='setup', step=0)
    initial = vector(model); info['initial_parameters'] = slices_identity(initial, description)
    try:
        start = timings.begin(); checkpoint(root, 'initial', model)
        trajectory = Trajectory(root, description); trajectory.parameters(0, initial)
        timings.end('setup_persistence', start)
        context['stage'] = 'initial_training_diagnostic'
        arrays, info['initial_training'], work = score_all(model, data, io, implementation, deadline, timings)
        start = timings.begin(); npz(root/'initial_training.npz', arrays); dump(root/'INITIAL_DIAGNOSTIC_WORK.json', work)
        timings.end('diagnostic_persistence', start)
        info['diagnostic_passes'] += 1; info['diagnostic_batches'] += work['batches']
        info['diagnostic_forward_macs'] += work['forward_macs']; dump(root/'START.json', info)
        with (root/'updates.jsonl').open('x') as journal, (root/'attempts.jsonl').open('x') as attempts:
            def emit(event, step, **details):
                row(attempts, dict(event=event, seed=seed, implementation=implementation, step=step, **details))
            for step, indices in enumerate(batches, 1):
                require(time.monotonic() < deadline, 'Deadline before paired update')
                step_start = timings.begin(); context = dict(stage='update_started', step=step)
                start = timings.begin(); emit('update_started', step); timings.end('journal', start)
                start = timings.begin(); arguments = io.batch(data, indices)
                optimizer.zero_grad(set_to_none=True); timings.end('batch_materialization_and_zero', start)
                context['stage'] = 'forward'; start = timings.begin()
                try:
                    value = forward(model, *arguments, implementation)
                    objective = loss(value)
                finally:
                    timings.end('update_forward', start)
                info['training_forward_macs'] += value['actual_forward_macs']
                context['returned_forward'] = value
                context['stage'] = 'backward'; start = timings.begin()
                try:
                    objective.backward()
                finally:
                    timings.end('backward', start)
                context['stage'] = 'gradient_validation_and_summary'
                start = timings.begin(); gradient = vector(model, gradients=True)
                norm = float(np.linalg.norm(gradient)); require(math.isfinite(norm), 'Gradient norm overflow')
                before = statistics(value); gradient_ids = slices_identity(gradient, description)
                timings.end('gradient_validation_and_summary', start)
                context['stage'] = 'gradient_persistence'; start = timings.begin()
                gradient_row = trajectory.gradients(step, gradient)
                emit('gradient_returned', step, durable=True, gradient_row=gradient_row)
                timings.end('trajectory_and_journal_persistence', start)
                context['stage'] = 'optimizer'; start = timings.begin(); emit('optimizer_entered', step)
                timings.end('journal', start); start = timings.begin()
                try:
                    optimizer.step()
                finally:
                    timings.end('adam', start)
                info['optimizer_calls_returned'] += 1
                start = timings.begin(); emit('optimizer_returned', step); timings.end('journal', start)
                context['stage'] = 'parameter_validation'; start = timings.begin()
                current = vector(model); clocks = adam_steps(model, optimizer, step)
                parameter_ids = slices_identity(current, description)
                timings.end('parameter_and_adam_validation', start)
                context['stage'] = 'parameter_persistence'; start = timings.begin()
                parameter_row = trajectory.parameters(step, current)
                timings.end('trajectory_persistence', start)
                record = dict(seed=seed, implementation=implementation, step=step,
                    batch_indices_sha256=hashlib.sha256(indices.tobytes()).hexdigest(),
                    before=before, loss=float(objective.detach()), loss_gradient_norm=norm,
                    gradient_row=gradient_row, gradient_components=gradient_ids,
                    parameter_row=parameter_row, parameter_components=parameter_ids, adam_steps=clocks,
                    wall_before_final_journal=time.monotonic()-step_start[0],
                    cpu_before_final_journal=time.process_time()-step_start[1])
                start = timings.begin(); row(journal, record)
                emit('trajectory_and_journal_durable', step, valid_rows=trajectory.counts())
                timings.end('journal', start); info['completed_updates'] += 1
        require(info['completed_updates'] == info['optimizer_calls_returned'] == 600, 'Incomplete fit updates')
        check_buffers(model, fixed)
        context = dict(stage='final_training_diagnostic', step=600)
        arrays, info['final_training'], work = score_all(model, data, io, implementation, deadline, timings)
        start = timings.begin(); npz(root/'final_training.npz', arrays); dump(root/'FINAL_DIAGNOSTIC_WORK.json', work)
        checkpoint(root, 'final', model, optimizer); timings.end('diagnostic_and_final_persistence', start)
        info['diagnostic_passes'] += 1; info['diagnostic_batches'] += work['batches']
        info['diagnostic_forward_macs'] += work['forward_macs']
        info['final_parameters'] = slices_identity(vector(model), description)
        info['changed_parameters'] = [n for n in info['initial_parameters']
            if info['initial_parameters'][n] != info['final_parameters'][n]]
        info['trajectory'] = trajectory.counts()
        require(info['trajectory']['parameter_rows'] == 601 and info['trajectory']['gradient_rows'] == 600,
                'Incomplete physical trajectory rows')
    except BaseException as error:
        failure_snapshot(root, model, optimizer, error, dict(**context,
            completed_updates=info['completed_updates'], optimizer_calls_returned=info['optimizer_calls_returned'],
            returned_training_forward_macs=info['training_forward_macs'],
            returned_diagnostic_forward_macs=info['diagnostic_forward_macs'],
            timings=timings.values, trajectory=None if trajectory is None else trajectory.counts()))
        raise
    finally:
        if trajectory is not None:
            start = timings.begin()
            try:
                trajectory.close()
            finally:
                timings.end('trajectory_close', start)
    start = timings.begin()
    files = {p.relative_to(root).as_posix(): identity(p) for p in sorted(root.rglob('*')) if p.is_file()}
    timings.end('payload_hash', start)
    info.update(timings=timings.values, wall_before_result_seal=time.monotonic()-begin[0],
        cpu_before_result_seal=time.process_time()-begin[1], buffers_unchanged=True,
        process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        peak_rss_scope='cumulative process peak, not isolated per-fit memory',
        passed=True, exit_scope='function returned; enclosing process actual exit must be separately observed')
    dump(root/'RESULT.json', info); files['RESULT.json'] = identity(root/'RESULT.json'); dump(root/'MANIFEST.json', files)
    return dict(result=identity(root/'RESULT.json'), manifest=identity(root/'MANIFEST.json'), info=info)
