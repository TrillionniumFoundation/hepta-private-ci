"""Descriptive paired trajectory comparison; no model or new sampling call."""
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import numpy as np
from paired_contract import PLAN, identity, read, require


def dump(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write('\n'); stream.flush(); os.fsync(stream.fileno())


def bits(value):
    return value.astype('<f8', copy=False).tobytes(order='C')


def digest(value):
    b = bits(value)
    return dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest())


def difference(dense, shared, gradient=False):
    require(dense.shape == shared.shape and np.isfinite(dense).all() and np.isfinite(shared).all(), 'Nonfinite saved comparison input')
    delta = dense-shared
    require(np.isfinite(delta).all(), 'Saved difference overflow; original finite values remain')
    maximum = float(np.max(np.abs(delta), initial=0))
    reference = float(np.max(np.abs(dense), initial=0))
    norm, norm_reference = math.hypot(*delta.reshape(-1)), math.hypot(*dense.reshape(-1))
    require(math.isfinite(norm) and math.isfinite(norm_reference), 'Saved norm overflow')
    row = dict(exact_bytes_equal=bits(dense) == bits(shared), maxabs=maximum, l2=norm,
        dense_maxabs=reference, dense_l2=norm_reference,
        relative_maxabs=None if reference == 0 else maximum/reference,
        relative_l2=None if norm_reference == 0 else norm/norm_reference,
        minimum_signed=float(delta.min()), maximum_signed=float(delta.max()),
        positive=int(np.count_nonzero(delta > 0)), negative=int(np.count_nonzero(delta < 0)),
        zero=int(np.count_nonzero(delta == 0)), elements=delta.size)
    if gradient:
        band = PLAN['diagnostic_gradient_atol']+PLAN['diagnostic_gradient_rtol']*np.abs(dense)
        row['outside_old_qualification_diagnostic_band'] = int(np.count_nonzero(np.abs(delta) > band))
        row['gradient_evaluated_at_each_implementation_own_parameter_state'] = True
    return row


def closed_fit(root, expected):
    require(identity(root/'MANIFEST.json') == expected['manifest'], 'Closed fit manifest changed')
    files = read(root/'MANIFEST.json')
    paths = {p.relative_to(root).as_posix(): p for p in root.rglob('*') if p.is_file() and p != root/'MANIFEST.json'}
    require(set(paths) == set(files) and all(not p.is_symlink() for p in root.rglob('*')), 'Unclosed fit file set')
    for name, path in paths.items():
        require(path.resolve().is_relative_to(root.resolve()) and identity(path) == files[name], 'Changed fit member: '+name)
    require(identity(root/'RESULT.json') == expected['result'] and read(root/'RESULT.json') == expected['info'], 'Fit result changed')
    closed = read(root/'TRAJECTORY_CLOSE.json')
    require(closed['closed_without_error'] is True and closed['errors'] == []
        and closed['parameter_rows'] == 601 and closed['gradient_rows'] == 600, 'Physical rows did not close')
    rows = [json.loads(line) for line in (root/'updates.jsonl').read_text().splitlines()]
    require(len(rows) == 600 and [r['step'] for r in rows] == list(range(1, 601)), 'Complete update journal required')
    events = [json.loads(line) for line in (root/'attempts.jsonl').read_text().splitlines()]
    stages = ('update_started', 'gradient_returned', 'optimizer_entered', 'optimizer_returned', 'trajectory_and_journal_durable')
    require(len(events) == 3000 and [(e['step'], e['event']) for e in events]
        == [(s, stage) for s in range(1, 601) for stage in stages], 'Incomplete optimizer event chain')
    require(all(e['seed'] == expected['info']['seed'] and e['implementation'] == expected['info']['implementation']
                for e in events), 'Mixed event provenance')
    arrays = {name: np.load(root/(name+'.npy'), mmap_mode='r', allow_pickle=False)
              for name in ('parameters', 'loss_gradients')}
    require(arrays['parameters'].shape == (601, 14471) and arrays['loss_gradients'].shape == (600, 14471)
        and all(x.dtype == np.dtype('<f8') for x in arrays.values()), 'Saved trajectory layout')
    description = read(root/'PARAMETER_LAYOUT.json')
    for stage, index in (('initial', 0), ('final', 600)):
        with np.load(root/(stage+'_state.npz'), allow_pickle=False) as state:
            for item in description:
                value = arrays['parameters'][index, item['start']:item['end']]
                require(state[item['name']].shape == tuple(item['shape'])
                    and bits(state[item['name']].reshape(-1)) == bits(value)
                    and digest(value) == expected['info'][stage+'_parameters'][item['name']], 'State checkpoint/trajectory mismatch')
    return description, rows, arrays


def check_row(row, parameter, gradient, layout, step, batch_sha):
    require(row['step'] == step and row['batch_indices_sha256'] == batch_sha,
            'Paired runs used different saved batch')
    require(row['parameter_row'] == digest(parameter) and row['gradient_row'] == digest(gradient), 'Saved row SHA differs')
    require(set(row['adam_steps']) == {x['name'] for x in layout}
        and all(value == step for value in row['adam_steps'].values()), 'Saved Adam clocks differ')
    for item in layout:
        a, b, name = item['start'], item['end'], item['name']
        require(row['parameter_components'][name] == digest(parameter[a:b])
            and row['gradient_components'][name] == digest(gradient[a:b]), 'Saved component identity differs')


def endpoints(parent, dense, shared):
    summary = {}
    for stage in ('initial', 'final'):
        with np.load(dense/(stage+'_training.npz'), allow_pickle=False) as da, np.load(shared/(stage+'_training.npz'), allow_pickle=False) as sa:
            require(set(da.files) == set(sa.files) and np.array_equal(da['id'], sa['id']), 'Training diagnostic IDs differ')
            delta, rows = {'id': da['id'].copy()}, {}
            for name in sorted(set(da.files)-{'id'}):
                require(da[name].dtype == sa[name].dtype == np.float64 and len(da[name]) == 1078, 'Diagnostic array layout')
                rows[name] = difference(da[name], sa[name])
                rows[name]['dense_mean'] = da[name].mean(axis=0).tolist()
                rows[name]['shared_mean'] = sa[name].mean(axis=0).tolist()
                delta['delta_'+name] = da[name]-sa[name]
            with (parent/(stage+'_training_differences.npz')).open('xb') as stream:
                np.savez_compressed(stream, **delta); stream.flush(); os.fsync(stream.fileno())
            summary[stage] = rows
    return summary


def compare_seed(root, output, seed, runs):
    dense_root, shared_root = [root/f'{seed}_{name}' for name in ('dense_joint', 'shared_joint')]
    result = {}; resources = []
    try:
        dl, dr, da = closed_fit(dense_root, runs[f'{seed}_dense_joint']); resources.extend(da.values())
        sl, sr, sa = closed_fit(shared_root, runs[f'{seed}_shared_joint']); resources.extend(sa.values())
        require(dl == sl and len(dl) == 18 and dl[-1]['end'] == 14471, 'Paired parameter coordinates differ')
        require(bits(da['parameters'][0]) == bits(sa['parameters'][0]), 'Different paired initial parameters')
        with np.load(root/f'{seed}_batches.npz', allow_pickle=False) as archive:
            require(set(archive.files) == {'indices', 'train_ids'}, 'Batch archive inventory')
            require(archive['train_ids'].dtype == np.int64 and archive['train_ids'].shape == (1078,)
                and len(np.unique(archive['train_ids'])) == 1078, 'Batch source IDs differ')
            batches = archive['indices'].copy()
            require(batches.shape == (600, 64) and batches.dtype == np.int64 and ((batches >= 0) & (batches < 1078)).all(), 'Batch layout')
        output.mkdir()
        result = dict(seed=seed, tensor_parameter_rows=0, tensor_gradient_rows=0,
            parameter_nonidentical_tensor_rows=0, gradient_diagnostic_band_tensor_rows=0,
            first_parameter_difference=None, first_gradient_diagnostic_band=None,
            first_utility_diagnostic_band=None, utility_diagnostic_band_rows=0,
            maximum_parameter_maxabs=0.0, maximum_gradient_maxabs=0.0,
            sampled_or_model_calls=0, equivalence_tolerance=None,
            gradient_scope='each own state; not a same-point gradient correctness test')
        utility_rows = []
        with gzip.open(output/'tensor_trajectories.jsonl.gz', 'xt', encoding='utf-8') as stream:
            for step in range(601):
                dp, sp = da['parameters'][step], sa['parameters'][step]
                if step:
                    dg, sg = da['loss_gradients'][step-1], sa['loss_gradients'][step-1]
                    batch_sha = hashlib.sha256(batches[step-1].tobytes()).hexdigest()
                    check_row(dr[step-1], dp, dg, dl, step, batch_sha)
                    check_row(sr[step-1], sp, sg, sl, step, batch_sha)
                    dj, sj = (r[step-1]['before']['stochastic']['utility'] for r in (dr, sr))
                    delta = dj-sj; require(math.isfinite(delta), 'Utility difference not finite')
                    exceeded = abs(delta) > PLAN['diagnostic_utility_atol']
                    utility_rows.append(dict(step=step, evaluated_parameter_step=step-1,
                        dense=dj, shared=sj, dense_minus_shared=delta, outside_old_qualification_diagnostic_band=exceeded))
                    result['utility_diagnostic_band_rows'] += int(exceeded)
                    if exceeded and result['first_utility_diagnostic_band'] is None:
                        result['first_utility_diagnostic_band'] = step
                for item in dl:
                    a, b, name = item['start'], item['end'], item['name']
                    p = difference(dp[a:b], sp[a:b])
                    result['tensor_parameter_rows'] += 1
                    result['maximum_parameter_maxabs'] = max(result['maximum_parameter_maxabs'], p['maxabs'])
                    if not p['exact_bytes_equal']:
                        result['parameter_nonidentical_tensor_rows'] += 1
                        if result['first_parameter_difference'] is None:
                            result['first_parameter_difference'] = dict(step=step, parameter=name)
                    g = difference(dg[a:b], sg[a:b], True) if step else None
                    if g is not None:
                        result['tensor_gradient_rows'] += 1
                        result['maximum_gradient_maxabs'] = max(result['maximum_gradient_maxabs'], g['maxabs'])
                        if g['outside_old_qualification_diagnostic_band']:
                            result['gradient_diagnostic_band_tensor_rows'] += 1
                            if result['first_gradient_diagnostic_band'] is None:
                                result['first_gradient_diagnostic_band'] = dict(step=step, parameter=name)
                    stream.write(json.dumps(dict(seed=seed, parameter_step=step, parameter=name,
                        parameter_difference=p, gradient_for_update=step if step else None,
                        gradient_evaluated_parameter_step=step-1 if step else None,
                        loss_gradient_difference=g), sort_keys=True, allow_nan=False)+'\n')
        with (output/'tensor_trajectories.jsonl.gz').open('rb') as stream:
            os.fsync(stream.fileno())
        require(result['tensor_parameter_rows'] == 10818 and result['tensor_gradient_rows'] == 10800, 'Incomplete trajectory comparison')
        dump(output/'utility_updates.json', utility_rows)
        result['training_endpoints'] = endpoints(output, dense_root, shared_root)
        timing = {name: runs[f'{seed}_{name}']['actual_call_timing_including_fit_seal']
                  for name in ('dense_joint', 'shared_joint')}
        require(all(math.isfinite(v[k]) and v[k] > 0 for v in timing.values()
                    for k in ('wall_seconds', 'cpu_seconds')), 'Actual timing is not a positive finite duration')
        result['timing_by_implementation'] = timing
        result['dense_over_shared_wall_ratio'] = timing['dense_joint']['wall_seconds']/timing['shared_joint']['wall_seconds']
        result['dense_over_shared_cpu_ratio'] = timing['dense_joint']['cpu_seconds']/timing['shared_joint']['cpu_seconds']
        result['stage_timings'] = {name: runs[f'{seed}_{name}']['info']['timings'] for name in timing}
        result['costs'] = {name: {key: runs[f'{seed}_{name}']['info'][key]
            for key in ('training_forward_macs', 'diagnostic_forward_macs', 'backward_macs')} for name in timing}
        result['timing_interpretation'] = 'One pair for this seed; includes full fit and persistence, no universal or significance claim.'
        dump(output/'RESULT.json', result)
        return result
    finally:
        for value in resources:
            value._mmap.close()


def compare(root, runs):
    output = root/'paired_comparison'; output.mkdir()
    require(set(runs) == {f'{s}_{n}' for s in PLAN['seeds'] for n in PLAN['implementations']}, 'Six closed fits required')
    result = dict(schema='hepta.factorized-paired-training.saved-comparison.v1', seeds={},
        scope='descriptive full saved trajectories, no model rerun or statistical resampling',
        order='AB/BA/AB fixed before execution', pair_count=3, significance_claimed=False,
        parameter_equivalence_tolerance=None, old_qualification_bands_are_diagnostics_only=True)
    for seed in PLAN['seeds']:
        result['seeds'][str(seed)] = compare_seed(root, output/str(seed), seed, runs)
    result['tensor_parameter_rows'] = sum(x['tensor_parameter_rows'] for x in result['seeds'].values())
    result['tensor_gradient_rows'] = sum(x['tensor_gradient_rows'] for x in result['seeds'].values())
    require(result['tensor_parameter_rows'] == 32454 and result['tensor_gradient_rows'] == 32400, 'Three-seed inventory differs')
    dump(output/'RESULT.json', result)
    return dict(result=identity(output/'RESULT.json'), seeds=result['seeds'],
        tensor_parameter_rows=32454, tensor_gradient_rows=32400, model_calls=0, significance_claimed=False)
