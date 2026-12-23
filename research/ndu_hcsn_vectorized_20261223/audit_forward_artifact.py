"""Independent byte reconstruction and numeric checks of retained forward runs.

This reader never imports the candidate, its storage module or the phase model.
It verifies recorded arrays; it does not independently regenerate their physics.
"""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import zipfile
import numpy as np


PROTOCOL_SHA = '73bbb0fb306533f41611148dbf82ec0bf87f4a529bcfc67f7aff7c3281c05976'
TRACE_FIELDS = {'states', 'margins', 'channels', 'channel_slopes', 'inputs',
                'message_0', 'message_1', 'drives', 'stage_states', 'stage_rhs', 'stage_x_slopes'}
DECODED_FIELDS = {'first', 'hidden', 'latent', 'probabilities', 'image'}
BATCH_FIELDS = TRACE_FIELDS | DECODED_FIELDS | {'x'}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_zip(raw):
    archive = zipfile.ZipFile(io.BytesIO(raw))
    names = archive.namelist()
    require(len(names) == len(set(names)), 'Duplicate ZIP member')
    for name in names:
        path = PurePosixPath(name)
        require(not path.is_absolute() and '..' not in path.parts and '\\' not in name,
                'Unsafe ZIP member')
    require(archive.testzip() is None, 'ZIP CRC mismatch')
    return archive


def reconstruct_arrays(raw):
    archive = read_zip(raw)
    index = json.loads(archive.read('INDEX.json'))
    objects, arrays, visiting = index['objects'], {}, set()
    require(set(archive.namelist()) == {'INDEX.json'} | {r['member'] for r in objects.values()},
            'Array member set mismatch')

    def reconstruct(identity):
        if identity in arrays:
            return arrays[identity]
        require(identity in objects and identity not in visiting, 'Missing or cyclic array dependency')
        visiting.add(identity)
        item = objects[identity]
        require(item['member'] == 'objects/'+identity+'.bin', 'Array member identity')
        encoded = archive.read(item['member'])
        require(digest(encoded) == item['payload_sha256'], 'Encoded array mismatch')
        if item['encoding'] == 'raw':
            require(item['base'] is None, 'Raw array has a base')
            body = encoded
        else:
            require(item['encoding'] == 'xor', 'Unknown array encoding')
            base_array = reconstruct(item['base'])
            base = base_array.tobytes(order='C')
            require(len(base) == len(encoded), 'XOR length mismatch')
            require(item['dtype'] == base_array.dtype.str and tuple(item['shape']) == base_array.shape,
                    'XOR dtype or shape mismatch')
            body = np.bitwise_xor(np.frombuffer(encoded, np.uint8), np.frombuffer(base, np.uint8)).tobytes()
        dtype = np.dtype(item['dtype'])
        shape = tuple(item['shape'])
        require(not dtype.hasobject and all(type(n) is int and n >= 0 for n in shape), 'Invalid array layout')
        count = 1
        for n in shape:
            count *= n
        require(len(body) == count*dtype.itemsize and digest(body) == item['raw_sha256'], 'Raw array mismatch')
        prefix = json.dumps({'dtype': item['dtype'], 'shape': list(shape)},
                            sort_keys=True, separators=(',', ':')).encode()+b'\n'
        require(digest(prefix+body) == identity, 'Complete array identity mismatch')
        value = np.frombuffer(body, dtype=dtype).reshape(shape)
        require(np.isfinite(value).all(), 'Nonfinite retained array')
        arrays[identity] = value
        visiting.remove(identity)
        return value

    for identity in objects:
        reconstruct(identity)
    for case in index['cases'].values():
        for field in case.values():
            require(set(field) <= {'reference', 'candidate'} and bool(field), 'Unknown case role')
            require(all(identity in arrays for identity in field.values()), 'Missing case array')
    return index['cases'], arrays


def compare_case(fields, arrays, tolerances, channel=False):
    result = {}
    for name, pair in fields.items():
        if set(pair) != {'reference', 'candidate'}:
            result[name] = {'passed': False, 'reason': 'missing_role'}
            continue
        a, b = (arrays[pair[role]] for role in ('reference', 'candidate'))
        require(a.shape == b.shape and a.dtype == b.dtype, 'Compared array layout mismatch')
        kind = 'channel' if channel else ('decoded' if name in DECODED_FIELDS else 'trace')
        spec = tolerances[kind]
        difference = np.abs(b-a)
        allowance = spec['atol']+spec['rtol']*np.abs(a)
        result[name] = {'passed': bool(np.all(difference <= allowance)), 'elements': int(a.size),
                        'max_absolute': float(difference.max(initial=0)),
                        'max_tolerance_ratio': float((difference/allowance).max(initial=0))}
    return {'passed': all(v['passed'] for v in result.values()), 'fields': result}


def audit(archive_path, expected_sha, source_review):
    raw = archive_path.read_bytes()
    require(digest(raw) == expected_sha, 'Run archive SHA mismatch')
    archive = read_zip(raw)
    manifest = json.loads(archive.read('FILE_MANIFEST.json'))['files']
    require(set(archive.namelist()) == set(manifest) | {'FILE_MANIFEST.json'}, 'Outer manifest coverage')
    for name, item in manifest.items():
        body = archive.read(name)
        require(len(body) == item['bytes'] and digest(body) == item['sha256'], 'Outer file identity mismatch')
    source_files = source_review['source_files']
    for name, item in source_files.items():
        body = archive.read('candidate_source/'+name)
        require(len(body) == item['bytes'] and digest(body) == item['sha256'], 'Published source differs')
    protocol_raw = archive.read('candidate_source/QUALIFICATION_PROTOCOL.json')
    require(digest(protocol_raw) == PROTOCOL_SHA, 'Original qualification protocol differs')
    protocol = json.loads(protocol_raw)
    run = json.loads(archive.read('RUN_RECEIPT.json'))
    require(run['source_sha256'] == {name: item['sha256'] for name, item in source_files.items()},
            'Run source seal differs from public review')
    identities = json.loads(archive.read('INPUT_IDENTITIES.json'))
    require(identities['training_archive_sha256'] == protocol['training_archive_sha256']
            and identities['original_archive_sha256'] == protocol['original_archive_sha256'], 'Input archive pins differ')
    require(identities['decoded_data_keys'] == ['x', 'id'], 'Unexpected decoded data keys')
    for name, item in identities['sources'].items():
        path = name.replace('parent/', 'parent_source/', 1)
        body = archive.read(path)
        require(len(body) == item['bytes'] and digest(body) == item['sha256'], 'Parent/reference source bytes differ')
    require(digest(archive.read('parent_source/bridge.py')) == protocol['parent_bridge_sha256'],
            'Published scalar bridge pin differs')
    for name, expected in protocol['reference_sha256'].items():
        require(digest(archive.read('reference/'+name)) == expected, 'Published physical source pin differs')
    cases, arrays = reconstruct_arrays(archive.read('ARRAYS.zip'))
    spec = protocol['checkpoints']
    expected_real = {f'real/{seed}/{arm}/epoch_{epoch}/steps_{steps}'
                     for seed in spec['seeds'] for arm in spec['arms'] for epoch in spec['epochs']
                     for steps in protocol['real_inputs']['steps']}
    expected_synthetic = {f'synthetic/{body}/steps_{steps}'
                          for body in protocol['synthetic_network']['bodies']
                          for steps in protocol['synthetic_network']['steps']}
    expected = expected_real | expected_synthetic | {'channels', 'profile/reference'}
    benchmark, benchmark_summary = None, None
    if run['benchmark_requested']:
        benchmark = json.loads(archive.read('BENCHMARK_RESULTS.json'))
        performance = protocol['performance']
        require(benchmark['timed_pair_count'] == len(benchmark['timed']) == 54
                and benchmark['warmup_pair_count'] == len(benchmark['warmup']) == 6, 'Benchmark pair count')
        expected_timed = {f'timed/round_{repeat}/{seed}/{arm}/batch_{batch}'
                          for repeat in range(performance['rounds']) for seed in performance['seeds']
                          for arm in performance['arms'] for batch in performance['batch_sizes']}
        require({r['case'] for r in benchmark['timed']} == expected_timed, 'Benchmark case scope')
        for row in benchmark['timed']+benchmark['warmup']:
            expected.add(row['case']+'/final')
            if not row['passed']:
                expected.add(row['case']+'/failed_full_trace')
            require(all(t['wall_ns'] >= 0 and t['cpu_ns'] >= 0 for t in row['timings'].values()), 'Invalid duration')
        benchmark_summary = []
        for batch in performance['batch_sizes']:
            rows = [r for r in benchmark['timed'] if r['batch_size'] == batch]
            require(len(rows) == 18 and all(r['rows'] == batch for r in rows), 'Timed batch row count')
            wall = {role: sum(r['timings'][role]['wall_ns'] for r in rows)/1e9
                    for role in ('reference', 'candidate')}
            require(all(v > 0 for v in wall.values()), 'Nonpositive timed total')
            means = {role: value/(18*batch)*1000 for role, value in wall.items()}
            ratio = wall['reference']/wall['candidate']
            saved = [r for r in benchmark['summary'] if r['batch_size'] == batch]
            require(len(saved) == 1, 'Unique timing summary')
            saved = saved[0]
            require(saved['paired_calls'] == 18 and saved['rows_per_implementation'] == 18*batch,
                    'Timing summary row count')
            for role in wall:
                require(math.isclose(wall[role], saved['total_wall_seconds'][role], rel_tol=1e-14)
                        and math.isclose(means[role], saved['mean_ms_per_row'][role], rel_tol=1e-14),
                        'Independent total/mean differs')
            require(math.isclose(ratio, saved['reference_over_candidate_factor'], rel_tol=1e-14),
                    'Independent speed ratio differs')
            benchmark_summary.append({'batch_size': batch, 'paired_calls': 18,
                'rows_per_implementation': 18*batch, 'mean_ms_per_row': means,
                'reference_over_candidate_factor': ratio})
    require(set(cases) == expected, 'Full logical case coverage differs')
    results = {}
    for case, fields in cases.items():
        if case in expected_real:
            require(set(fields) == BATCH_FIELDS, 'Full real trace field coverage')
        elif case in expected_synthetic:
            require(set(fields) == TRACE_FIELDS, 'Full synthetic trace field coverage')
        elif case == 'channels':
            require(set(fields) == {'x', 'channels'}, 'Channel field coverage')
        elif case == 'profile/reference':
            require(set(fields) == BATCH_FIELDS and all(set(p) == {'reference'} for p in fields.values()),
                    'Original profile trace coverage')
            continue
        results[case] = compare_case(fields, arrays, protocol['tolerances'], channel=case == 'channels')
    points = arrays[cases['channels']['x']['reference']]
    boundary = protocol['frozen_system']['lower_boundary']
    upper = protocol['frozen_system']['upper_boundary']
    endpoint = (points <= boundary) | (points >= upper)
    ca = arrays[cases['channels']['channels']['reference']]
    cb = arrays[cases['channels']['channels']['candidate']]
    require(len(points) == 276 and np.array_equal(ca[endpoint], cb[endpoint]), 'Exact endpoint or channel point count')
    qualification = json.loads(archive.read('QUALIFICATION_RESULTS.json'))
    require(len(qualification['real']) == 48 and len(qualification['synthetic']) == 16, 'Recorded qualification scope')
    recorded_pass = bool(run['completed'] and run['passed'] and qualification['passed']
                         and run['source_unchanged'] and run['input_identities_unchanged'])
    numeric_pass = all(r['passed'] for r in results.values())
    return {'schema': 'hepta.ndu.vectorized-forward.independent-artifact-audit.v1',
            'passed': recorded_pass and numeric_pass, 'recorded_run_passed': recorded_pass,
            'independent_numeric_passed': numeric_pass, 'archive_bytes': len(raw),
            'archive_sha256': expected_sha, 'outer_files': len(manifest),
            'array_objects': len(arrays), 'reconstructed_unique_array_bytes': sum(a.nbytes for a in arrays.values()),
            'logical_cases': len(cases), 'real_cases': 48, 'synthetic_cases': 16, 'channel_points': 276,
            'endpoint_constants_exact': True, 'case_comparisons': results,
            'benchmark_requested': run['benchmark_requested'],
            'independent_recorded_timing_summary': benchmark_summary,
            'not_replayed': ['phase numerical dynamics', 'cProfile instrumentation', 'wall/CPU measurement',
                             'invalid-input exceptions', 'input/output immutability operations'],
            'scope': 'Independent lossless reconstruction, source identities, complete case coverage and frozen per-element tolerances. Recorded neural traces are not an independently regenerated physical solution.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', required=True, type=Path)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--source-review', type=Path, default=Path(__file__).parent/'PREEXECUTION_REVIEW.json')
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        result = audit(args.archive, args.sha256, json.loads(args.source_review.read_text()))
    except Exception as error:
        result = {'schema': 'hepta.ndu.vectorized-forward.independent-artifact-audit.v1',
                  'passed': False, 'error_type': type(error).__name__, 'error': str(error)}
    result['checker_sha256'] = digest(Path(__file__).read_bytes())
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'case_comparisons'}, sort_keys=True))
    if not result['passed']:
        raise SystemExit(1)
