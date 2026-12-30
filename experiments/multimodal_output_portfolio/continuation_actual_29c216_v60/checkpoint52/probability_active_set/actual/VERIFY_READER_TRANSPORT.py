"""Root stdlib-only byte, archive and lifecycle joins; no project/math import."""
from pathlib import Path
import hashlib
import io
import json
import zipfile

BASE = Path(__file__).resolve().parent
OLD = BASE.parent / 'root_probability_dual_active_set_execution_v1'
P = BASE / 'producer_collection_originals'
def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
def exact_pin(row):
    return {k: row[k] for k in ('bytes', 'sha256')}
def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
def inner(raw):
    value = json.loads(raw)
    assert value.get('isError') is False
    contents = [x['text'] for x in value['content'] if x.get('type') == 'text']
    assert len(contents) == 1
    return json.loads(contents[0])
def life(normal_raw, start_raw, status_raw, read_raw, stdout_raw):
    normal, start, status, page = json.loads(normal_raw), inner(start_raw), inner(status_raw), inner(read_raw)
    job = start['job']
    for key in ('args', 'cwd', 'executable', 'host', 'idempotency_key'):
        assert job[key] == normal[key], key
    assert job['env_keys'] == sorted(normal['env'])
    assert start['reused'] is False and start['local_record_pending'] is False
    assert job['launch_state'] == 'launched' and job['launch_error'] is None
    assert start['launch']['ok'] is True
    assert normal['timeout_seconds'] == 210 and normal['memory_max_bytes'] == 536870912
    assert normal['nice'] == 15 and normal['cpu_quota_percent'] == 100
    assert status['job_id'] == page['job_id'] == job['id']
    assert status['state'] == 'succeeded' and type(status['exit_code']) is int and status['exit_code'] == 0
    for key in ('output_complete', 'output_durable', 'terminal_publication_confirmed'):
        assert status[key] is True
    for key in ('timed_out', 'cancelled', 'automatic_retry'):
        assert status[key] is False
    for stream, expected in [('stdout', stdout_raw), ('stderr', b'')]:
        block = page[stream]
        raw = bytes.fromhex(block['bytes_hex'])
        assert raw == expected
        assert block['offset'] == 0 and block['eof'] is True
        assert block['next_offset'] == block['size'] == len(raw)
        assert status['log_bytes'][stream] == {'seen': len(raw), 'stored': len(raw)}
        assert status['log_synced'][stream] is True
        assert status['log_errors'][stream] is None and status['log_truncated'][stream] is False
    return {'job_id': job['id'], 'request_fingerprint': job['request_fingerprint'],
            'request_digest': job['request_digest'], 'normal': pin(normal_raw),
            'start': pin(start_raw), 'status': pin(status_raw), 'read': pin(read_raw),
            'stdout': pin(stdout_raw), 'stderr': pin(b''),
            'complete_durable_exit_zero': True, 'reused': False}

P = BASE / 'reader_collection_originals'
archive_raw = (P / 'ORIGINALS.zip').read_bytes()
assert pin(archive_raw) == {'bytes': 9207876, 'sha256': 'd629cdb3c13e2aaf2108505cc6ce86c9778655d88fdb09b756c4a3c876b018fe'}
report = json.loads((P / 'ARCHIVE_REPORT.json').read_bytes())
receipt_raw = (P / 'RECEIPT.json').read_bytes()
receipt = json.loads(receipt_raw)
result_raw = (P / 'RESULT.json').read_bytes()
result = json.loads(result_raw)
after = json.loads((P / 'SOURCE_AFTER.json').read_bytes())
assert receipt['passed'] is True and receipt['role_succeeded'] is True
assert receipt['error'] is None and receipt['preservation_errors'] == []
assert receipt['result'] == pin(result_raw)
assert result['collection_complete'] is True and result['role'] == 'reader'
assert result['producer_reexecuted'] is False and result['new_math_calls'] == 0
assert result['historical_collector_status_unchanged'] == 'FAILED'
assert exact_pin(report) == exact_pin(receipt['archive']) == exact_pin(result['archive']) == pin(archive_raw)
with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
    names = z.namelist()
    assert len(names) == len(set(names)) == report['member_count'] == 225
    assert z.testzip() is None
    data = {n: z.read(n) for n in names}
with zipfile.ZipFile(BASE / 'producer_collection_originals/ORIGINALS.zip') as z:
    old_data = {n: z.read(n) for n in z.namelist()}
assert set(report['members']) == set(data)
for n, b in data.items():
    assert report['members'][n] == pin(b), n
index = json.loads(data['collector/FILE_INDEX.json'])['files']
assert set(index) == set(data) - {'collector/FILE_INDEX.json'}
for n, want in index.items():
    assert want == pin(data[n]), n
pre = json.loads(data['collector/COLLECTION_PREARCHIVE.json'])
old_pre = json.loads(old_data['collector/COLLECTION_PREARCHIVE.json'])
assert pre['source_before'] == after == old_pre['source_before']
assert after == json.loads((BASE / 'producer_collection_originals/SOURCE_AFTER.json').read_bytes())
assert pre['original_producer_before'] == old_pre['original_producer_before']
assert pre['historical_failed_collection'] == old_pre['historical_failed_collection']
unchanged = []
for name in data:
    if name.startswith(('sources/', 'source_archives/', 'historical_failure/', 'installation/')):
        assert data[name] == old_data[name], name
        unchanged.append(name)
producer_names = sorted(n[len('producer_originals/'):] for n in data if n.startswith('producer_originals/'))
assert len(producer_names) == 7
for name in producer_names:
    assert data['producer_originals/' + name] == old_data['role_output/' + name]

stage_lifecycles = {}
for lane, folder in [('reader_review', 'reader_review_stage'), ('reader_lifecycle', 'reader_lifecycle_stage')]:
    prefix = 'transport/' + lane + '/'
    obs = json.loads(data[prefix + 'OBSERVATIONS.json'])
    res = json.loads(data[prefix + 'RESULT.json'])
    rec = json.loads(data[prefix + 'RECEIPT.json'])
    assert obs['source_before'] == obs['source_after'] == after
    assert obs['upload_before'] == obs['upload_after'] and obs['canonical'] == res['canonical']
    assert rec['passed'] is True and rec['error'] is None and rec['preservation_errors'] == []
    assert res['passed'] is True and res['new_math_calls'] == 0 and res['root_flags_generated'] is False
    assert rec['result'] == pin(data[prefix + 'RESULT.json'])
    for key, name in [('observations', 'OBSERVATIONS.json'), ('request', 'REQUEST.original.json'), ('source_after', 'SOURCE_AFTER.json')]:
        assert res[key] == pin(data[prefix + name])
    stage_lifecycles[lane] = life(*[(BASE / folder / n).read_bytes() for n in
                              ['NORMAL.original.json', 'START.original.json', 'STATUS.original.json', 'LOGS.original.json']],
                              data[prefix + 'RECEIPT.json'])
    if lane == 'reader_lifecycle':
        assert res['canonical'] == pre['H_originals_before']
for name in ['NORMAL_SAVED.json', 'PREPARATION.json', 'PREPARATION_RECEIPT.json', 'SOURCE_AFTER.json']:
    assert data['preparation/' + name] == (BASE / 'reader_preparation_originals' / name).read_bytes()
for name in ['NORMAL.original.json', 'START.tool.original.json', 'STATUS.tool.original.json', '00_READ.tool.original.json']:
    assert data['H/' + name] == (BASE / 'reader/lifecycle_inputs' / name).read_bytes()
assert data['H/BINDING.original.json'] == (BASE / 'reader/lifecycle_inputs/BINDING.json').read_bytes()
reader_life = life(data['H/NORMAL.original.json'], data['H/START.tool.original.json'],
                   data['H/STATUS.tool.original.json'], data['H/00_READ.tool.original.json'], data['role_output/RECEIPT.json'])
assert reader_life['job_id'] == '1a2c87b8d87-49c7-26d59' and reader_life['request_fingerprint'] == 9586146017808448376
assert result['lifecycle']['request_fingerprint'] == reader_life['request_fingerprint']
assert data['H/STDOUT.original'] == data['role_output/RECEIPT.json'] and data['H/STDERR.original'] == b''
for n in ['RECEIPT.json', 'PROCESS.json', 'SAVED_RESULT.json', 'positive/SAVED_RELATIONS.json']:
    assert data['role_output/' + n] == (BASE / 'reader_actual_small' / n).read_bytes()
assert data['role_output/SOURCE_MANIFEST.original.json'] == data['sources/reader/SOURCE_MANIFEST.json']
assert data['role_output/PRODUCER_MANIFEST.original.json'] == data['sources/producer/SOURCE_MANIFEST.json']
assert data['role_output/SOURCE_BEFORE.json'] == data['role_output/SOURCE_AFTER.json']
source_before = json.loads(data['role_output/SOURCE_BEFORE.json'])
assert source_before['files'] == after['reader']['files']
assert source_before['directories'] == after['reader']['directories']
assert data['role_output/INPUT_SNAPSHOTS_BEFORE.json'] == data['role_output/INPUT_SNAPSHOTS_AFTER.json']
input_snapshot = json.loads(data['role_output/INPUT_SNAPSHOTS_BEFORE.json'])
input_names = {'root_review': 'ROOT_REVIEW.original.json', 'producer_manifest': 'PRODUCER_MANIFEST.original.json',
               'producer_actual_admission': 'PRODUCER_ACTUAL_ADMISSION.original.json',
               'producer_result': 'positive/RESULT.original.json', 'fixed_input': 'positive/INPUT.original.json'}
assert set(input_snapshot) == set(input_names)
for role, name in input_names.items():
    assert exact_pin(input_snapshot[role]) == pin(data['role_output/' + name])
assert data['role_output/ROOT_REVIEW.original.json'] == (BASE / 'reader_review/ROOT_REVIEW.reviewed.json').read_bytes()
assert data['role_output/PRODUCER_ACTUAL_ADMISSION.original.json'] == (BASE / 'reader_review/PRODUCER_ACTUAL_ADMISSION.original.json').read_bytes()
assert data['role_output/positive/INPUT.original.json'] == old_data['role_output/INPUT.original.json']
assert data['role_output/positive/RESULT.original.json'] == old_data['role_output/RESULT.json']
assert data['role_output/positive/INPUT.original.json'] == data['sources/reader/provenance/FIXED_INPUTS.json']
role_receipt = json.loads(data['role_output/RECEIPT.json'])
assert role_receipt['passed'] is True and role_receipt['error'] is None and role_receipt['closing_errors'] == []
role_names = {n[len('role_output/'):] for n in data if n.startswith('role_output/')}
assert len(role_names) == 62
written = role_receipt['durable_written_before_process_receipt']
assert {r['path'] for r in written} == role_names - {'PROCESS.json', 'RECEIPT.json'} and len(written) == 60
for row in written:
    assert exact_pin(row) == pin(data['role_output/' + row['path']])
    assert {k: row[k] for k in ('bytes', 'sha256', 'token')} == pre['output_before']['files'][row['path']]
assert set(pre['output_before']['files']) == role_names
for name, desc in pre['output_before']['files'].items():
    assert exact_pin(desc) == pin(data['role_output/' + name])
process = json.loads(data['role_output/PROCESS.json'])
assert process['math_suite_started'] is True and process['producer_calls'] == process['root_constructions'] == 0
assert process['CPU'] == [90,120] and process['AS_bytes'] == 268435456
assert process['single_cpu'] == 1 and process['nice'] == 15 and process['work_close_absolute_seconds'] == [120,60,180]
assert process['elapsed_ns'] == 380512057
suite = json.loads(data['role_output/SAVED_RESULT.json'])
positive = json.loads(data['role_output/positive/SAVED_RELATIONS.json'])
assert suite['passed'] is True and positive['passed'] is True
assert suite['positive_case_count'] == 20 and suite['negative_count'] == 16 and suite['verify_invocations'] == 17
for key in ('producer_calls', 'producer_imports', 'root_constructions', 'additional_candidate_supports_created'):
    assert suite[key] == positive[key] == 0
expected_counts = {'atom_coordinates': 61, 'beta_zero_cases': 1, 'input_cases': 20,
                   'model_native_calls': 0, 'positive_beta_cases': 19, 'prefix_coordinate_checks': 127,
                   'prefix_records': 40, 'saved_root_witnesses': 39}
assert positive['counts'] == expected_counts and len(positive['records']) == 20
assert all(r['passed'] is True and r['unique_support_KKT_verified'] is True and r['pairwise_C_primary'] is True
           and r['value_status'] == 'LOCAL_WIDTH_MET' for r in positive['records'])
assert positive['records'][0]['gradient_status'] == 'BETA_ZERO_RIGHT_ONLY'
assert all(r['gradient_status'] == 'FINITE_INTERVALS' for r in positive['records'][1:])
for rec in suite['complete_artifacts_before_final_report']:
    assert exact_pin(rec) == pin(data['role_output/' + rec['path']])
rejections = []
assert len(suite['rejected_originals']) == 16
for row in suite['rejected_originals']:
    for key in ('input', 'result', 'rejection'):
        desc = row[key]
        assert exact_pin(desc) == pin(data['role_output/' + desc['path']])
    r = json.loads(data['role_output/' + row['rejection']['path']])
    assert row['rejected'] is True and r['rejected'] is True
    assert row['name'] == r['name'] and row['expected_code'] == r['expected_code'] == r['code']
    assert r['producer_reexecution'] is False and r['root_constructions'] == 0 and r['changed_paths']
    assert data['role_output/' + row['input']['path']] == data['role_output/positive/INPUT.original.json']
    assert encoded(json.loads(data['role_output/' + row['result']['path']])) != encoded(json.loads(data['role_output/positive/RESULT.original.json']))
    rejections.append({'name': row['name'], 'code': r['code'], 'changed_paths': r['changed_paths']})
collector_life = life(*[(BASE / 'reader_collection' / n).read_bytes() for n in
                       ['NORMAL.original.json', 'START.original.json', 'STATUS.original.json', 'LOGS.original.json']], receipt_raw)
assert collector_life['job_id'] == '1a2c87ddea2-49c7-26db9' and collector_life['request_fingerprint'] == 4323585246071648103
for stream, body in [('stdout', receipt_raw), ('stderr', b'')]:
    with (BASE / 'reader_collection' / (stream + '.bin')).open('xb') as f:
        f.write(body)
closure = {
    'schema': 'hepta.ndu.probability-dual.active-set.root-actual-closure.v1',
    'status': 'CLOSED_ORIGINAL_PRODUCER_AND_INDEPENDENT_SAVED_TWENTY_CASE_SCOPE',
    'passed': True, 'actual_runtime_host': 'rog', 'cloud_runtime_attestation': None,
    'reader_lifecycle': reader_life, 'reader_stage_lifecycles': stage_lifecycles,
    'reader_collector_lifecycle': collector_life, 'reader_archive': pin(archive_raw),
    'reader_archive_members': 225, 'reader_registered_output_files': 62,
    'producer_archive': pin((BASE / 'producer_collection_originals/ORIGINALS.zip').read_bytes()),
    'producer_archive_members': 154, 'whole_archive_member_hash_CRC_EOF_checked': True,
    'unchanged_source_archive_installation_historical_members': len(unchanged),
    'immutable_source_files': 113, 'original_producer_outputs_preserved': 7,
    'original_failed_collector_status': 'FAILED', 'producer_reexecuted_for_transport_or_reader': False,
    'saved_result': pin(data['role_output/SAVED_RESULT.json']), 'saved_relations': pin(data['role_output/positive/SAVED_RELATIONS.json']),
    'scientific_counts_reported_by_bound_independent_reader': expected_counts,
    'positive_cases': 20, 'negative_cases': 16, 'verify_invocations': 17,
    'reader_elapsed_ns': process['elapsed_ns'], 'value_status': 'LOCAL_WIDTH_MET',
    'zero_beta_gradient_status': 'BETA_ZERO_RIGHT_ONLY', 'other_gradient_status': 'FINITE_INTERVALS',
    'rejections': rejections, 'root_metadata_check_project_imports': 0, 'root_metadata_check_mathematical_calls': 0,
    'readback_proxy_failures_preserved': 8, 'incorrect_receipt_path_read_preserved': 1,
    'readback_resumed_same_immutable_archive': True,
    'limits': ['Fixed twenty-case exact saved arithmetic only.', 'No new model, training, native/HIA, natural conditional-law or globally optimal multimodal portfolio qualification.']
}
raw = encoded(closure)
with (BASE / 'ROOT_PROBABILITY_ACTIVE_SET_ACTUAL_CLOSURE.json').open('xb') as f:
    f.write(raw)
print(json.dumps({'closure': pin(raw), 'reader_lifecycle': reader_life, 'counts': expected_counts,
                  'negative_cases': len(rejections), 'unchanged_members': len(unchanged),
                  'archive_members': len(data), 'reader_elapsed_ns': process['elapsed_ns']}, sort_keys=True))

