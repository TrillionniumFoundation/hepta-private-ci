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

archive_raw = (P / 'ORIGINALS.zip').read_bytes()
report = json.loads((P / 'ARCHIVE_REPORT.json').read_bytes())
receipt_raw = (P / 'RECEIPT.json').read_bytes()
receipt = json.loads(receipt_raw)
result_raw = (P / 'RESULT.json').read_bytes()
result = json.loads(result_raw)
after = json.loads((P / 'SOURCE_AFTER.json').read_bytes())
assert pin(archive_raw) == {'bytes': 6496114, 'sha256': '114b0407a10d6c593f74c51fb34b707a7725aa55010213234d52758a3385622c'}
assert exact_pin(report) == pin(archive_raw)
assert exact_pin(receipt['archive']) == exact_pin(result['archive']) == pin(archive_raw)
assert receipt['passed'] is True and receipt['role_succeeded'] is True
assert receipt['error'] is None and receipt['preservation_errors'] == []
assert receipt['result'] == pin(result_raw)
assert result['collection_complete'] is True and result['producer_reexecuted'] is False
assert result['historical_collector_status_unchanged'] == 'FAILED'
assert result['new_math_calls'] == 0 and result['root_review_flags_generated'] is False
with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
    names = z.namelist()
    assert len(names) == len(set(names)) == 154 == report['member_count']
    assert z.testzip() is None
    contents = {name: z.read(name) for name in names}
    assert set(report['members']) == set(names)
    for name, raw in contents.items():
        assert report['members'][name] == pin(raw), name
    index = json.loads(contents['collector/FILE_INDEX.json'])['files']
    assert set(index) == set(names) - {'collector/FILE_INDEX.json'}
    for name, want in index.items():
        assert pin(contents[name]) == want, name
    pre = json.loads(contents['collector/COLLECTION_PREARCHIVE.json'])
    installation = json.loads(contents['installation/transport/INSTALLATION.original.json'])
    assert pre['source_before'] == after == installation['sources']
    stage_obs = json.loads(contents['transport/producer_lifecycle/OBSERVATIONS.json'])
    stage_result = json.loads(contents['transport/producer_lifecycle/RESULT.json'])
    stage_receipt = json.loads(contents['transport/producer_lifecycle/RECEIPT.json'])
    assert stage_obs['source_before'] == stage_obs['source_after'] == after
    assert stage_obs['upload_before'] == stage_obs['upload_after']
    assert stage_obs['canonical'] == stage_result['canonical'] == pre['H_originals_before']
    assert stage_receipt['passed'] is True and stage_receipt['preservation_errors'] == []
    assert stage_receipt['error'] is None
    assert stage_receipt['result'] == pin(contents['transport/producer_lifecycle/RESULT.json'])
    assert stage_result['observations'] == pin(contents['transport/producer_lifecycle/OBSERVATIONS.json'])
    assert stage_result['source_after'] == pin(contents['transport/producer_lifecycle/SOURCE_AFTER.json'])
    assert stage_result['request'] == pin(contents['transport/producer_lifecycle/REQUEST.original.json'])
    assert stage_result['payload_bytes'] == 13023
    assert stage_result['canonical']['total_bytes'] == 13023
    stage_life = life(*[(BASE / 'producer_stage' / n).read_bytes() for n in
                       ['NORMAL.original.json', 'START.original.json', 'STATUS.original.json', 'LOGS.original.json']],
                      contents['transport/producer_lifecycle/RECEIPT.json'])
    source_counts = {}
    source_pins = {}
    source_archive_names = {'carrier': 'CARRIER_SOURCE_ORIGINALS.zip',
                            'origin_carrier': 'ORIGIN_CARRIER_SOURCE_ORIGINALS.zip',
                            'producer': 'PRODUCER_SOURCE_ORIGINALS.zip',
                            'reader': 'READER_SOURCE_ORIGINALS.zip'}
    for role in ('carrier', 'origin_carrier', 'producer', 'reader'):
        prefix = 'sources/' + role + '/'
        mfraw = contents[prefix + 'SOURCE_MANIFEST.json']
        mf = json.loads(mfraw)
        expected_names = set(mf['files']) | {'SOURCE_MANIFEST.json'}
        assert {n[len(prefix):] for n in names if n.startswith(prefix)} == expected_names
        assert set(after[role]['files']) == expected_names
        for name in expected_names:
            raw = contents[prefix + name]
            assert exact_pin(after[role]['files'][name]) == pin(raw)
            if name != 'SOURCE_MANIFEST.json':
                assert exact_pin(mf['files'][name]) == pin(raw)
        rawzip = contents['source_archives/' + source_archive_names[role]]
        assert installation['archives'][role] == pin(rawzip)
        with zipfile.ZipFile(io.BytesIO(rawzip)) as source_zip:
            assert len(source_zip.namelist()) == len(set(source_zip.namelist()))
            assert set(source_zip.namelist()) == expected_names
            assert source_zip.testzip() is None
            for name in expected_names:
                assert source_zip.read(name) == contents[prefix + name]
        source_counts[role] = len(expected_names)
        source_pins[role] = pin(mfraw)
    assert sum(source_counts.values()) == 113
    assert source_pins['producer']['sha256'] == '8c4330d478ee12b92df96cbb09ea15d7a66b6106b2ac7c6bfaf6e17c3538d418'
    assert source_pins['reader']['sha256'] == '4a345bd3ee6ccc6e6724c4625b2c00f87c0945461f465b436c43d89c43dd0684'
    assert source_pins['carrier']['sha256'] == '6df0ea594f2431fb6fd5636be3cefb469b3e30e9d775b70a0c4d69b2fdf9d00a'
    historical = {}
    for name in ('ORIGINALS.zip', 'ARCHIVE_REPORT.json', 'SOURCE_AFTER.json', 'RESULT.json', 'RECEIPT.json'):
        raw = contents['historical_failure/' + name]
        assert raw == (OLD / 'failed_collection' / name).read_bytes()
        assert pin(raw) == exact_pin(pre['historical_failed_collection'][name])
        historical[name] = pin(raw)
    original_after = json.loads(contents['historical_failure/SOURCE_AFTER.json'])
    assert original_after['producer'] == after['producer']
    assert original_after['reader'] == after['reader']
    assert original_after['carrier'] == after['origin_carrier']
    producer_outputs = {}
    for name in ('SOURCE_MANIFEST.original.json', 'SOURCE_BEFORE.json', 'SOURCE_AFTER.json',
                 'INPUT.original.json', 'ARITHMETIC.json', 'RESULT.json', 'RECEIPT.json'):
        raw = contents['role_output/' + name]
        assert raw == (OLD / 'producer_originals' / name).read_bytes()
        producer_outputs[name] = pin(raw)
    assert contents['role_output/SOURCE_BEFORE.json'] == contents['role_output/SOURCE_AFTER.json']
    assert contents['role_output/SOURCE_MANIFEST.original.json'] == contents['sources/producer/SOURCE_MANIFEST.json']
    assert contents['role_output/INPUT.original.json'] == contents['sources/producer/FIXED_INPUTS.json']
    for name in ('NORMAL.original.json', 'START.tool.original.json', 'STATUS.tool.original.json', '00_READ.tool.original.json'):
        assert contents['H/' + name] == (OLD / 'producer/lifecycle_inputs' / name).read_bytes()
    producer_life = life(contents['H/NORMAL.original.json'], contents['H/START.tool.original.json'],
                         contents['H/STATUS.tool.original.json'], contents['H/00_READ.tool.original.json'],
                         contents['role_output/RECEIPT.json'])
    assert producer_life['job_id'] == '1a2c84b7033-49c7-264e2'
    assert producer_life['request_fingerprint'] == 17236975884007473461
    assert result['lifecycle']['request_fingerprint'] == producer_life['request_fingerprint']
    assert contents['H/STDOUT.original'] == contents['role_output/RECEIPT.json']
    assert contents['H/STDERR.original'] == b''

collector_life = life(*[(BASE / 'producer_collection' / n).read_bytes() for n in
                       ['NORMAL.original.json', 'START.original.json', 'STATUS.original.json', 'LOGS.original.json']], receipt_raw)
assert collector_life['job_id'] == '1a2c8738e1d-49c7-26beb'
assert collector_life['request_fingerprint'] == 5056006314751151434
review_dir = BASE / 'reader_review'
review_dir.mkdir(exist_ok=True)
admission = {
    'schema': 'hepta.ndu.probability-dual.active-set.root-producer-actual-admission.v1',
    'passed': True, 'actual_runtime_host': 'rog', 'cloud_runtime_attestation': None,
    'producer_lifecycle': producer_life, 'transport_stage_lifecycle': stage_life,
    'collector_lifecycle': collector_life, 'collected_originals': pin(archive_raw),
    'archive_member_count': 154, 'all_member_hashes_CRC_EOF_checked': True,
    'source_manifest_pins': source_pins, 'source_file_counts': source_counts,
    'all_source_bytes_and_identity_snapshots_unchanged': True,
    'original_producer_outputs': producer_outputs, 'historical_failed_collection': historical,
    'historical_failure_status': 'FAILED', 'producer_reexecuted_for_transport': False,
    'root_check_project_imports': 0, 'root_check_mathematical_calls': 0,
    'independent_saved_mathematical_actual': None,
    'scope': 'Original producer successful lifecycle and complete source/input/output identity; independent saved mathematics remains pending.'
}
admission_raw = encoded(admission)
review = json.loads(contents['sources/reader/ROOT_REVIEW.template.json'])
review['passed'] = True
review['flags'] = {name: True for name in review['flags']}
review['bindings'] = {'reader_manifest': source_pins['reader'], 'producer_manifest': source_pins['producer'],
                      'producer_result': producer_outputs['RESULT.json'], 'producer_actual_admission': pin(admission_raw)}
assert review['expected_source_invariants'] == json.loads(contents['sources/reader/EXPECTED_SOURCE_INVARIANTS.json'])
review_raw = encoded(review)
for name, raw in [('PRODUCER_ACTUAL_ADMISSION.original.json', admission_raw), ('ROOT_REVIEW.reviewed.json', review_raw)]:
    with (review_dir / name).open('xb') as f:
        f.write(raw)
    print(name, json.dumps(pin(raw), sort_keys=True))
print(json.dumps({'producer': producer_life, 'collector': collector_life, 'source_file_counts': source_counts,
                  'all_archive_members_checked': len(names), 'review_flags': review['flags']}, sort_keys=True))
