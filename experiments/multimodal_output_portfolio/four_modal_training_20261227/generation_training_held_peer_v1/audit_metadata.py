"""Read-only metadata checks; never import the candidate modules."""
import hashlib
import json
from pathlib import Path

ROOT = Path('/workspace/scratch/29c21622cfa1/ndu_four_modal_actuator_v2_runner')
OUT = Path(__file__).resolve().parent

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

checks = []
def check(name, condition):
    checks.append({'name': name, 'passed': bool(condition)})
    if not condition:
        raise ValueError(name)

raw = (ROOT / 'SOURCE_PACKET.json').read_bytes()
packet = json.loads(raw)
check('packet', pin(raw) == {'bytes': 997598, 'sha256': 'a89e91d61ad8b4a2057d23fed335fd3e36ed6fd5871f696bba25f0a73914004c'})
identities = {}
for directory, family, mfname, count, manifest_key in (
    ('source', 'source_files', 'SOURCE_MANIFEST.json', 75, 'source_manifest'),
    ('execution', 'executor_files', 'EXECUTOR_MANIFEST.json', 6, 'executor_manifest')):
    texts = packet[family]
    mfraw = (ROOT / directory / mfname).read_bytes()
    mf = json.loads(mfraw)['files']
    check(directory + ':manifest', pin(mfraw) == packet[manifest_key] and len(mf) == count)
    check(directory + ':packet_set', set(texts) == set(mf) | {mfname})
    actual = {p.relative_to(ROOT / directory).as_posix() for p in (ROOT / directory).rglob('*') if p.is_file()}
    check(directory + ':disk_set', actual == set(texts))
    for name, text in texts.items():
        path = Path(name)
        check(directory + '/' + name + ':relative', not path.is_absolute() and '..' not in path.parts)
        content = (ROOT / directory / name).read_bytes()
        identities[directory + '/' + name] = pin(content)
        check(directory + '/' + name + ':packet', type(text) is str and content == text.encode('utf8'))
        if name != mfname:
            check(directory + '/' + name + ':manifest', pin(content) == mf[name])

inherited = json.loads((ROOT / 'source/INHERITANCE_PINS.json').read_bytes())['members']
for row in inherited:
    content = (ROOT / row['member']).read_bytes()
    check(row['member'] + ':inherited', content == Path(row['origin']).read_bytes()
          and pin(content) == {k: row[k] for k in ('bytes', 'sha256')})

protocol = json.loads((ROOT / 'source/PROTOCOL.json').read_bytes())
plan = json.loads((ROOT / 'execution/PLAN.json').read_bytes())
expected = {'inputs': (74, 2, 0, 152), 'baseline_generation': (1028, 158, 0, 2216),
            'targets': (22, 3, 0, 49), 'baseline_score': (463, 9, 39, 976),
            'training': (59, 51, 0, 171), 'shared': (1491, 164, 39, 3187),
            'direct': (749, 97, 0, 1597), 'summary': (1, 1, 0, 5)}
for name, (calls, snapshots, native, logical) in expected.items():
    row = protocol['phases'][name]
    check(name + ':logical', (row['calls'], row['snapshots'], row['native_callbacks'], row['logical_callbacks'])
          == (calls, snapshots, native, logical) and 2*calls + snapshots + native + 2 == logical)
check('total_calls', sum(v[0] for v in expected.values()) == 3887)
check('total_logical', sum(v[3] for v in expected.values()) == 8353)
check('A_counts', expected['inputs'][0] + expected['baseline_generation'][0] == 1102
      and expected['inputs'][3] + expected['baseline_generation'][3] == 2368)
check('B_counts', 3887 - 1102 == 2785 and 8353 - 2368 == 5985)
check('payloads', 192 + 192 + 128 == 512)
for stage in ('A', 'B'):
    declared = dict(plan['stages'][stage]); declared.pop('output')
    check(stage + ':resources', declared == protocol['resources']['stage_' + stage])
declared = dict(plan['independent_A_readback']); declared.pop('output')
check('R:resources', declared == protocol['resources']['independent_A_readback'])

request_pins = {}; keys = []; outputs = []
for stage, seconds, output, entry in (
    ('A', 900, 'first_generation_q1', 'execute_modal4.py'),
    ('R', 600, 'first_generation_readback_q1', 'verify_stage_a.py'),
    ('B', 1470, 'first_training_q1', 'execute_modal4.py')):
    content = (ROOT / 'templates' / ('PENDING_NORMAL_REQUEST_' + stage + '.json')).read_bytes()
    req = json.loads(content); args = req['args']; remote = packet['root']
    request_pins[stage] = pin(content); keys.append(req['idempotency_key'])
    outputs.append(args[args.index('--output') + 1])
    check(stage + ':normal_resources', req['timeout_seconds'] == seconds and req['cpu_quota_percent'] == 100
          and req['nice'] == 15 and req['memory_max_bytes'] == 2147483648
          and req['host'] == 'rog' and req['executable'] == '/usr/bin/python3.14')
    check(stage + ':normal_paths', args[2] == remote + '/execution/' + entry
          and outputs[-1] == remote + '/' + output
          and args[args.index('--source-root') + 1] == remote + '/source')
    check(stage + ':normal_manifests', args[args.index('--source-manifest') + 1] == packet['source_manifest']['sha256']
          and args[args.index('--executor-manifest') + 1] == packet['executor_manifest']['sha256'])
    if stage != 'R':
        check(stage + ':normal_stage', args[args.index('--stage') + 1] == stage)
check('distinct_keys_outputs', len(set(keys)) == 3 and len(set(outputs)) == 3)

result = {'schema': 'repo-audit.modal4.wrapper-identities.v1', 'passed': True,
    'scope': 'Metadata-only identity, inheritance, declared arithmetic and normal templates',
    'source_root': str(ROOT), 'packet': pin(raw), 'checks': checks, 'files': identities,
    'manifest_members_excluding_self': {'source': 75, 'executor': 6},
    'total_files_including_two_manifests': len(identities), 'inherited_exact_members': len(inherited),
    'request_pins': request_pins, 'candidate_imports': 0, 'scientific_calls': 0,
    'source_blockers_not_waived': ['TARGET_RECEIPT_PHASE_NAME', 'MISSING_OPERATOR_PREPARATION_FIELD']}
content = (json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
destination = OUT / 'INDEPENDENT_IDENTITIES.json'
with destination.open('xb') as stream:
    stream.write(content)
print(json.dumps({'path': str(destination), **pin(content), 'checks': len(checks),
                  'files': len(identities), 'inherited': len(inherited)}, sort_keys=True))
