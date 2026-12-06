"""Fixed all-layer sufficient-statistic equivalence; not a network benchmark."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import traceback

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
BASE = HERE.parent
OLD = BASE.parent / 'deepafl_residual_20261205_f0372' / 'results'
sys.path.insert(0, str(BASE))

import numpy as np
import scipy
import sklearn
from sklearn.datasets import load_digits
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_info, threadpool_limits

import kernels
from study import maps_for


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def array_sha(value):
    value = np.ascontiguousarray(value)
    return hashlib.sha256(str(value.dtype).encode() + str(value.shape).encode()
                          + value.tobytes()).hexdigest()


def describe(value):
    return {'shape': list(value.shape), 'dtype': str(value.dtype), 'order': 'C',
            'nbytes': int(value.nbytes), 'sha256': array_sha(value)}


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n')


def append(path, value):
    with path.open('a') as stream:
        stream.write(encoded(value).decode() + '\n')


def difference(left, right, tolerance):
    error = left - right
    absolute = float(np.max(np.abs(error)))
    relative = float(np.linalg.norm(error) / max(1.0, np.linalg.norm(left), np.linalg.norm(right)))
    return {'max_absolute': absolute, 'relative_frobenius': relative,
            'pass': bool(absolute <= tolerance['max_absolute']
                         and relative <= tolerance['relative_frobenius'])}


def scatter(values, partitions, shape):
    combined = np.empty(shape, dtype=np.float64)
    for rows, value in zip(partitions, values):
        combined[rows] = value
    return combined


def make_packet(client, context, row_ids, arrays):
    metadata = {'client': client, 'context': context, 'row_ids': row_ids.tolist(),
                'row_count': len(row_ids),
                'arrays': {name: describe(value) for name, value in arrays.items()}}
    return {'metadata': metadata, 'arrays': arrays}


def validate_packets(packets, context, original_ids, partitions, expected_shapes):
    if sorted(p['metadata']['client'] for p in packets) != list(range(len(partitions))):
        raise ValueError('missing or duplicate client')
    all_rows = []
    for packet in packets:
        meta = packet['metadata']
        client = meta['client']
        if meta['context'] != context:
            raise ValueError('stale or incompatible statistic context')
        expected_ids = original_ids[partitions[client]].tolist()
        if meta['row_ids'] != expected_ids or meta['row_count'] != len(expected_ids):
            raise ValueError('row assignment mismatch')
        if set(packet['arrays']) != set(expected_shapes):
            raise ValueError('statistic names mismatch')
        for name, value in packet['arrays'].items():
            if (value.dtype != np.float64 or value.shape != expected_shapes[name]
                    or not np.isfinite(value).all() or describe(value) != meta['arrays'][name]):
                raise ValueError('statistic payload mismatch')
        all_rows.extend(meta['row_ids'])
    if len(all_rows) != len(set(all_rows)) or sorted(all_rows) != sorted(original_ids.tolist()):
        raise ValueError('source IDs are not a complete disjoint training partition')


def sum_arrays_unchecked(packets):
    """Only called after validation, or by the explicitly bypassed negative."""
    first = packets[0]['arrays']
    result = {name: np.zeros_like(value) for name, value in first.items()}
    for packet in sorted(packets, key=lambda p: p['metadata']['client']):
        for name, value in packet['arrays'].items():
            result[name] += value
    kernels.require_finite(*result.values())
    return result


def aggregate(packets, context, original_ids, partitions, shapes):
    # Admission is complete before allocating or accumulating any result matrix.
    validate_packets(packets, context, original_ids, partitions, shapes)
    return sum_arrays_unchecked(packets)


def solve_residual_statistics(a, g, w, gamma):
    if not np.isfinite(gamma) or gamma <= 0:
        raise ValueError('invalid global gamma')
    kernels.require_finite(a, g, w)
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        values, basis = kernels.eigen_psd(a)
        u, singulars, vt = np.linalg.svd(w, full_matrices=False)
        numerator = (basis.T @ g @ vt.T) * singulars[None, :]
        left = basis @ (numerator / (values[:, None] * singulars[None, :]**2 + gamma))
        kernels.require_finite(left, u, singulars)
    return {'kind': 'reduced', 'left': left, 'u': u, 'singulars': singulars}


def model_arrays(model):
    arrays = {'head': model['head']}
    for index, head in enumerate(model['ridge_heads']):
        arrays[f'ridge_head_{index}'] = head
    for index, layer in enumerate(model['layers']):
        arrays[f'left_{index}'] = layer['left']
        arrays[f'u_{index}'] = layer['u']
    return arrays


def reference(case, train_x, test_x, y, scaler, baseline_scores):
    name = f'seed{case["seed"]}_d{case["d"]}_r{case["r"]}'
    path = BASE / 'results' / (name + '_reduced.npz')
    initial, maps = maps_for(case)
    with np.load(path, allow_pickle=False) as saved:
        recipe = json.loads(str(saved['map_recipe_json']))
        if recipe['case'] != case or recipe['map_hashes'] != [array_sha(v) for v in [initial, *maps]]:
            raise ValueError('checkpoint map recipe mismatch')
        if not (np.array_equal(saved['scaler_mean'], scaler.mean_)
                and np.array_equal(saved['scaler_scale'], scaler.scale_)):
            raise ValueError('global train-only standardization mismatch')
        model = {'head': saved['head'].copy(), 'layers': [
            {'kind': 'reduced', 'left': saved[f'left{i}'].copy(), 'u': saved[f'u{i}'].copy()}
            for i in range(2)]}
    hidden = np.tanh(train_x @ initial)
    hidden_states = [hidden]
    heads = [kernels.ridge(hidden, y, case['lambda'])]
    for matrix, layer in zip(maps, model['layers']):
        f = np.tanh(hidden @ matrix)
        hidden = hidden + (f @ layer['left']) @ layer['u'].T
        hidden_states.append(hidden)
        heads.append(kernels.ridge(hidden, y, case['lambda']))
    scores = kernels.forward(test_x, initial, maps, model)
    return {'name': name, 'initial': initial, 'maps': maps, 'model': model,
            'hidden': hidden_states, 'heads': heads, 'scores': scores,
            'sealed_scores': baseline_scores[name + '_reduced'],
            'checkpoint_sha256': sha(path), 'recipe': recipe}


def context(base, phase, hidden_version, feature_version, head=None):
    return {**base, 'phase': phase, 'hidden_version': hidden_version,
            'feature_version': feature_version,
            'incoming_head_sha256': None if head is None else array_sha(head)}


def record_packets(output, case_name, phase, packets, raw_arrays, save_raw, diagnostics=None):
    for packet in packets:
        meta = packet['metadata']
        client = meta['client']
        row = {'case': case_name, 'phase': phase, 'metadata': meta,
               'training_numeric_payload_bytes': sum(v.nbytes for v in packet['arrays'].values()),
               'training_metadata_bytes': len(encoded(meta)),
               'raw_upload_arrays_saved': save_raw}
        if diagnostics is not None:
            row['diagnostic_D_not_uploaded'] = describe(diagnostics[client])
        append(output / 'client_statistics.jsonl', row)
        if save_raw:
            for key, value in packet['arrays'].items():
                raw_arrays[f'{phase}_client{client}_{key}'] = value
            if diagnostics is not None:
                raw_arrays[f'{phase}_client{client}_diagnostic_D'] = diagnostics[client]


def negative_case(payload, good_model, ref, train_y, test_x, original_ids, tolerance, output):
    packets = payload['packets']
    expected = payload['context']
    partitions = payload['partitions']
    previous = payload['previous']
    w, gamma, lam = payload['w'], payload['gamma'], payload['lambda']
    stale_f = payload['previous_features'][0]
    current_r = train_y[partitions[0]] - payload['hidden_before'][0] @ w
    bad_context = {**expected, 'feature_version': previous[0]['metadata']['context']['feature_version']}
    stale_feature = make_packet(0, bad_context, original_ids[partitions[0]],
                                {'A': stale_f.T @ stale_f, 'G': stale_f.T @ current_r})
    old_head_context = {**expected, 'incoming_head_sha256':
                        previous[0]['metadata']['context']['incoming_head_sha256']}
    head_mismatch = make_packet(0, old_head_context, original_ids[partitions[0]], packets[0]['arrays'])
    guards = []
    def current_fingerprint():
        return digest([{'metadata': p['metadata'],
                        'actual_arrays': {k: array_sha(v) for k, v in p['arrays'].items()}}
                       for p in packets])
    before = current_fingerprint()
    for name, bad in [('stale_feature_only', stale_feature),
                      ('exact_previous_round_replay', previous[0]),
                      ('incoming_head_metadata_only', head_mismatch)]:
        attempted = [bad, *packets[1:]]
        rejected, reason = False, None
        try:
            aggregate(attempted, expected, original_ids, partitions,
                      {'A': (stale_f.shape[1], stale_f.shape[1]), 'G': (stale_f.shape[1], 10)})
        except ValueError as error:
            rejected, reason = True, str(error)
        after = current_fingerprint()
        guards.append({'name': name, 'rejected_before_accumulation': rejected,
                       'reason': reason, 'unchanged_current_packets': before == after,
                       'attempted_metadata': bad['metadata']})
    # Deliberately bypass version admission only for this recorded negative.
    mixed = sum_arrays_unchecked([stale_feature, *packets[1:]])
    layer = solve_residual_statistics(mixed['A'], mixed['G'], w, gamma)
    hidden = [h + (f @ layer['left']) @ layer['u'].T
              for h, f in zip(payload['hidden_before'], payload['features'])]
    s = sum((h.T @ h for h in hidden), np.zeros((w.shape[0], w.shape[0])))
    t = sum((h.T @ train_y[rows] for h, rows in zip(hidden, partitions)), np.zeros_like(w))
    bad_head = np.linalg.solve(s + lam*np.eye(w.shape[0]), t)
    bad_model = {'layers': [good_model['layers'][0], layer], 'head': bad_head}
    bad_scores = kernels.forward(test_x, ref['initial'], ref['maps'], bad_model)
    good_scores = kernels.forward(test_x, ref['initial'], ref['maps'], good_model)
    checks = {'omega': difference(kernels.materialize(layer), kernels.materialize(good_model['layers'][1]), tolerance),
              'final_head': difference(bad_head, good_model['head'], tolerance),
              'test_scores': difference(bad_scores, good_scores, tolerance)}
    result = {'profile': 'seed17_d32_r24_clients4_residual1_client0',
              'guards': guards, 'bypass_is_not_a_passing_profile': True,
              'bypass_changes_only_one_clients_residual_feature_version': True,
              'current_residual_head_gamma_and_row_ids_unchanged': True,
              'bypass_differences': checks,
              'prediction_disagreements': int(np.sum(bad_scores.argmax(1) != good_scores.argmax(1))),
              'non_equivalence_demonstrated': not all(v['pass'] for v in checks.values()),
              'pass': all(g['rejected_before_accumulation'] and g['unchanged_current_packets'] for g in guards)
                      and not all(v['pass'] for v in checks.values())}
    np.savez_compressed(output / 'stale_feature_negative.npz',
                        stale_F=stale_f, current_F=payload['features'][0], current_R=current_r,
                        current_W=w, stale_A=stale_feature['arrays']['A'], stale_G=stale_feature['arrays']['G'],
                        mixed_A=mixed['A'], mixed_G=mixed['G'],
                        bad_left=layer['left'], bad_u=layer['u'], bad_head=bad_head,
                        bad_scores=bad_scores, good_scores=good_scores)
    dump(output / 'negative.json', result)
    return result


def fit_partition(case, count, ref, train_x, test_x, train_y, train_labels, original_ids,
                  partitions, protocol, output, setup_bytes):
    name = ref['name'] + f'_clients{count}'
    tolerance = protocol['tolerance']
    d, r, c = case['d'], case['r'], case['c']
    raw_arrays, ridge_heads, layers, checks, broadcasts = {}, [], [], [], []
    save_raw = d == 32
    upload_numeric = upload_metadata = diagnostic_bytes = 0
    base_context = {'schema': 'deepafl-federation-statistic-context.v1',
                    'split_sha256': protocol['inputs']['../deepafl_residual_20261205_f0372/results/split.json'],
                    'case': case, 'clients': count, 'dtype': 'float64',
                    'label_order': list(range(10)), 'residual_recipe': 'Y-H@current_global_W',
                    'regularization': 'raw sums; global lambda/gamma once; no client means',
                    'map_hashes': ref['recipe']['map_hashes']}
    hidden_version = digest({'initial_map': ref['recipe']['map_hashes'][0], 'scaler': protocol['scaler_recipe'],
                             'split': base_context['split_sha256']})
    hidden = [np.tanh(train_x[rows] @ ref['initial']) for rows in partitions]
    previous_packets = previous_features = negative_payload = None

    def collect(packets, phase, diagnostics=None):
        nonlocal upload_numeric, upload_metadata, diagnostic_bytes
        record_packets(output, name, phase, packets, raw_arrays, save_raw, diagnostics)
        upload_numeric += sum(sum(a.nbytes for a in p['arrays'].values()) for p in packets)
        upload_metadata += sum(len(encoded(p['metadata'])) for p in packets)
        if diagnostics is not None:
            diagnostic_bytes += sum(a.nbytes for a in diagnostics)

    def broadcast(phase, arrays):
        metadata = {'case': name, 'phase': phase, 'arrays': {k: describe(v) for k, v in arrays.items()}}
        broadcasts.append({'phase': phase, 'numeric_bytes_one_logical_copy': sum(v.nbytes for v in arrays.values()),
                           'metadata_bytes_one_logical_copy': len(encoded(metadata)), 'metadata': metadata})

    def ridge_phase(index):
        phase = f'ridge{index}'
        ctx = context(base_context, phase, hidden_version, hidden_version)
        packets = [make_packet(i, ctx, original_ids[rows], {'S': h.T @ h, 'T': h.T @ train_y[rows]})
                   for i, (rows, h) in enumerate(zip(partitions, hidden))]
        total = aggregate(packets, ctx, original_ids, partitions, {'S': (d, d), 'T': (d, c)})
        collect(packets, phase)
        all_hidden = scatter(hidden, partitions, (len(train_y), d))
        w = np.linalg.solve(total['S'] + case['lambda']*np.eye(d), total['T'])
        kernels.require_finite(w)
        local_checks = {'S_vs_current_central': difference(total['S'], all_hidden.T @ all_hidden, tolerance),
                        'T_vs_current_central': difference(total['T'], all_hidden.T @ train_y, tolerance),
                        'head_vs_current_central': difference(w, kernels.ridge(all_hidden, train_y, case['lambda']), tolerance),
                        'head_vs_sealed_trajectory': difference(w, ref['heads'][index], tolerance),
                        'hidden_vs_sealed_trajectory': difference(all_hidden, ref['hidden'][index], tolerance)}
        checks.append({'phase': phase, 'global_lambda_additions': 1, 'client_lambda_additions': 0,
                       'aggregates': {k: describe(v) for k, v in total.items()}, 'checks': local_checks,
                       'pass': all(v['pass'] for v in local_checks.values())})
        ridge_heads.append(w)
        broadcast(phase, {'W': w})
        return w

    w = ridge_phase(0)
    for index, matrix in enumerate(ref['maps']):
        phase = f'residual{index}'
        feature_version = digest({'hidden': hidden_version, 'map': array_sha(matrix), 'activation': 'tanh'})
        ctx = context(base_context, phase, hidden_version, feature_version, w)
        features = [np.tanh(h @ matrix) for h in hidden]
        residuals = [train_y[rows] - h @ w for rows, h in zip(partitions, hidden)]
        packets = [make_packet(i, ctx, original_ids[rows], {'A': f.T @ f, 'G': f.T @ residual})
                   for i, (rows, f, residual) in enumerate(zip(partitions, features, residuals))]
        # Independent association: do not use the already computed G_i as this oracle.
        direct_d = [f.T @ (residual @ w.T) for f, residual in zip(features, residuals)]
        total = aggregate(packets, ctx, original_ids, partitions, {'A': (r, r), 'G': (r, c)})
        collect(packets, phase, direct_d)
        f_all = scatter(features, partitions, (len(train_y), r))
        residual_all = scatter(residuals, partitions, (len(train_y), c))
        d_direct = sum(direct_d, np.zeros((r, d)))
        layer = solve_residual_statistics(total['A'], total['G'], w, case['gamma'])
        current_reference = kernels.reduced_update(f_all, residual_all, w, case['gamma'])
        local_checks = {'A_vs_current_central': difference(total['A'], f_all.T @ f_all, tolerance),
                        'G_vs_current_central': difference(total['G'], f_all.T @ residual_all, tolerance),
                        'D_independent_vs_GW': difference(d_direct, total['G'] @ w.T, tolerance),
                        'omega_vs_current_central': difference(kernels.materialize(layer), kernels.materialize(current_reference), tolerance),
                        'omega_vs_sealed': difference(kernels.materialize(layer), kernels.materialize(ref['model']['layers'][index]), tolerance)}
        if case['seed'] == 17 and d == 32 and count == 4 and index == 1:
            negative_payload = {'packets': packets, 'context': ctx, 'previous': previous_packets,
                                'previous_features': previous_features, 'hidden_before': hidden,
                                'features': features, 'partitions': partitions, 'w': w,
                                'gamma': case['gamma'], 'lambda': case['lambda']}
        old_hidden = scatter(hidden, partitions, (len(train_y), d))
        hidden = [h + (f @ layer['left']) @ layer['u'].T for h, f in zip(hidden, features)]
        local_checks['increment_vs_current_central'] = difference(
            scatter(hidden, partitions, (len(train_y), d)), old_hidden + current_reference['delta'], tolerance)
        checks.append({'phase': phase, 'global_gamma_additions': 1, 'client_gamma_additions': 0,
                       'all_min_d_c_singular_directions_retained': int(layer['singulars'].size),
                       'aggregates': {k: describe(v) for k, v in total.items()},
                       'direct_D': describe(d_direct), 'checks': local_checks,
                       'pass': all(v['pass'] for v in local_checks.values())})
        layers.append(layer)
        broadcast(phase, {'L': layer['left'], 'U': layer['u']})
        hidden_version = digest({'parent': hidden_version, 'feature': feature_version,
                                 'L': array_sha(layer['left']), 'U': array_sha(layer['u'])})
        previous_packets, previous_features = packets, features
        w = ridge_phase(index + 1)
    model = {'layers': layers, 'head': w, 'ridge_heads': ridge_heads}
    scores = kernels.forward(test_x, ref['initial'], ref['maps'], model)
    final_checks = {'head': difference(w, ref['model']['head'], tolerance),
                    'test_scores': difference(scores, ref['sealed_scores'], tolerance),
                    'prediction_disagreements': int(np.sum(scores.argmax(1) != ref['sealed_scores'].argmax(1)))}
    arrays = model_arrays(model)
    arrays['test_scores'] = scores
    for index, rows in enumerate(partitions):
        arrays[f'client{index}_original_ids'] = original_ids[rows]
    np.savez_compressed(output / (name + '_model_and_scores.npz'), **arrays)
    if save_raw:
        np.savez_compressed(output / (name + '_all_client_statistics.npz'), **raw_arrays)
    new_per_client = 8*(3*(d*d+d*c)+2*(r*r+r*c))
    old_per_client = 8*(3*(d*d+d*c)+2*(r*r+r*d))
    broadcast_numeric = sum(b['numeric_bytes_one_logical_copy'] for b in broadcasts)
    broadcast_metadata = sum(b['metadata_bytes_one_logical_copy'] for b in broadcasts)
    expected_broadcast = 8*(3*d*c+2*c*(r+d))
    accounting_pass = upload_numeric == count*new_per_client and broadcast_numeric == expected_broadcast
    result = {'name': name, 'case': case, 'clients': count,
              'partition': [{'client': i, 'row_count': len(rows), 'original_ids_sha256': array_sha(original_ids[rows]),
                             'label_counts': np.bincount(train_labels[rows], minlength=10).tolist()}
                            for i, rows in enumerate(partitions)],
              'phases': checks, 'final_checks': final_checks,
              'logical_bytes': {'float64_numeric_upload_per_client_new': new_per_client,
                                'float64_numeric_upload_per_client_prior_D': old_per_client,
                                'actual_array_nbytes_upload_total_new': upload_numeric,
                                'numeric_upload_total_prior_D': count*old_per_client,
                                'actual_metadata_encoding_upload_total_new': upload_metadata,
                                'broadcast_numeric_one_copy_new': broadcast_numeric,
                                'broadcast_numeric_one_copy_prior_dense_Omega': 8*(3*d*c+2*r*d),
                                'broadcast_numeric_unicast_total_new': count*broadcast_numeric,
                                'broadcast_metadata_one_copy_new': broadcast_metadata,
                                'broadcast_metadata_unicast_total_new': count*broadcast_metadata,
                                'setup_manifest_one_copy': setup_bytes,
                                'setup_manifest_unicast_total': count*setup_bytes,
                                'diagnostic_D_bytes_not_in_training_upload': diagnostic_bytes,
                                'accounting_matches_actual_array_nbytes': accounting_pass},
              'broadcasts': broadcasts, 'raw_all_upload_arrays_saved': save_raw,
              'pass': all(p['pass'] for p in checks) and final_checks['head']['pass']
                      and final_checks['test_scores']['pass'] and final_checks['prediction_disagreements'] == 0
                      and accounting_pass}
    if negative_payload is not None:
        result['negative'] = negative_case(negative_payload, model, ref, train_y, test_x,
                                           original_ids, tolerance, output)
    dump(output / (name + '.json'), result)
    print(encoded({'phase': 'case_complete', 'case': name, 'pass': result['pass'],
                   'test_score_max_error': final_checks['test_scores']['max_absolute'],
                   'disagreements': final_checks['prediction_disagreements']}).decode(), flush=True)
    return result


def run(output):
    protocol = json.loads((HERE / 'PROTOCOL.json').read_text())
    frozen = json.loads((HERE / 'FROZEN.json').read_text())
    for name, expected in frozen['files'].items():
        if sha(HERE / name) != expected:
            raise ValueError('frozen follow-up source/protocol changed: ' + name)
    for name, expected in protocol['inputs'].items():
        if sha(BASE / name) != expected:
            raise ValueError('sealed input changed: ' + name)
    output.mkdir(exist_ok=False)
    dump(output / 'run_lock.json', {'frozen_manifest_sha256': sha(HERE / 'FROZEN.json'),
          'source_and_protocol': frozen, 'sealed_inputs': protocol['inputs'],
          'git_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=HERE, text=True).strip(),
          'python': platform.python_version(), 'numpy': np.__version__, 'scipy': scipy.__version__,
          'sklearn': sklearn.__version__, 'threadpools': threadpool_info(),
          'no_timing_or_network_measurement': True})
    split = json.loads((OLD / 'split.json').read_text())
    x, labels = load_digits(return_X_y=True)
    if array_sha(x) != split['x_sha256'] or array_sha(labels) != split['y_sha256']:
        raise ValueError('digits source mismatch')
    train = np.asarray(split['train'], dtype=np.int64)
    test = np.asarray(split['test'], dtype=np.int64)
    validation = np.asarray(split['validation'], dtype=np.int64)
    if len(set(train) | set(test) | set(validation)) != len(x):
        raise ValueError('original split does not cover distinct source IDs')
    if set(train) & (set(test) | set(validation)) or set(test) & set(validation):
        raise ValueError('original split overlaps')
    scaler = StandardScaler().fit(x[train])
    train_x, test_x = scaler.transform(x[train]), scaler.transform(x[test])
    train_y = np.eye(10)[labels[train]]
    np.savez_compressed(output / 'source_and_split.npz', x=x, labels=labels, train=train, test=test,
                        validation=validation, scaler_mean=scaler.mean_, scaler_scale=scaler.scale_)
    results, baselines = [], []
    with np.load(BASE / 'results' / 'predictions.npz', allow_pickle=False) as sealed_scores:
        for case in protocol['cases']:
            ref = reference(case, train_x, test_x, train_y, scaler, sealed_scores)
            baseline_checks = {'decoded_scores': difference(ref['scores'], ref['sealed_scores'], protocol['tolerance']),
                               'replayed_final_ridge': difference(ref['heads'][-1], ref['model']['head'], protocol['tolerance'])}
            baselines.append({'case': case, 'checkpoint_sha256': ref['checkpoint_sha256'],
                              'checks': baseline_checks, 'pass': all(v['pass'] for v in baseline_checks.values())})
            setup = {'schema': 'deepafl-federation-shared-setup.v1', 'case': case, 'recipe': ref['recipe'],
                     'split_sha256': sha(OLD / 'split.json'), 'scaler_mean': scaler.mean_.tolist(),
                     'scaler_scale': scaler.scale_.tolist(), 'class_order': list(range(10)),
                     'numpy_version': np.__version__, 'activation': 'tanh',
                     'maps_regenerated_locally_from_exact_sealed_recipe': True}
            setup_path = output / (ref['name'] + '_setup.json')
            setup_path.write_bytes(encoded(setup))
            ordered = np.lexsort((train, labels[train]))
            for count in protocol['client_counts']:
                partitions = [part.astype(np.int64) for part in np.array_split(ordered, count)]
                if sorted(np.concatenate(partitions).tolist()) != list(range(len(train))):
                    raise ValueError('partition lost or duplicated a source row')
                results.append(fit_partition(case, count, ref, train_x, test_x, train_y, labels[train],
                                             train, partitions, protocol, output, setup_path.stat().st_size))
    summary = {'schema': 'deepafl-federation-followup-result.v1', 'cases': results, 'baselines': baselines,
               'passed_cases': sum(r['pass'] for r in results), 'case_count': len(results),
               'negative_pass': all(r['negative']['pass'] for r in results if 'negative' in r),
               'all_pass': all(r['pass'] for r in results) and all(b['pass'] for b in baselines)
                           and any('negative' in r for r in results)
                           and all(r['negative']['pass'] for r in results if 'negative' in r),
               'limitations': protocol['limitations'],
               'evidence_storage': protocol['evidence_storage']}
    dump(output / 'report.json', summary)
    manifest = {str(p.relative_to(output)): {'sha256': sha(p), 'bytes': p.stat().st_size}
                for p in sorted(output.iterdir()) if p.is_file()}
    dump(output / 'MANIFEST.json', manifest)
    print(encoded({'phase': 'complete', 'case_count': len(results),
                   'passed_cases': summary['passed_cases'], 'all_pass': summary['all_pass']}).decode(), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.parent != HERE or output.exists():
        raise SystemExit('output must be a new immediate child of the owned follow-up directory')
    with threadpool_limits(limits=1):
        try:
            run(output)
        except Exception as exc:
            fatal = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
            if output.is_dir():
                dump(output / 'fatal.json', fatal)
            print(encoded({'phase': 'fatal', **fatal}).decode(), flush=True)
            raise
