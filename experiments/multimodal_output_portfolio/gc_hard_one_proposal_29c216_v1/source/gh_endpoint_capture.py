"""Copy actual GC hard endpoint words. No codec, native or interval recomputation.

This is a NEW 18-bundle capsule ABI, not the old N2 48-bundle capsule. A later
strict consumer must explicitly admit this source and its complete saved reader.
"""
from fractions import Fraction
from pathlib import Path
import struct
import numpy as np
import natural400_objective_adaptive_actor_native as original_ce
import gc_contract as C
import gh_io as io

def project(value):
    if type(value) is float:
        raw = struct.pack('<d', value)
        if (int.from_bytes(raw, 'little') >> 52) & 2047 == 2047: raise ValueError('Finite actual word')
        return {'$f64': raw.hex()}
    if type(value) is Fraction: return {'$ratio': [str(value.numerator), str(value.denominator)]}
    if type(value) is np.ndarray:
        if value.dtype.str != '<f8' or not np.isfinite(value).all(): raise ValueError('Actual original F64 array')
        return {'$f64_array': {'shape': list(value.shape), 'little_endian_hex': value.tobytes(order='C').hex()}}
    if type(value) is tuple: return {'$tuple': [project(x) for x in value]}
    if type(value) is list: return [project(x) for x in value]
    if type(value) is dict:
        if any(type(k) is not str for k in value): raise TypeError('Explicit string metadata fields')
        return {k: project(v) for k, v in value.items()}
    if value is None or type(value) in (str, int, bool): return value
    raise TypeError('No opaque live object in endpoint capsule: ' + type(value).__name__)

def capture(root, endpoint, rows, sealed, released, scores, tape, result_receipt, *,
            source_sha, run_identity, price_policy, retain):
    directory = io.directory(Path(root) / endpoint, exclusive=True)
    writer = io.Writer(directory, file_cap=4 << 20, count_cap=320, total_cap=32 << 20)
    files = []; problem = []; node_entries = []
    def put(name, raw, kind):
        pin = writer.raw(name, raw)
        value = {'path': name, 'bytes': pin['bytes'], 'sha256': pin['sha256'], 'kind': kind}
        files.append(value); return value
    def words(name, array, kind):
        if array.dtype.str != '<f8' or not np.isfinite(array).all(): raise ValueError('Finite endpoint F64 arrays')
        return dict(put(name, array.tobytes(order='C'), kind), shape=list(array.shape))
    for i, row in enumerate(rows):
        entries = []
        for j, key in enumerate(C.KEYS):
            node = row['nodes'][key]; hard = scores[i][key]
            emission = sealed['emitted'][i][key]
            prefix = 'row%02d/node%02d/' % (i, j)
            states = tuple(words(prefix + name + '.f64le', getattr(node['state'], name), 'physical_state')
                           for name in C.STATE_NAMES)
            raws = tuple(words(prefix + 'm%d.raw.f64le' % m, node['raws'][m], 'raw_state') for m in range(4))
            outputs = tuple(words(prefix + 'm%d.output.f64le' % m, node['outputs'][m], 'actual_output') for m in range(4))
            payloads = tuple(put(prefix + 'm%d.payload' % m, emission['value']['payloads'][m], 'actual_hard_payload')
                             for m in range(4))
            entry = {'key': list(key), 'node_identity': node['identity'],
                'output_identity': emission['output_identity'], 'generation_receipt': emission['receipt'],
                'hard_receipt': hard['receipt'], 'hard_return': project(hard['hard']),
                'state_files': states, 'raw_files': raws, 'output_files': outputs, 'payload_files': payloads,
                'path_budget': project(node['path_budget']), 'time_word': project(node['time'])}
            entries.append(entry)
        native = tuple(original_ce._step_record(s) for s in tape.native_steps[i])
        exact_entries = [{'key': ['static', 15] if tuple(e['key']) == ('stop',) else e['key'],
                          'hard_return': e['hard_return']} for e in entries]
        # Explicit mathematical port only: no old full48 table admission is claimed.
        problem.append({'row_identity': row['identity'], 'observation_identity': row['packet'].identity,
            'fee_identity': C.value_identity('gc-hard.original-fees', row['fees']), 'fees': project(row['fees']),
            'policy': {'log_words': [project(float(x)) for x in row['policy']['log_policy']]},
            'native_records': project(native), 'hard_entries': exact_entries})
        node_entries.append({'row': i, 'row_identity': row['identity'],
            'observation_identity': row['packet'].identity, 'owner_identity': row['owner'].identity,
            'control_identity': row['control'].identity, 'root_identity': row['root'].identity,
            'policy': project({k: row['policy'][k] for k in ('identity', 'log_policy', 'policy', 'allowed', 'inverse_temperature')}),
            'fees': project(row['fees']), 'native_records': project(native), 'entries': entries})
    body = {'schema': 'ndu.gc-hard.digital-endpoint-capsule.v1', 'endpoint': endpoint,
        'producer_source_manifest_sha256': source_sha, 'producer_run_binding_sha256': run_identity,
        'generation_identity': sealed['identity'], 'generation_receipt': sealed['receipt'],
        'target_release_receipt': released['receipt'], 'target_manifest_sha256': released['target_manifest_sha256'],
        'target_law_identity': released['value']['target_law_identity'],
        'cohort_identity': sealed['value']['cohort_identity'],
        'observation_identities': sealed['value']['observation_identities'],
        'result_receipt': result_receipt, 'scalar_graph_identity': tape.identity,
        'price_policy': project(price_policy), 'rows': node_entries, 'files': files,
        'retained_original_machine_columns': project(tuple(tape.columns)),
        'exact_normalized_problem_projection': problem,
        'exact_normalized_problem_not_evaluated': True,
        'actual_machine_J_uses_original_raw_log_CE': True,
        'different_from_old_48_bundle_capsule': True,
        'new_private_target_body_in_capsule': False,
        'postrun_normal_and_full_typed_reader_admission_required': True}
    ack = C.keep(retain, 'gh.endpoint.complete_word_binding', body)
    body['capture_receipt'] = ack
    raw = io.json_bytes(body)
    pin = put('CAPSULE.json', raw, 'new_gc_capsule')
    result = {'root': str(directory), 'capsule': pin, 'files': len(files), 'bytes': writer.bytes,
        'capture_receipt': ack, 'schema': body['schema'], 'interval_evaluations': 0}
    C.keep(retain, 'gh.endpoint.capsule_return', result)
    return result
