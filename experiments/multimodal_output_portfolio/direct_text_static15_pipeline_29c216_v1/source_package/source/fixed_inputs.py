"""Exact old Direct/reference admission and saved-word comparisons only."""
from pathlib import Path
import hashlib
import json
import struct
from fixed_io import compact, identity, read_exact
from fixed_checkpoint import local_pin
from mm4_inputs import file_read
from modal_recording import cost

META_KEYS = ('public_binding', 'after_manifest', 'hard_after', 'payload_comparisons',
             'old_status', 'old_reader_result', 'old_admission', 'reference_result', 'parameters',
             'training_status', 'training_logs', 'readback_status', 'readback_logs',
             'training_stdout', 'training_stderr', 'readback_stdout', 'readback_stderr')


def _body(tool):
    if (type(tool) is not dict or tool.get('isError') is not False
            or type(tool.get('content')) is not list or len(tool['content']) != 1
            or tool['content'][0].get('type') != 'text'):
        raise ValueError('One actual successful original normal tool response')
    return json.loads(tool['content'][0]['text'])


def _normal(meta, raw, role, job):
    status, logs = _body(meta[role + '_status']), _body(meta[role + '_logs'])
    if (status['job_id'] != job or logs['job_id'] != job or status['state'] != 'succeeded'
            or type(status['exit_code']) is not int or status['exit_code'] != 0
            or status.get('output_complete') is not True or status.get('output_durable') is not True
            or status.get('timed_out') is not False or status.get('cancelled') is not False):
        raise ValueError('Original terminal successful normal with complete durable streams')
    streams = {}
    for stream in ('stdout', 'stderr'):
        saved = raw[role + '_' + stream]
        v = logs[stream]
        if (v['offset'] != 0 or type(v['offset']) is not int or v['eof'] is not True
                or v['next_offset'] != len(saved) or v['size'] != len(saved)
                or bytes.fromhex(v['bytes_hex']) != saved
                or status['log_bytes'][stream] != {'seen': len(saved), 'stored': len(saved)}
                or status['log_truncated'][stream] is not False
                or status['log_synced'][stream] is not True or status['log_errors'][stream] is not None):
            raise ValueError('Original full raw stream offsets/EOF/bytes/status counters')
        streams[stream] = identity(saved)
    if raw[role + '_stderr']:
        raise ValueError('Pinned original zero stderr')
    # H text is an escaped preview in these original receipts. bytes_hex plus
    # the independently saved complete raw stream is the byte authority.
    final = json.loads(raw[role + '_stdout'].splitlines()[-1])
    if final.get('passed') is not True:
        raise ValueError('Original scientific/reader stdout successful final body')
    return {'job': job, 'streams': streams, 'final_body': final,
            'text_preview_not_reinterpreted_as_raw_bytes': True}


def _reference_controls(source, data, meta, raw):
    binding_raw = read_exact(source / 'REFERENCE_CONTROL_BINDING.json', 65536)
    binding = json.loads(binding_raw)
    if (binding.get('schema') != 'ndu.direct-text.saved-reference-control-binding.v1'
            or set(binding['files']) != {'process', 'root_admission', 'source_admission',
                                       'request', 'stdout', 'stderr', 'manifest'}):
        raise ValueError('Complete original reference subprocess control closure')
    raw['reference_control_binding'] = binding_raw
    original = {}
    parsed = {}
    for name, descriptor in binding['files'].items():
        value = file_read(local_pin(source, descriptor), 1 << 20)
        original[name] = value
        raw['reference_control_' + name] = value
        if name not in ('stdout', 'stderr'):
            parsed[name] = json.loads(value)
    process, admission, review = (parsed[name] for name in ('process', 'root_admission', 'source_admission'))
    reference = meta['reference_result']
    stdout = json.loads(original['stdout'])
    manifest = parsed['manifest']
    if (type(process['exit_code']) is not int or process['exit_code'] != 0 or process['timed_out'] is not False
            or process['stdout'] != identity(original['stdout'])
            or process['stderr'] != identity(original['stderr']) or original['stderr']
            or admission['normal'] != process or admission['passed'] is not True
            or admission['candidate_correct_all_eight'] is not True
            or admission['new_candidate_reference_calls'] != 8
            or admission['original_model_codec_native_calls'] != 0
            or admission['new_target_source_reads'] != 0
            or admission['result'] != identity(raw['reference_result'])
            or admission['manifest'] != identity(original['manifest'])
            or admission['full_members'] != manifest['members'] or len(manifest['members']) != 38
            or review['source_review_passed'] is not True
            or review['source'] != reference['source'] or review['protocol'] != reference['protocol']
            or parsed['request']['source_review'] != identity(original['source_admission'])
            or parsed['request']['auto_retry'] is not False or parsed['request']['timeout_seconds'] != 30
            or stdout['execution_passed'] is not True or stdout['error'] is not None
            or {k: stdout['result'][k] for k in ('bytes', 'sha256')} != identity(raw['reference_result'])
            or stdout['counts'] != reference['counts']):
        raise ValueError('Actual reference exit/full streams/review/result/manifest consistency')
    member_map = {v['path']: {k: v[k] for k in ('bytes', 'sha256')} for v in manifest['members']}
    if len(member_map) != len(manifest['members']):
        raise ValueError('No duplicate original reference members')
    for local, name in [('reference_result', 'RESULT.json'), ('parameters', 'PARAMETERS.json'),
                        ('T_weight', 'T_weight.f64le'), ('T_bias', 'T_bias.f64le')]:
        if member_map[name] != {k: data['files'][local][k] for k in ('bytes', 'sha256')}:
            raise ValueError('Reference parameter/result member binding')
    for slot in range(4):
        for row in range(2):
            if member_map['REF_%d_%d.RETURN.json' % (slot, row)] != {
                    k: data['files']['ref_%d_%d' % (slot, row)][k] for k in ('bytes', 'sha256')}:
                raise ValueError('Every actual saved94-class reference return')
    return {'scope': 'Actual root-controlled local reference subprocess, not Hepta/model',
            'process': process, 'root_admission': identity(original['root_admission']),
            'original_sources_were_reviewed': True,
            'complete_reference_control_raws_preserved': True}


def admit_metadata(source, data):
    source = Path(source)
    raw = {key: file_read(local_pin(source, data['files'][key]), 1 << 20) for key in META_KEYS}
    meta = {key: json.loads(value) for key, value in raw.items() if not key.endswith(('stdout', 'stderr'))}
    training = _normal(meta, raw, 'training', '1a2b8ca3700-49c7-99e')
    reader = _normal(meta, raw, 'readback', '1a2b8d1841a-49c7-a14')
    if (training['final_body']['archive'] != data['original_direct_archive']
            or reader['final_body']['result'] != identity(raw['old_reader_result'])):
        raise ValueError('Original normal binds the exact scientific archive and reader result')
    if (meta['old_status']['passed'] is not True or meta['old_status']['error'] is not None
            or meta['old_reader_result']['passed'] is not True
            or meta['old_reader_result']['archive'] != data['original_direct_archive']
            or meta['old_reader_result']['source_manifest_sha256'] != data['original_source_sha256']
            or meta['old_admission']['old_source']['sha256'] != data['original_parent_sha256']
            or meta['old_admission']['new_source']['sha256'] != data['original_source_sha256']):
        raise ValueError('Original passed source/result lineage')
    if (meta['after_manifest']['after'] != data['original_after_metadata']
            or meta['after_manifest']['frozen_base_identity'] != data['original_base_identity']
            or meta['after_manifest']['frozen_kernel_identity'] != data['original_kernel_identity']
            or identity(raw['public_binding']) != meta['old_admission']['input_binding']):
        raise ValueError('Exact same original after checkpoint, base/kernel and public inputs')
    reference = meta['reference_result']
    if (reference['schema'] != 'ndu.shared-text-construct.reference-result.v2'
            or reference['execution_passed'] is not True or reference['candidate_correct_all_eight'] is not True
            or reference['original_model_codec_native_calls'] != 0
            or reference['new_target_source_reads'] != 0
            or len(reference['rows']) != 8 or reference['parameters'] != meta['parameters']
            or reference['counts'] != {'F64_additions': 12784, 'F64_multiplications': 12784,
                'construction_durable_returns': 4, 'construction_requests': 4, 'construction_returns': 4,
                'firstmax_comparisons': 744, 'reference_durable_returns': 8,
                'reference_requests': 8, 'reference_returns': 8}):
        raise ValueError('Exact successful reference semantics; not an old model success')
    for key in ('T_weight', 'T_bias'):
        if {k: data['files'][key][k] for k in ('bytes', 'sha256')} != {k: reference['parameters'][key][k] for k in ('bytes', 'sha256')}:
            raise ValueError('Fixed chosen complete reference parameter words')
    reference_controls = _reference_controls(source, data, meta, raw)
    parts = {}
    for name in ('CHECKPOINT_METADATA.json', 'DEPENDENCIES.json'):
        path = source / 'vendor_direct' / name
        expected = data['source_inheritance']['vendor_direct/' + name]
        content = read_exact(path, 1 << 20, {k: expected[k] for k in ('bytes', 'sha256')})
        raw['original_source_' + name] = content
        parts[name] = json.loads(content)
    return {'schema': 'ndu.direct-text.fixed-static15.original-admission.v1',
            'meta': meta, 'complete_metadata_raw_returns': raw,
            'old_checkpoint_source_metadata': parts['CHECKPOINT_METADATA.json'],
            'exposed_export_dependencies': parts['DEPENDENCIES.json'],
            'original_training_normal': training, 'original_reader_normal': reader,
            'actual_reference_controls': reference_controls,
            'metadata_file_reads': 27, 'new_original_private_target_reads': 0,
            'candidate_math_or_model_calls': 0}


def load_reference(source, data, *, recorder):
    if recorder.rows:
        raise ValueError('Fresh saved-reference20-read/parse ledger')
    result = {}
    names = ['raw_after_0', 'raw_after_1']
    names += ['ref_%d_%d' % (slot, row) for slot in range(4) for row in range(2)]
    for key in names:
        raw = recorder.call('fixed.saved_reference.read', cost(), file_read,
                            local_pin(source, data['files'][key]), 1 << 20)
        result[key] = recorder.call('fixed.saved_reference.parse', cost(), json.loads, raw)
    if len(recorder.rows) != 20 or recorder.failed:
        raise ValueError('All10 complete saved raw returns and10 parsed returns')
    return result


def compare_reference(rows, saved, meta):
    word_checks, row_checks, payload_checks = [], [], []
    expected_rows = {(x['slot'], x['row']): x for x in meta['reference_result']['rows']}
    old_payload = {(x['row'], x['mode']): x for x in meta['payload_comparisons']['pairs']
                   if x['key'] == ['static', 15]}
    if set(expected_rows) != {(s, r) for s in range(4) for r in range(2)} or len(old_payload) != 8:
        raise ValueError('Complete fixed original comparison maps')
    for i, row in enumerate(rows):
        tape = row['common_static']['steps'][0].actuator_tape['text_tape']
        old = saved['raw_after_' + str(i)]
        selected = b''.join(tape.original_text[j, 33:127].tobytes(order='C') for j in tape.selected_positions)
        fields = {
            'packet': old['packet_identity'] == tape.packet_identity,
            'composed': old['composed_identity'] == tape.composed_identity,
            'state': old['state_identity'] == tape.state_identity,
            'features': tape.features.tobytes(order='C').hex() == old['features_words'],
            'head': selected.hex() == old['original_selected_words'],
            'beta': struct.pack('<d', tape.owner.beta).hex() == old['beta_word'],
            'positions': list(tape.selected_positions) == old['selected_positions'],
            'old_after_owner': old['actuator_identity'] == meta['after_manifest']['after']['actuator_identity'],
        }
        row_checks.append({'row': i, 'conditions': fields,
                           'actual_features': tape.features.tobytes(order='C'),
                           'actual_original_selected_head': selected})
        for slot, offset in enumerate(tape.selected_positions):
            reference = saved['ref_%d_%d' % (slot, i)]
            expected = expected_rows[slot, i]
            actual_bytes = tape.text_output[offset, 33:127].tobytes(order='C')
            if type(reference['output']) is not list or len(reference['output']) != 94:
                raise ValueError('All94 reference outputs')
            expected_bytes = b''.join(struct.pack('<d', x) for x in reference['output'])
            for c in range(94):
                a, b = actual_bytes[c*8:c*8+8], expected_bytes[c*8:c*8+8]
                word_checks.append({'row': i, 'slot': slot, 'class_ascii': 33+c,
                                    'actual_f64le': a.hex(), 'reference_f64le': b.hex(), 'equal': a == b})
            fields['prediction_slot_' + str(slot)] = (tape.predicted_ascii[slot] == reference['predicted_ascii']
                == expected['reference_prediction'] == expected['target'] == old['labels'][slot])
            fields['position_slot_' + str(slot)] = (expected['position'] == offset)
        for mode, raw in enumerate(row['emitted']['static', 15]['emitted']['payloads']):
            previous = old_payload[i, mode]
            current = identity(raw)
            same = current == {'bytes': previous['after_bytes'], 'sha256': previous['after_sha256']}
            payload_checks.append({'row': i, 'mode': mode, 'actual': current,
                'original_after': {'bytes': previous['after_bytes'], 'sha256': previous['after_sha256']},
                'same_raw_bytes_by_full_SHA': same, 'required_unchanged': mode != 0})
    passed = (len(word_checks) == 752 and all(x['equal'] for x in word_checks)
              and all(all(x['conditions'].values()) for x in row_checks)
              and all(x['same_raw_bytes_by_full_SHA'] for x in payload_checks if x['required_unchanged']))
    return {'schema': 'ndu.direct-text.fixed-static15.saved-reference-comparison.v1',
            'passed': passed, 'row_checks': tuple(row_checks), 'all_752_logit_words': tuple(word_checks),
            'payload_comparisons': tuple(payload_checks), 'numeric_payloads_required_unchanged': 6,
            'text_slots': 8, 'new_reference_model_or_codec_calls': 0,
            'all_full_actual_text_tapes_retained_separately': True,
            'candidate_gain_not_inferred_from_eight_character_identity': True}
