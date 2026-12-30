"""Metadata-only complete original collection. No candidate imports or mathematics."""
from pathlib import Path
import base64
import hashlib
import io
import json
import zipfile

B = Path('/workspace/library-files/hepta_private_ci_29c21622_work')
R = B / 'root_hybrid_jump_exact_execution_v1r1'
S = B / 'ndu_theory/hybrid_jump_ndu_exact_v1r1'
D = B / 'ndu_theory/hybrid_jump_ndu_exact_v1r1_delivery'
REMOTE = '/home/qian-qi/HeptaRuntimeTasks/ndu-hybrid-jump-exact-29c21622-v1r1'
SHA = 'c8ece65274a03cffb5fc595f6d530ebb3afc29edf4c7424cf512214898421640'

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def enc(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')

def same(a, b):
    return enc(a) == enc(b)

def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(raw)
    assert path.read_bytes() == raw

def original(path):
    outer = json.loads(path.read_bytes())
    assert outer.get('isError') is False
    texts = [x['text'] for x in outer['content'] if x.get('type') == 'text']
    assert len(texts) == 1
    return json.loads(texts[0])

def assemble(tag, name, expected):
    chunks = sorted((R / 'remote_reads').glob(tag + '.*.READ.json'))
    data = bytearray()
    version = None
    for index, path in enumerate(chunks):
        value = original(path)
        raw = base64.b64decode(value['data_base64'], validate=True)
        assert value['offset'] == len(data) and value['next_offset'] == len(data) + len(raw)
        assert value['chunk_sha256'] == pin(raw)['sha256'] and value['size'] == expected['bytes']
        if version is None:
            version = value['version']
        assert value['version'] == version
        assert value['eof'] is (index == len(chunks) - 1)
        part = Path(str(path).removesuffix('.READ.json') + '.part')
        assert part.read_bytes() == raw
        data.extend(raw)
    raw = bytes(data)
    assert pin(raw) == expected
    put(R / 'producer_originals' / name, raw)
    return raw

start = original(R / 'producer/START.original.json')
status = original(R / 'producer/STATUS.original.json')
logs = original(R / 'producer/LOGS.original.json')
normal_raw = (R / 'producer/NORMAL.original.json').read_bytes()
normal = json.loads(normal_raw)
job = start['job']['id']
assert job == status['job_id'] == logs['job_id'] == '1a2c8979358-49c7-27253'
for name in ('host', 'executable', 'args', 'cwd', 'idempotency_key'):
    assert same(start['job'][name], normal[name])
assert start['job']['env_keys'] == [] and start['job']['launch_state'] == 'launched'
assert start['reused'] is False
assert status['state'] == 'succeeded' and type(status['exit_code']) is int and status['exit_code'] == 0
for name in ('output_complete', 'output_durable', 'terminal_publication_confirmed'):
    assert status[name] is True
for name in ('timed_out', 'cancelled', 'automatic_retry'):
    assert status[name] is False
stream_bytes = {}
for name in ('stdout', 'stderr'):
    record = logs[name]
    body = bytes.fromhex(record['bytes_hex'])
    assert record['offset'] == 0 and record['eof'] is True
    assert record['size'] == record['next_offset'] == len(body)
    assert status['log_bytes'][name] == {'seen': len(body), 'stored': len(body)}
    assert status['log_truncated'][name] is False and status['log_synced'][name] is True
    assert status['log_errors'][name] is None
    stream_bytes[name] = body
assert stream_bytes['stderr'] == b''
receipt = json.loads(stream_bytes['stdout'])
assert receipt['passed'] is True and receipt['error'] is None and receipt['preservation_errors'] == []
assert receipt['role'] == 'producer' and receipt['source_manifest'] == SHA
receipt_raw = assemble('producer_receipt', 'RECEIPT.json', pin(stream_bytes['stdout']))
assert receipt_raw == stream_bytes['stdout']
report_raw = assemble('producer_report', 'ARCHIVE_REPORT.json', receipt['report'])
archive_raw = assemble('producer_archive', 'ORIGINALS.zip', receipt['archive'])
report = json.loads(report_raw)
assert report['archive'] == pin(archive_raw) and report['member_count'] == 45
assert report['complete_EOF_CRC_SHA'] is True
expected = {'REQUEST.original.json', 'ROOT_REVIEW.original.json', 'SOURCE_MANIFEST.original.json',
            'SOURCE_BEFORE.json', 'SOURCE_AFTER.json', 'SOURCE_ORIGINALS.zip', 'FIXED_INPUT.original.json',
            'INPUT_SNAPSHOTS_BEFORE.json', 'INPUT_SNAPSHOTS_AFTER.json', 'PROCESS.json', 'WORK_STATE.json',
            'RESULT.json', 'OUTPUT_MANIFEST.json'}
expected |= {'CASE_C%02d.json' % i for i in range(16)} | {'NEGATIVE_N%02d.json' % i for i in range(16)}
with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
    assert len(z.namelist()) == len(expected) and set(z.namelist()) == expected and z.testzip() is None
    members = {name: z.read(name) for name in z.namelist()}
pins = {name: pin(raw) for name, raw in members.items()}
assert same(report['members'], pins)
assert report['expanded_bytes'] == sum(len(raw) for raw in members.values())
manifest = json.loads(members['OUTPUT_MANIFEST.json'])
assert same(manifest['files'], {k: v for k, v in pins.items() if k != 'OUTPUT_MANIFEST.json'})
assert members['SOURCE_MANIFEST.original.json'] == (S / 'SOURCE_MANIFEST.json').read_bytes()
assert members['SOURCE_ORIGINALS.zip'] == (D / 'SOURCE_ORIGINALS.zip').read_bytes()
assert members['FIXED_INPUT.original.json'] == (S / 'inputs/FIXED_CASES.json').read_bytes()
assert members['SOURCE_BEFORE.json'] == members['SOURCE_AFTER.json']
snapshot = json.loads(members['SOURCE_BEFORE.json'])
mf = json.loads(members['SOURCE_MANIFEST.original.json'])
assert set(snapshot['files']) == set(mf['files']) | {'SOURCE_MANIFEST.json'}
for name, record in snapshot['files'].items():
    assert record['pin'] == pin((S / name).read_bytes())
assert members['INPUT_SNAPSHOTS_BEFORE.json'] == members['INPUT_SNAPSHOTS_AFTER.json']
assert members['REQUEST.original.json'] == normal['stdin'].encode()
assert members['ROOT_REVIEW.original.json'] == (R / 'producer/ROOT_PRODUCER_REVIEW.reviewed.json').read_bytes()
request = json.loads(members['REQUEST.original.json'])
for role, member in [('root_review', 'ROOT_REVIEW.original.json'), ('source_archive', 'SOURCE_ORIGINALS.zip')]:
    descriptor = request[role]
    assert {k: descriptor[k] for k in ('bytes', 'sha256')} == pins[member]
    saved = json.loads(members['INPUT_SNAPSHOTS_BEFORE.json'])[role]
    assert saved['pin'] == pins[member] and saved['path'] == descriptor['path']
    assert saved['streaming_archive'] is False and saved['token'][5] == pins[member]['bytes']
state = json.loads(members['WORK_STATE.json'])
assert state['work_completed'] is True and state['source_after_verified'] is True and state['input_after_verified'] is True
assert state['error'] is None and state['preservation_errors'] == []
process = json.loads(members['PROCESS.json'])
assert process['source_manifest'] == SHA and process['math_invocations'] == 1 and process['math_returned'] is True
assert process['other_role_math_modules'] == [] and process['math_modules'] == ['hj_words', 'hj_solver', 'hj_producer']
assert process['work_close_absolute_seconds'] == [120, 60, 180] and len(process['affinity']) == 1 and process['nice'] >= 15
assert process['actual_rlimits'] == {'CPU': [90, 120], 'AS': [268435456, 268435456], 'FSIZE': [50331648, 50331648], 'NOFILE': [64, 64], 'CORE': [0, 0]}
for label, member in [('process', 'PROCESS.json'), ('state', 'WORK_STATE.json'), ('result', 'RESULT.json')]:
    assert receipt[label] == pins[member]
result = json.loads(members['RESULT.json'])
assert result['passed'] is True and len(result['cases']) == len(result['negatives']) == 16
assert result['source_manifest'] == snapshot['manifest'] and result['fixed_input'] == pins['FIXED_INPUT.original.json']
for row in result['cases'] + result['negatives']:
    assert row['pin'] == pins[row['file']]
for name in ('RESULT.json', 'PROCESS.json', 'WORK_STATE.json', 'SOURCE_BEFORE.json', 'SOURCE_AFTER.json'):
    put(R / 'producer_originals' / name, members[name])
original_files = {'normal': R / 'producer/NORMAL.original.json', 'start': R / 'producer/START.original.json',
                  'status': R / 'producer/STATUS.original.json', 'logs': R / 'producer/LOGS.original.json',
                  'receipt': R / 'producer_originals/RECEIPT.json', 'report': R / 'producer_originals/ARCHIVE_REPORT.json',
                  'archive': R / 'producer_originals/ORIGINALS.zip'}
collection = {'schema': 'ndu.hybrid_jump.root_producer_collection.v1', 'passed': True,
              'source_manifest': SHA, 'job_id': job, 'host': 'rog', 'exit_code': 0, 'complete': True, 'durable': True,
              'originals': {k: pin(p.read_bytes()) for k, p in original_files.items()},
              'whole_source_archive_and_H_lifecycle_reviewed': True, 'independent_saved_actual': None}
put(R / 'producer/ROOT_PRODUCER_COLLECTION.json', enc(collection))
print(json.dumps({'collection': collection, 'process': process, 'arithmetic': result['arithmetic'],
                  'scope': result['scope'], 'archive_members': len(members)}, indent=2))
