"""Read frozen FINISH outputs and recompute metrics; never import a producer/model."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import resource
import signal
import sys
import time
import traceback
import zipfile

import numpy as np

from audit_metrics import average, measure, summarize


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, digest):
    data = Path(path).read_bytes()
    if sha(data) != digest:
        raise ValueError('input identity mismatch: ' + str(path))
    return data


def npz(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        members = z.infolist()
        if len(members) > 1000 or len({x.filename for x in members}) != len(members):
            raise ValueError('NPZ member count/duplicates')
        if any(not x.filename.endswith('.npy') or x.flag_bits & 1 for x in members) or sum(x.file_size for x in members) > 67108864:
            raise ValueError('NPZ expanded byte/type admission')
    with np.load(io.BytesIO(data), allow_pickle=False) as z:
        arrays = {key: z[key].copy() for key in z.files}
    if any(a.dtype.kind not in 'buif' or a.dtype.hasobject for a in arrays.values()):
        raise ValueError('NPZ numeric arrays only')
    return arrays


def run(args, protocol, record):
    bundle = checked(args.run_bundle, protocol['run_bundle']['sha256'])
    with zipfile.ZipFile(io.BytesIO(bundle)) as z:
        expected = {r['name']: r for r in protocol['run_bundle']['members']}
        if len(z.namelist()) != len(expected) or set(z.namelist()) != set(expected):
            raise ValueError('exact original run bundle members required')
        members = {}
        for name, row in expected.items():
            data = z.read(name)
            if len(data) != row['bytes'] or sha(data) != row['sha256']:
                raise ValueError('original member mismatch: ' + name)
            members[name] = data
    original = {name: checked(args.original_root / name, digest) for name, digest in protocol['original_files'].items()}
    prefix_bytes = checked(args.prefix_bundle, protocol['prefix_bundle_sha256'])
    with zipfile.ZipFile(io.BytesIO(prefix_bytes)) as z:
        prefix_result = json.loads(z.read('results/RESULT.json'))
        prefix_trace = json.loads(z.read('results/EXECUTED_LEDGER.json'))['image_flow']['trace']
        trace_fields = json.loads(z.read('sources/PROTOCOL.json'))['trace_fields']
    result = json.loads(members['results/RESULT.json'])
    ledger = json.loads(members['results/EXECUTED_LEDGER.json'])
    binding = json.loads(members['results/MODEL_BINDING.json'])
    source = json.loads(members['execution/SOURCE_BINDING.json'])
    exit_record = json.loads(members['execution/EXIT.original.json'])
    if not result['complete'] or result['failures'] or exit_record['exit_code'] != 0 or not exit_record['output_complete']:
        raise ValueError('successful complete original execution required')
    if source['source_commit'] != protocol['generation_source_commit'] or not result['decoder_weights_unchanged'] or not result['generation_rng_unchanged']:
        raise ValueError('source/model identity receipt mismatch')
    if binding['before'] != binding['after'] or len(binding['before']) != 75:
        raise ValueError('saved tensor hash records differ')
    arrays = npz(members['results/OUTPUTS.npz'])
    inputs, old_outputs = npz(original['inputs.npz']), npz(original['outputs.npz'])
    target, gallery = inputs['standardized_target'], inputs['raw_clip_features']
    mean, std = inputs['original_mean'], inputs['original_std']
    cohort_keys = [c['key'] for c in prefix_result['cases']]
    expected_rows = {(key, k) for key in cohort_keys for k in (0, 1, 7, 25)}
    if len(cohort_keys) != 12 or len(set(cohort_keys)) != 12 or len(result['cases']) != 48:
        raise ValueError('registered 12 cohorts / 48 candidates required')
    if {(c['key'], c['prefix_step']) for c in result['cases']} != expected_rows:
        raise ValueError('candidate identity set differs')
    rows, per_image, pairs, expected_array_keys = [], [], [], set()
    comparisons, endpoints, offset = 0, 0, 0
    new_trace = ledger['image_flow']['trace']

    def compare(identifier, actual, expected):
        nonlocal comparisons
        a, b = np.asarray(actual), np.asarray(expected)
        same_shape = a.shape == b.shape
        discrete = a.dtype.kind in 'bui' and b.dtype.kind in 'bui'
        if not same_shape:
            error, passed = None, False
        elif discrete:
            error, passed = 0.0 if np.array_equal(a, b) else None, np.array_equal(a, b)
        else:
            masks_equal = np.array_equal(np.isnan(a), np.isnan(b))
            finite = np.isfinite(a) & np.isfinite(b)
            error = float(np.max(np.abs(a[finite] - b[finite]))) if finite.any() else 0.0
            passed = masks_equal and not np.isinf(a).any() and not np.isinf(b).any() and error <= protocol['absolute_tolerance']
        record({'case': identifier, 'passed': bool(passed), 'absolute_error': error, 'discrete': discrete})
        comparisons += 1

    def quality_row(key, label, cost, values):
        row = {'key': key, 'method': label, 'single_path_batch_nfe': cost,
               'posterior': 'mean' if '_mean_' in key else 'sampled',
               'context': 'matched' if '_matched_' in key else 'cyclic_shift_1', **summarize(values)}
        rows.append(row)
        for i in range(8):
            per_image.append({'key': key, 'method': label, 'image_index': i, 'single_path_batch_nfe': cost,
                              'mse': float(values['standardized_mse'][i]),
                              'cosine': float(values['raw_target_cosine'][i]), 'target_rank': int(values['target_rank'][i])})
        return row

    for case in result['cases']:
        key, step = case['key'], case['prefix_step']
        prefix = key + '__finish' + str(step) + '__'
        generated = arrays[prefix + 'generated_standardized']
        if generated.shape != (8, 768) or generated.dtype != np.dtype('float32') or sha(generated.tobytes(order='C')) != case['terminal_sha256']:
            raise ValueError('delivered feature identity mismatch')
        values = measure(generated, target, gallery, mean, std)
        for name, value in values.items():
            expected_array_keys.add(prefix + name)
            compare(prefix + name, value, arrays[prefix + name])
        for name, value in summarize(values).items():
            compare(prefix + 'summary/' + name, value, case['quality'][name])
        cost = 50 if step == 25 else 2 * step + 2
        receipt = case['execution']
        if not case['complete'] or not case['prefix_preserved'] or not receipt['complete'] or receipt['accounted_path_batch_nfe'] != cost or case['nfe_cap'] != cost:
            raise ValueError('terminal budget/completion receipt differs')
        entered = 0 if step == 25 else 2
        if receipt['entered_batch_nfe'] != entered or receipt['completed_batch_nfe'] != entered or receipt['new_linear_mac'] != (0 if step == 25 else 1097859072):
            raise ValueError('new work receipt differs')
        if entered:
            index = cohort_keys.index(key)
            for new, old in zip(new_trace[offset:offset+2], prefix_trace[50*index+2*step:50*index+2*step+2], strict=True):
                if any(new[field] != old[field] for field in trace_fields):
                    raise ValueError('saved actual model input trace differs')
            offset += 2
        if step in (0, 25):
            old_key = key.replace('_steps25', '_steps1' if step == 0 else '_steps25')
            old = old_outputs[old_key + '__generated_standardized']
            if generated.dtype != old.dtype or generated.shape != old.shape or generated.tobytes() != old.tobytes():
                raise ValueError('historical endpoint byte identity failed')
            endpoints += 1
        quality_row(key, 'finish_' + str(step), cost, values)
    if set(arrays) != expected_array_keys or len(arrays) != 720 or offset != 72 or len(new_trace) != 72 or comparisons != 1248:
        raise ValueError('array, trace or comparison coverage differs')
    for key in cohort_keys:
        for steps in (1, 7, 25):
            old_key = key.replace('_steps25', '_steps' + str(steps))
            values = measure(old_outputs[old_key+'__generated_standardized'], target, gallery, mean, std)
            quality_row(key, 'complete_' + str(steps), 2 * steps, values)
        for finish, full in ((1, 1), (7, 7)):
            a = next(r for r in rows if r['key'] == key and r['method'] == 'finish_' + str(finish))
            b = next(r for r in rows if r['key'] == key and r['method'] == 'complete_' + str(full))
            pairs.append({'key': key, 'finish': finish, 'complete': full,
                          'mse_finish_minus_complete': a['standardized_mse'] - b['standardized_mse'],
                          'cosine_finish_minus_complete': a['raw_target_cosine_valid_mean'] - b['raw_target_cosine_valid_mean'],
                          'additional_batch_nfe': a['single_path_batch_nfe'] - b['single_path_batch_nfe']})
    decoder = next(b for b in binding['definition']['bindings'] if b['model'] == 'image_decoder_net')
    shapes = {t['parameter']: t['shape'] for t in decoder['tensor_bindings']}
    mac, linear_calls = 0, 0
    for name, layer in ledger['image_flow']['layers'].items():
        out_dim, in_dim = shapes[name + '.weight']
        calls = 36 if name.startswith('context_proj.') else 72
        expected_mac = 8 * calls * in_dim * out_dim
        if (layer['calls'], layer['in_features'], layer['out_features'], layer['mac']) != (calls, in_dim, out_dim, expected_mac):
            raise ValueError('independent per-layer cost differs')
        mac += expected_mac
        linear_calls += calls
    if len(ledger['image_flow']['layers']) != 37 or mac != 39522926592 or linear_calls != 2592 or ledger['completed_calls'] != 72:
        raise ValueError('physical decoder ledger total differs')
    groups = []
    for method in sorted({r['method'] for r in rows}):
        for context in ('matched', 'cyclic_shift_1'):
            for posterior in ('mean', 'sampled', 'both'):
                selected = [r for r in rows if r['method'] == method and r['context'] == context and (posterior == 'both' or r['posterior'] == posterior)]
                groups.append({'method': method, 'context': context, 'posterior': posterior, 'cohorts': len(selected),
                               'batch_nfe_per_path': selected[0]['single_path_batch_nfe'],
                               'mse': average([r['standardized_mse'] for r in selected]),
                               'cosine': average([r['raw_target_cosine_valid_mean'] for r in selected])})
    baselines = {label: summarize(measure(x, target, gallery, mean, std)) for label, x in (('zero_standardized', np.zeros_like(target)), ('identity_input', target))}
    return {'metric_arrays_recomputed': 672, 'generated_arrays_identity_checked': 48, 'summary_fields_recomputed': 528,
            'comparisons': comparisons, 'endpoint_byte_equal': endpoints, 'trace_fields_equal': 432,
            'decoder_linear_mac': mac, 'batch_nfe_new': 72, 'sample_nfe_new': 576,
            'stored_tensor_hash_records_equal': 75, 'rows': rows, 'per_image': per_image,
            'fixed_grid_comparisons': pairs, 'groups': groups, 'baselines': baselines}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--run-bundle', type=Path, required=True)
    p.add_argument('--prefix-bundle', type=Path, required=True)
    p.add_argument('--original-root', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--source-commit', required=True)
    args = p.parse_args()
    if not re.fullmatch('[0-9a-f]{40}', args.source_commit):
        p.error('full source commit required')
    protocol_bytes = Path(__file__).with_name('INPUTS.json').read_bytes()
    protocol = json.loads(protocol_bytes)
    for name, digest in protocol['source_sha256'].items():
        checked(Path(__file__).with_name(name), digest)
    if np.__version__ != protocol['numpy_version']:
        raise ValueError('registered independent reader environment required')
    args.output.mkdir(parents=True, exist_ok=False)
    def timeout(signum, frame):
        raise TimeoutError('reader wall-time bound')
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(120)
    start, cpu = time.perf_counter(), time.process_time()
    checks, findings, fatal = [], {}, None
    with (args.output/'CASES.jsonl').open('x') as stream:
        def record(row):
            checks.append(row)
            stream.write(json.dumps(row, sort_keys=True, allow_nan=False)+'\n')
        try:
            findings = run(args, protocol, record)
        except BaseException:
            fatal = traceback.format_exc()
        stream.flush()
        os.fsync(stream.fileno())
    signal.alarm(0)
    failures = [x['case'] for x in checks if not x['passed']]
    result = {'schema': 'muni-terminal-independent-review-v1', 'source_commit': args.source_commit,
              'protocol_sha256': sha(protocol_bytes), 'complete': not fatal and not failures,
              'failures': failures, 'fatal': fatal, 'numpy': np.__version__, 'python': sys.version,
              'model_executed': False, 'producer_imported': False, 'training_steps': 0,
              'timing_scope': 'reader after imports and source checks',
              'wall_seconds': time.perf_counter()-start, 'cpu_seconds': time.process_time()-cpu,
              'peak_rss_platform_units': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, **findings}
    (args.output/'RESULT.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('rows','per_image','fixed_grid_comparisons','groups','baselines','python')}, allow_nan=False))
    return 0 if result['complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
