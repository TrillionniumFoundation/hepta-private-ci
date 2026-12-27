"""Metadata/AST only. Does not import the candidate or run any compiled artifact."""
import ast
import hashlib
import json
import os
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT.parent / 'runtime_hia_multinoise_native_reference_v1'
REMOTE = '/home/qian-qi/work/ndu-multinoise-native-qualification-29c21622-20261226-v1'

def raw_identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def put(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()
    p = ROOT / name
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    if p.read_bytes() != raw:
        raise OSError('Metadata readback')
    return raw_identity(raw)

checks = []

def check(label, passed):
    if not passed:
        raise AssertionError(label)
    checks.append({'label': label, 'passed': True})

config = json.loads((ROOT / 'source/NATIVE_BINDING.json').read_bytes())
asts = {}
for p in sorted((ROOT / 'source').glob('*.py')):
    raw = p.read_bytes()
    tree = ast.parse(raw, filename=str(p))
    compile(tree, str(p), 'exec')
    check('AST_and_compile_only:' + p.name, bool(raw))
    asts[p.name] = raw_identity(raw)
for row in config['native_published_files']:
    check('unchanged_native:' + row['name'], raw_identity((NATIVE / row['name']).read_bytes()) ==
          {k: row[k] for k in ('bytes', 'sha256')})
check('unchanged_native_packet', raw_identity((NATIVE / 'SOURCE_PACKET.json').read_bytes()) == {
    'bytes': 108945, 'sha256': '34759eba7b50550632e9430ce4f636263fb8a0fc0e92a46a713b0174dd3923b2'})
matrix = json.loads((NATIVE / 'source/TEST_MATRIX.json').read_bytes())
tests = (NATIVE / 'source/rust/tests.rs').read_text()
check('frozen_16_test_names', re.findall(r'#\[test\] fn (q[0-9]{2}_\w+)\(', tests) ==
      [r['rust_test'] for r in matrix['groups']])
tree = ast.parse((ROOT / 'source/qtests.py').read_bytes())
constants = {}
for node in tree.body:
    if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
        name = node.targets[0].id
        if name in ('DIRECT_FORWARD', 'DIRECT_VJP'):
            constants[name] = ast.literal_eval(node.value)
check('direct_forward_return_count_80', sum(constants['DIRECT_FORWARD'].values()) == 80)
check('direct_VJP_return_count_14', sum(constants['DIRECT_VJP'].values()) == 14)
plan = json.loads((ROOT / 'source/PLAN.json').read_bytes())
check('separate_test_and_wire_forward_returns', 80 + 8 + plan['new_wire_profile']['new_forward_returns'] == 92)
check('separate_test_and_wire_VJP_returns', 14 + 3 + plan['new_wire_profile']['new_VJP_returns'] == 21)
check('two_seven_request_sessions', len(plan['new_wire_profile']['operations_each']) *
      len(plan['new_wire_profile']['risk_order']) == 14)
check('child_hard_CPU_not_above_parent_hard', plan['resources']['test_CPU_soft_hard'][1] <=
      plan['resources']['outer_CPU_soft_hard'][1] and plan['resources']['wire_each_CPU_soft_hard'][1] <=
      plan['resources']['outer_CPU_soft_hard'][1])
check('one_CPU_at_most_one_GiB', plan['resources']['CPU_quota_percent'] == 100 and
      plan['resources']['normal_memory_bytes'] == 1 << 30)
check('exact_five_python_helpers', set(asts) == {'qio.py', 'qbuild.py', 'qtests.py', 'qwire.py', 'run_qualification.py'})

payloads = [{'name': p.name, **raw_identity(p.read_bytes())}
            for p in sorted((ROOT / 'source').iterdir()) if p.is_file()]
check('exact_eight_nonempty_source_payloads', len(payloads) == 8 and all(r['bytes'] > 0 for r in payloads))
manifest_pin = put('source/SOURCE_MANIFEST.json', {
    'schema': 'ndu.multinoise.native-qualification-source.v1', 'files': payloads})
published = payloads + [{'name': 'SOURCE_MANIFEST.json', **manifest_pin}]
put('metadata/PUBLICATION.template.json', {
    'schema': 'ndu.multinoise.native-qualification-publication.v1',
    'commit': None, 'tree': None, 'publication_verified': False,
    'source_manifest_sha256': manifest_pin['sha256'], 'files': published})
put('metadata/QUALIFICATION_AUTHORIZATION.template.json', {
    'schema': 'ndu.multinoise.native-qualification-authorization.v1',
    'execution_authorized': False, 'source_manifest_sha256': manifest_pin['sha256'],
    'compile_binding_sha256': None, 'frozen_test_groups': 16, 'additional_real_wire_sessions': 2,
    'additional_wire_C0_STEP': 4, 'additional_wire_VJP': 4, 'new_models_targets': 0,
    'recompile': False, 'automatic_retry': False})
put('metadata/NORMAL_QUALIFICATION.template.json', {
    'host': 'rog', 'executable': '/usr/bin/python3.14', 'cwd': REMOTE,
    'args': ['-I', '-B', REMOTE + '/source/run_qualification.py',
             '--source-sha', manifest_pin['sha256'], '--publication-sha', 'ROOT_ACTUAL_PUBLICATION_SHA256',
             '--binding-sha', 'ROOT_ACTUAL_COMPILE_BINDING_SHA256',
             '--authorization-sha', 'ROOT_ACTUAL_QUALIFICATION_AUTHORIZATION_SHA256',
             '--commit', 'ROOT_ACTUAL_40HEX_COMMIT'],
    'timeout_seconds': 240, 'cpu_quota_percent': 100, 'memory_max_bytes': 1 << 30,
    'nice': 15, 'idempotency_key': 'ndu-multinoise-native-first-qualification-29c21622-20261226-v1'})
static = {
    'schema': 'ndu.multinoise.native-qualification-static.v1', 'passed': True,
    'checks': checks, 'check_count': len(checks), 'python_AST_compile_only': asts,
    'candidate_module_imports': 0, 'Rust_compiler_invocations': 0,
    'Rust_tests_executed': 0, 'wire_sessions_executed': 0, 'models_targets': 0,
    'native_V1_unchanged': True, 'qualification_source_manifest': manifest_pin,
    'scope': 'Metadata/source/AST checks only. No candidate import, test harness or numerical execution.'}
put('STATIC_SOURCE_CHECKS.json', static)
files = []
for prefix in ('source', 'metadata'):
    for p in sorted((ROOT / prefix).glob('*')):
        if p.is_file():
            raw = p.read_bytes()
            files.append({'name': str(p.relative_to(ROOT)), **raw_identity(raw), 'text': raw.decode()})
put('SOURCE_PACKET.json', {
    'schema': 'ndu.multinoise.native-qualification-source-packet.v1', 'status': 'FROZEN_SOURCE_ONLY',
    'source_manifest_sha256': manifest_pin['sha256'], 'files': files,
    'native_V1_source_manifest_sha256': config['native_source_manifest_sha256'],
    'future_actual_compile_binding_present': False, 'candidate_executions': 0})
print(json.dumps({'passed': True, 'checks': len(checks), 'python_AST': len(asts),
                  'source_manifest': manifest_pin, 'packet': raw_identity((ROOT/'SOURCE_PACKET.json').read_bytes()),
                  'candidate_executions': 0}, sort_keys=True))
