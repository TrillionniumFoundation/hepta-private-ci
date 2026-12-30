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
    put(R / 'saved_originals' / name, raw)
    return raw

start = original(R / 'saved/START.original.json')
status = original(R / 'saved/STATUS.original.json')
logs = original(R / 'saved/LOGS.original.json')
normal_raw = (R / 'saved/NORMAL.original.json').read_bytes()
normal = json.loads(normal_raw)
job = start['job']['id']
assert job == status['job_id'] == logs['job_id'] == '1a2c89b3dbb-49c7-272ee'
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
assert receipt['role'] == 'saved' and receipt['source_manifest'] == SHA
receipt_raw = assemble('saved_receipt', 'RECEIPT.json', pin(stream_bytes['stdout']))
assert receipt_raw == stream_bytes['stdout']
report_raw = assemble('saved_report', 'ARCHIVE_REPORT.json', receipt['report'])
archive_raw = assemble('saved_archive', 'ORIGINALS.zip', receipt['archive'])
report = json.loads(report_raw)
assert report['archive'] == pin(archive_raw) and report['member_count'] == 34
assert report['complete_EOF_CRC_SHA'] is True
expected = set(json.loads((S / 'schemas/OUTPUT_INVENTORY.json').read_bytes())['saved_zip_members'])
with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
    assert len(z.namelist()) == len(expected) == 34 and set(z.namelist()) == expected and z.testzip() is None
    members = {name: z.read(name) for name in z.namelist()}
pins = {name: pin(raw) for name, raw in members.items()}
assert same(report['members'], pins)
assert report['expanded_bytes'] == sum(len(raw) for raw in members.values())
manifest = json.loads(members['OUTPUT_MANIFEST.json'])
assert same(manifest['files'], {k: v for k, v in pins.items() if k != 'OUTPUT_MANIFEST.json'})
assert members['SOURCE_MANIFEST.original.json'] == (S / 'SOURCE_MANIFEST.json').read_bytes()
assert members['SOURCE_ORIGINALS.zip'] == (D / 'SOURCE_ORIGINALS.zip').read_bytes()
assert members['FIXED_INPUT.original.json'] == (S / 'inputs/FIXED_CASES.json').read_bytes()
assert members['SOURCE_BEFORE.json'] == members['SOURCE_AFTER.json'] == (R / 'producer_originals/SOURCE_BEFORE.json').read_bytes()
assert members['INPUT_SNAPSHOTS_BEFORE.json'] == members['INPUT_SNAPSHOTS_AFTER.json']
assert members['REQUEST.original.json'] == normal['stdin'].encode()
assert members['ROOT_REVIEW.original.json'] == (R / 'saved/ROOT_SAVED_REVIEW.reviewed.json').read_bytes()
request = json.loads(members['REQUEST.original.json'])
inputs = json.loads(members['INPUT_SNAPSHOTS_BEFORE.json'])
assert set(inputs) == {'root_review','source_archive','producer_normal','producer_start','producer_status','producer_logs','producer_receipt','producer_report','producer_root_collection','producer_archive','producer_root_review_current'}
for role, member in [('root_review', 'ROOT_REVIEW.original.json'), ('source_archive', 'SOURCE_ORIGINALS.zip')]:
    descriptor = request[role]
    assert {k: descriptor[k] for k in ('bytes', 'sha256')} == pins[member]
    assert inputs[role]['pin'] == pins[member] and inputs[role]['path'] == descriptor['path']
    assert inputs[role]['streaming_archive'] is False and inputs[role]['token'][5] == pins[member]['bytes']
with zipfile.ZipFile(R / 'producer_originals/ORIGINALS.zip') as z:
    parent = {name: z.read(name) for name in z.namelist()}
assert same(json.loads(members['PARENT_MEMBER_PINS.json']), {k: pin(v) for k, v in parent.items()})
for name in parent:
    if 'PARENT_' + name in members:
        assert members['PARENT_' + name] == parent[name]
for label in ('normal','start','status','logs'):
    raw = (R / 'producer' / (label.upper() + '.original.json')).read_bytes()
    assert members['PRODUCER_' + label.upper() + '.original.json'] == raw
for label in ('receipt','report'):
    name = 'RECEIPT.json' if label == 'receipt' else 'ARCHIVE_REPORT.json'
    raw = (R / 'producer_originals' / name).read_bytes()
    assert members['PRODUCER_' + label.upper() + '.original.json'] == raw
assert members['ROOT_PRODUCER_COLLECTION.json'] == (R / 'producer/ROOT_PRODUCER_COLLECTION.json').read_bytes()
parent_inputs = json.loads(parent['INPUT_SNAPSHOTS_BEFORE.json'])
assert same(inputs['producer_root_review_current'], parent_inputs['root_review'])
assert same(inputs['source_archive'], parent_inputs['source_archive'])
assert inputs['producer_archive']['pin'] == pin((R / 'producer_originals/ORIGINALS.zip').read_bytes())
assert inputs['producer_archive']['streaming_archive'] is True
for label, descriptor in request['producer'].items():
    if label == 'job_id':
        continue
    assert same(inputs['producer_' + label]['pin'], {k: descriptor[k] for k in ('bytes','sha256')})
    assert inputs['producer_' + label]['path'] == descriptor['path']
life = json.loads(members['PRODUCER_LIFECYCLE_JOIN.json'])
assert life['job_id'] == request['producer']['job_id'] == '1a2c8979358-49c7-27253'
assert life['exit_code'] == 0 and life['start_reused'] is False
assert life['stdout'] == pin((R / 'producer_originals/RECEIPT.json').read_bytes()) and life['stderr'] == pin(b'')
state = json.loads(members['WORK_STATE.json'])
assert state['work_completed'] is True and state['source_after_verified'] is True and state['input_after_verified'] is True
assert state['error'] is None and state['preservation_errors'] == []
process = json.loads(members['PROCESS.json'])
assert process['source_manifest'] == SHA and process['math_invocations'] == 1 and process['math_returned'] is True
assert process['other_role_math_modules'] == [] and process['math_modules'] == ['hjr_words','hjr_support','hjr_relations','hjr_negative','hjr_main']
assert process['work_close_absolute_seconds'] == [120,60,180] and len(process['affinity']) == 1 and process['nice'] >= 15
assert process['actual_rlimits'] == {'CPU':[90,120],'AS':[268435456,268435456],'FSIZE':[50331648,50331648],'NOFILE':[64,64],'CORE':[0,0]}
for label, member in [('process','PROCESS.json'),('state','WORK_STATE.json'),('result','RESULT.json')]:
    assert receipt[label] == pins[member]
result = json.loads(members['RESULT.json'])
assert result['passed'] is True and result['cases'] == result['generator_points'] == result['negative_rejections'] == 16
assert result['finite_points'] == 64 and result['positive_root_pairs'] == 145
assert result['root_constructions'] == result['producer_imports'] == result['model_calls'] == 0
negatives = json.loads(members['NEGATIVE_REJECTIONS.json'])['cases']
assert [x['id'] for x in negatives] == ['N%02d' % i for i in range(16)]
registry = json.loads((S / 'inputs/FIXED_CASES.json').read_bytes())['negative_registry']
producer_result = json.loads(parent['RESULT.json'])
producer_negatives = {x['id']:x for x in producer_result['negatives']}
for row, spec in zip(negatives, registry):
    assert row['rejected'] is True and row['non_noop'] is True
    assert row['case_id'] == spec['case_id'] and row['kind'] == spec['kind']
    raw = parent['NEGATIVE_' + row['id'] + '.json']
    original_negative = json.loads(raw)
    assert row['negative_pin'] == pin(raw) == producer_negatives[row['id']]['pin']
    assert same(row['mutation'], original_negative['mutation'])
    assert not same(row['mutation']['before'], row['mutation']['after'])
values = json.loads(members['SAVED_CASE_VALUES.json'])['cases']
assert [x['case_id'] for x in values] == ['C%02d' % i for i in range(16)]
for row, parent_row in zip(values, producer_result['cases']):
    assert row['case_pin'] == parent_row['pin']
    for field in ('generator_value','finite_values','normalized_limit_differences'):
        assert same(row[field], parent_row[field])
for name in ('RESULT.json','PROCESS.json','WORK_STATE.json','SOURCE_BEFORE.json','SOURCE_AFTER.json','NEGATIVE_REJECTIONS.json','SAVED_CASE_VALUES.json'):
    put(R / 'saved_originals' / name, members[name])
closure = {'schema':'hepta.ndu.hybrid-jump.root-actual-closure.v1r1',
           'decision':'CLOSED_FIXED_16_CASE_PRODUCER_AND_INDEPENDENT_SAVED_READER',
           'source_manifest':pin((S / 'SOURCE_MANIFEST.json').read_bytes()),
           'producer':{'job_id':'1a2c8979358-49c7-27253','exit_code':0,'archive':pin((R / 'producer_originals/ORIGINALS.zip').read_bytes()),'members':45},
           'saved':{'job_id':job,'request_fingerprint_exact':start['job']['request_fingerprint'],
                    'request_digest':start['job']['request_digest'],'exit_code':0,'archive':pin(archive_raw),'members':34,
                    'result':pins['RESULT.json'],'process':pins['PROCESS.json']},
           'complete_source_before_after_equal':True,'complete_parent_source_and_input_origin_join':True,
           'complete_CRC_SHA_EOF':True,'registered_negative_inputs_preserved':True,
           'saved_result':result,'root_local_project_math_execution':False,
           'historical_efb491_HOLD_unchanged':True,'fault_injection_R01_R16_executed':False,
           'scope':'Fixed exact mathematics only; no model training, HIA qualification, gradient-limit interchange, zero nominal jump-rate experiment, natural conditional-law or multimodal model optimality claim.'}
put(R / 'ROOT_HYBRID_JUMP_ACTUAL_CLOSURE.json', enc(closure))
print(json.dumps({'closure':closure,'process':process,'negative_codes':[{'id':x['id'],'code':x['observed_code']} for x in negatives]},indent=2))
