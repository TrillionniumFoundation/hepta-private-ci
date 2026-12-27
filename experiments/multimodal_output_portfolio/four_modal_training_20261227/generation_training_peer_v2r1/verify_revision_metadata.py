"""Read frozen text and metadata only. No candidate imports or scientific calls."""
import ast
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/scratch/29c21622cfa1')
OLD = BASE / 'ndu_four_modal_actuator_v2_runner'
NEW = BASE / 'ndu_four_modal_actuator_v2r1_runner'
OUT = Path(__file__).resolve().parent

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

checks = []
def check(name, ok, details=None):
    row = {'name': name, 'passed': bool(ok)}
    if details is not None:
        row['details'] = details
    checks.append(row)

old_raw = (OLD / 'SOURCE_PACKET.json').read_bytes()
new_raw = (NEW / 'SOURCE_PACKET.json').read_bytes()
old = json.loads(old_raw)
new = json.loads(new_raw)
check('original_packet_fixed', pin(old_raw) == {'bytes': 997598, 'sha256': 'a89e91d61ad8b4a2057d23fed335fd3e36ed6fd5871f696bba25f0a73914004c'})
check('revision_packet_fixed', pin(new_raw) == {'bytes': 1003583, 'sha256': 'f9a2f30bba27b1fa80353e356982b99f25bb0064bda292e2f4425729781bcd09'})

texts = {}
oldtexts = {}
identities = {}
for directory, family, mfname, count, manifest_key in (
    ('source', 'source_files', 'SOURCE_MANIFEST.json', 76, 'source_manifest'),
    ('execution', 'executor_files', 'EXECUTOR_MANIFEST.json', 6, 'executor_manifest')):
    familytexts = new[family]
    mfraw = (NEW / directory / mfname).read_bytes()
    mf = json.loads(mfraw)['files']
    check(directory + ':manifest_identity_count', pin(mfraw) == new[manifest_key] and len(mf) == count)
    check(directory + ':packet_members', set(familytexts) == set(mf) | {mfname})
    on_disk = {p.relative_to(NEW / directory).as_posix() for p in (NEW / directory).rglob('*') if p.is_file()}
    check(directory + ':disk_members', on_disk == set(familytexts))
    for name, value in familytexts.items():
        local = NEW / directory / name
        raw = local.read_bytes()
        key = directory + '/' + name
        rel = Path(name)
        check(key + ':safe_relative_path', not rel.is_absolute() and '..' not in rel.parts and not local.is_symlink())
        check(key + ':exact_packet_bytes', type(value) is str and raw == value.encode('utf8'))
        if name != mfname:
            check(key + ':manifest', pin(raw) == mf[name])
        identities[key] = pin(raw)
        texts[key] = raw
    for name, value in old[family].items():
        key = directory + '/' + name
        raw = value.encode('utf8')
        check(key + ':old_original_preserved', raw == (OLD / directory / name).read_bytes())
        oldtexts[key] = raw

unchanged = sorted(k for k in oldtexts if k in texts and texts[k] == oldtexts[k])
changed = sorted(k for k in oldtexts if k in texts and texts[k] != oldtexts[k])
added = sorted(set(texts) - set(oldtexts))
deleted = sorted(set(oldtexts) - set(texts))
expected_py = sorted(['source/research/mm4_stage_b.py', 'source/research/mm4_targets.py',
                      'source/runner/mm4_resume.py', 'execution/verify_stage_a.py'])
expected_other = sorted(['source/SOURCE_MANIFEST.json', 'source/THEORY_AND_EXECUTION_ZH.md',
                         'execution/EXECUTOR_MANIFEST.json', 'execution/PLAN.json'])
check('exact_revision_member_sets', len(unchanged) == 75 and changed == sorted(expected_py + expected_other)
      and added == ['source/REVISION.json'] and not deleted)
check('only_four_python_changes', sorted(k for k in changed + added if k.endswith('.py')) == expected_py)

inherited = json.loads(texts['source/INHERITANCE_PINS.json'])['members']
for row in inherited:
    raw = texts[row['member']]
    check(row['member'] + ':original_inheritance', raw == Path(row['origin']).read_bytes()
          and pin(raw) == {k: row[k] for k in ('bytes', 'sha256')})
core = [k for k in texts if k.startswith('source/core/')]
retention = ['source/runner/mm4_' + k + '.py' for k in ('recording', 'typed', 'readback', 'artifacts')]
check('eleven_core_unchanged', len(core) == 11 and all(k in unchanged for k in core))
check('retention_four_and_registry_unchanged', all(k in unchanged for k in retention + ['source/runner/CLASS_REGISTRY.json']))
check('science_and_cost_contract_unchanged', all(k in unchanged for k in (
    'source/PROTOCOL.json', 'source/research/mm4_contract.py', 'source/research/mm4_fees.py',
    'source/research/mm4_training.py', 'source/research/mm4_direct.py',
    'source/research/mm4_direction_math.py', 'source/research/mm4_target_cache.py',
    'source/research/mm4_inputs.py', 'source/runner/run_modal4.py',
    'execution/execute_modal4.py', 'execution/mm4_success.py')))

handoff = json.loads((NEW / 'SOURCE_HANDOFF.json').read_bytes())
for key in ('source_packet', 'documentation', 'static_report'):
    item = handoff[key]
    check('handoff:' + key, pin(Path(item['path']).read_bytes()) == {k: item[k] for k in ('bytes', 'sha256')})
for key in ('source_manifest', 'executor_manifest'):
    check('handoff:' + key, handoff[key] == new[key])
template_pins = {}
for name, desc in handoff['templates'].items():
    raw = (NEW / 'templates' / name).read_bytes()
    template_pins[name] = pin(raw)
    check('template:' + name + ':identity', pin(raw) == desc)

old_public_pin = pin((OLD / 'templates/ROOT_PUBLIC_INPUT_BINDING.proposed.json').read_bytes())
new_public_pin = pin((NEW / 'templates/ROOT_PUBLIC_INPUT_BINDING.proposed.json').read_bytes())
replacements = {
    old['root']: new['root'],
    old['source_manifest']['sha256']: new['source_manifest']['sha256'],
    old['executor_manifest']['sha256']: new['executor_manifest']['sha256'],
    old_public_pin['sha256']: new_public_pin['sha256'],
}
for stage in ('A', 'R', 'B'):
    a = json.loads((OLD / 'templates' / ('PENDING_NORMAL_REQUEST_' + stage + '.json')).read_bytes())
    b = json.loads((NEW / 'templates' / ('PENDING_NORMAL_REQUEST_' + stage + '.json')).read_bytes())
    replacements[a['idempotency_key']] = b['idempotency_key']

def normalize(value):
    if type(value) is str:
        for a, b in replacements.items():
            value = value.replace(a, b)
        return value
    if type(value) is list:
        return [normalize(x) for x in value]
    if type(value) is dict:
        return {k: normalize(v) for k, v in value.items()}
    return value

def differences(a, b, path=''):
    if type(a) is dict and type(b) is dict:
        return sum((differences(a.get(k), b.get(k), path + '/' + k) for k in sorted(set(a) | set(b))), [])
    if type(a) is list and type(b) is list and len(a) == len(b):
        return sum((differences(x, y, path + '/' + str(i)) for i, (x, y) in enumerate(zip(a, b))), [])
    return [] if a == b else [{'path': path, 'old': a, 'new': b}]

template_changes = {}
for name in sorted(handoff['templates']):
    a = json.loads((OLD / 'templates' / name).read_bytes())
    b = json.loads((NEW / 'templates' / name).read_bytes())
    template_changes[name] = differences(a, b)
    check('template:' + name + ':only_revision_pins_root_and_keys', normalize(a) == b,
          None if normalize(a) == b else differences(normalize(a), b))
plan = json.loads(texts['execution/PLAN.json'])
check('plan:only_root_and_source_pin', normalize(json.loads(oldtexts['execution/PLAN.json'])) == plan)

requests = {}
outputs = []
keys = []
for stage, seconds, basename, entry in (
    ('A', 900, 'first_generation_q1', 'execute_modal4.py'),
    ('R', 600, 'first_generation_readback_q1', 'verify_stage_a.py'),
    ('B', 1470, 'first_training_q1', 'execute_modal4.py')):
    request = json.loads((NEW / 'templates' / ('PENDING_NORMAL_REQUEST_' + stage + '.json')).read_bytes())
    args = request['args']
    def arg(name):
        return args[args.index('--' + name) + 1]
    output = arg('output')
    keys.append(request['idempotency_key'])
    outputs.append(output)
    check(stage + ':normal_resource_contract', request['timeout_seconds'] == seconds
        and request['cpu_quota_percent'] == 100 and request['nice'] == 15
        and request['memory_max_bytes'] == 2147483648
        and request['host'] == 'rog' and request['executable'] == '/usr/bin/python3.14')
    check(stage + ':normal_source_and_output', args[2] == new['root'] + '/execution/' + entry
        and output == new['root'] + '/' + basename and arg('source-root') == new['root'] + '/source')
    check(stage + ':normal_manifest_pins', arg('source-manifest') == new['source_manifest']['sha256']
        and arg('executor-manifest') == new['executor_manifest']['sha256'])
    check(stage + ':new_owned_key', request['idempotency_key'].endswith('-v2r1'))
    if stage != 'R':
        check(stage + ':normal_stage', arg('stage') == stage)
    requests[stage] = {'key': request['idempotency_key'], 'output': output,
        'normal_seconds': seconds, 'source_manifest_sha256': arg('source-manifest'),
        'executor_manifest_sha256': arg('executor-manifest')}
check('three_unique_outputs_and_keys', len(set(outputs)) == len(set(keys)) == 3)

protocol = json.loads(texts['source/PROTOCOL.json'])
expected = {'inputs': (74, 2, 0, 152), 'baseline_generation': (1028, 158, 0, 2216),
            'targets': (22, 3, 0, 49), 'baseline_score': (463, 9, 39, 976),
            'training': (59, 51, 0, 171), 'shared': (1491, 164, 39, 3187),
            'direct': (749, 97, 0, 1597), 'summary': (1, 1, 0, 5)}
for name, (calls, snapshots, native, logical) in expected.items():
    row = protocol['phases'][name]
    check(name + ':declared_role_arithmetic', (row['calls'], row['snapshots'], row['native_callbacks'], row['logical_callbacks'])
        == (calls, snapshots, native, logical) and 2 * calls + snapshots + native + 2 == logical)
check('unchanged_successful_call_arithmetic', sum(v[0] for v in expected.values()) == 3887
      and sum(v[3] for v in expected.values()) == 8353 and 192 + 192 + 128 == 512)

# Inspect syntax as data; do not execute either producer or consumer.
target_ast = ast.parse(texts['source/research/mm4_targets.py'])
init = next(n for n in ast.walk(target_ast) if isinstance(n, ast.FunctionDef) and n.name == '__init__')
required_node = next(n.value for n in init.body if isinstance(n, ast.Assign)
    and any(isinstance(t, ast.Name) and t.id == 'required' for t in n.targets))
required = ast.literal_eval(required_node)
resume_ast = ast.parse(texts['source/runner/mm4_resume.py'])
admit = next(n for n in resume_ast.body if isinstance(n, ast.FunctionDef) and n.name == 'admit_target_release')
returned = next(n.value for n in reversed(admit.body) if isinstance(n, ast.Return))
report_keys = {ast.literal_eval(k) for k in returned.elts[1].keys}
check('operator_release_exact_producer_consumer_keys', required == report_keys and len(required) == 8)
check('no_old_operator_preparation_lookup', b"['operator_preparation']" not in texts['source/research/mm4_targets.py'])

revision = json.loads((NEW / 'REVISION_IDENTITY.json').read_bytes())
check('author_delta_claim_independently_matched', revision['unchanged_count'] == len(unchanged)
    and sorted(revision['changed_python']) == expected_py
    and sorted(v['member'] for v in revision['changed']) == sorted(changed + added))

report = {'schema': 'repo-audit.modal4.wrapper-revision-identities.v1',
    'passed': all(v['passed'] for v in checks), 'checks': checks,
    'packet_original': pin(old_raw), 'packet_revision': pin(new_raw),
    'source_manifest': new['source_manifest'], 'executor_manifest': new['executor_manifest'],
    'files': identities, 'unchanged_members': unchanged, 'changed_members': changed,
    'added_members': added, 'deleted_members': deleted,
    'inherited_exact_members': len(inherited), 'changed_python': expected_py,
    'templates': template_pins, 'template_exact_changes': template_changes,
    'permitted_template_substitutions': replacements, 'requests': requests,
    'operator_release_keys': sorted(required),
    'declared_successful_counts_are_not_execution_evidence': True,
    'candidate_imports': 0, 'scientific_calls': 0, 'target_or_payload_reads': 0,
    'git_mutations': 0, 'normal_starts': 0,
    'exploratory_metadata_correction': 'A preceding print-only inspector treated the manifest files map as a list and raised KeyError(slice). The saved verifier uses the actual dict ABI; no candidate ran or changed.'}
raw = (json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
destination = OUT / 'INDEPENDENT_IDENTITIES.json'
with destination.open('xb') as stream:
    stream.write(raw)
print(json.dumps({'path': str(destination), **pin(raw), 'checks': len(checks),
    'passed': report['passed'], 'failed_checks': [v for v in checks if not v['passed']],
    'unchanged': len(unchanged), 'changed': len(changed), 'added': len(added)}))
