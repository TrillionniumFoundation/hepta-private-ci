#!/usr/bin/env python3
"""Independent read-only verification of the already completed C6 Linux gate."""
import hashlib
import json
import pathlib
import re
import tarfile
import xml.etree.ElementTree as ET

ROOT = pathlib.Path('/private/tmp/hepta-c6-linux-root-review-d01ae8c518bc-v1')
PKG = ROOT / 'package'
ARCHIVE = pathlib.Path('/private/tmp/hepta-c6-linux-final-delivery-d01ae8c518bc-v1/c6-exact-linux-qualification-final-v1.tar.gz')
def sha(data):
    return hashlib.sha256(data).hexdigest()
def read(name):
    return json.loads((PKG / name).read_bytes())
def require(test, label):
    if not test:
        raise AssertionError(label)

raw = ARCHIVE.read_bytes()
require(len(raw) == 1459603, 'archive length')
require(sha(raw) == 'f05ad2129d2ed53009dea7992e988d6a1fe7f11b96af47183f9f13a009949745', 'archive identity')
manifest_raw = (PKG / 'MANIFEST.json').read_bytes()
require(sha(manifest_raw) == '1346bdd61549614fb3a17acd0fb330d128394c9b659d119272ef1c4138f11f62', 'manifest identity')
manifest = json.loads(manifest_raw)
rows = manifest['files']
require(len(rows) == manifest['count'] == 38, 'manifest count')
names = {row['path'] for row in rows}
require(len(names) == 38, 'unique manifest paths')
require({str(p.relative_to(PKG)) for p in PKG.rglob('*') if p.is_file()} == names | {'MANIFEST.json'}, 'exact package file set')
for row in rows:
    p = PKG / row['path']
    require(not p.is_symlink() and p.is_file(), 'regular member: ' + row['path'])
    data = p.read_bytes()
    require(len(data) == row['bytes'] and sha(data) == row['sha256'], 'payload bytes: ' + row['path'])
with tarfile.open(ARCHIVE, 'r:gz') as tf:
    all_members = tf.getmembers()
    require(len(all_members) == 42 and sum(m.isdir() for m in all_members) == 3, '42 archive entries including three directories')
    require(all(m.isfile() or m.isdir() for m in all_members), 'no linked or special archive entries')
    members = [m for m in all_members if m.isfile()]
    require(len(members) == 39, '39 original regular archive members')
    # The original archive is flat under one package directory.
    archive_names = []
    for member in members:
        candidates = [member.name]
        if '/' in member.name:
            candidates.append(member.name.split('/', 1)[1])
        matched = [name for name in candidates if name in names | {'MANIFEST.json'}]
        require(len(matched) == 1, 'unambiguous archive path: ' + member.name)
        name = matched[0]
        archive_names.append(name)
        require(tf.extractfile(member).read() == (PKG / name).read_bytes(), 'archive/disk bytes: ' + name)
    require(set(archive_names) == names | {'MANIFEST.json'}, 'archive exact membership')

source_raw = (PKG / 'FULL_SOURCE_MANIFEST.json').read_bytes()
require(sha(source_raw) == '468e5d4c84e6046337aaa1333aae0b006b5042d2e3e9140fcf7b9259fae1d7d8', 'previously qualified C6 full source pin')
source = json.loads(source_raw)
require(len(source['files']) == 13632, 'full source path count')
require(sum(row['bytes'] for row in source['files']) == 216286214, 'full source byte count')
tree = {}
for row in source['files']:
    branch = tree
    parts = row['path'].split('/')
    for part in parts[:-1]:
        branch = branch.setdefault(part, {})
    require(parts[-1] not in branch, 'unique source path')
    branch[parts[-1]] = (row['mode'], row['blob'])
def tree_oid(node):
    entries = []
    for name, value in node.items():
        if isinstance(value, dict):
            mode, oid, sort_name = '40000', tree_oid(value), name + '/'
        else:
            mode, oid = value
            sort_name = name
        entries.append((sort_name.encode(), mode.encode() + b' ' + name.encode() + b'\0' + bytes.fromhex(oid)))
    body = b''.join(payload for _, payload in sorted(entries))
    return hashlib.sha1(b'tree ' + str(len(body)).encode() + b'\0' + body).hexdigest()
whole, codex = tree_oid(tree), tree_oid(tree['codex-rs'])
require(whole == source['tree'] == '978a4f1e6a9b3b2cfeb49ce4326472493fb66f04', 'whole source tree')
require(codex == source['codex_tree'] == '41ad1330a70f779c4076d122af4e04ab439872fb', 'codex source tree')
start, result = read('gate-attempt1/START.json'), read('gate-attempt1/RESULT.json')
require(start['tree'] == whole and start['codex_tree'] == codex, 'gate exact trees')
require(result['exit_code'] == 0 and result['source_changes'] == [], 'gate outcome and unchanged source')
require(start['command'][1:] == ['test', '-p', 'codex-hepta-agentd', '--test', 'decision_replay_binding', '--locked', '--offline', '--test-threads', '2'], 'normal unchanged gate command')
require(start['cargo_lock_sha256'] == '99ffafb361d629fbb9e4fa96a9e03859f1ecb2fc8d7d3adde803243599dba852', 'unchanged Cargo.lock')
log_raw = (PKG / 'gate-attempt1/gate.log').read_bytes()
require(len(log_raw) == result['log_bytes'] == 109677 and sha(log_raw) == result['log_sha256'], 'original log')
log = re.sub(r'\x1b\[[0-9;]*m', '', log_raw.decode())
xml_raw = (PKG / 'gate-attempt1/native-junit.xml').read_bytes()
require(sha(xml_raw) == result['native_junit']['sha256'] == '6b0ea538e81b2de5b564de68727b6564df2f4870b4a7f48d7d26f2a72654a4e3', 'native XML pin')
require(len(xml_raw) == result['native_junit']['bytes'] == 23186, 'native XML bytes')
xml = ET.fromstring(xml_raw)
cases = list(xml.iter('testcase'))
xml_names = [case.attrib['name'] for case in cases]
require(len(cases) == len(set(xml_names)) == 85, '85 unique native XML cases')
require(all(len(case) == 0 for case in cases), 'no failed/skipped/retried XML cases')
require(xml.attrib['tests'] == '85' and xml.attrib['failures'] == xml.attrib['errors'] == '0', 'XML totals')
require(xml.attrib['uuid'] == 'cdc48269-3111-4cb2-8925-ba4bb46a4063' and xml.attrib['uuid'] in log, 'run identity in original log and XML')
pass_names = re.findall(r'\bPASS\s+\[[^\]]+\]\s+\(\s*\d+/85\)\s+codex-hepta-agentd::decision_replay_binding\s+(\S+)', log)
require(len(pass_names) == 85 and set(pass_names) == set(xml_names), 'native log and XML cases agree')
require('85 tests run: 85 passed' in log and '4 skipped' in log, 'normal gate totals')
cross = read('CASE_CROSSCHECK_V1.json')
require({case['name'] for case in cross['cases']} == set(xml_names), 'agent case crosscheck independently reproduced')
detached = sorted(name for name in xml_names if '::detached_fit::' in name)
require(len(detached) == 6, 'all six C6 detached cases')
answer = {
    'schema': 'hepta.root.c6-linux-qualification-review.v2', 'status': 'passed',
    'gate_job': '1a29cdc026e-d253-8e43', 'authority_exit': 0,
    'authority_cancelled': False, 'authority_timed_out': False,
    'archive_sha256': sha(raw), 'package_files': 39, 'archive_entries': 42, 'archive_directories': 3,
    'first_final_checker_job': '1a29d064416-d253-91df',
    'first_final_checker_failure': 'incorrectly equated tar entries with regular files; the three original directory entries are now classified explicitly',
    'metadata_inspection_job': '1a29d077c0b-d253-91f8',
    'full_source_manifest_sha256': sha(source_raw), 'full_source_paths': 13632,
    'full_source_bytes': 216286214, 'whole_tree': whole, 'codex_tree': codex,
    'source_changes': [], 'passed': 85, 'ignored_helpers': 4,
    'native_junit_sha256': sha(xml_raw), 'native_log_sha256': sha(log_raw),
    'native_run_uuid': xml.attrib['uuid'], 'c6_cases': detached,
    'command_wall_seconds': result['elapsed_seconds'], 'nextest_seconds': float(xml.attrib['time']),
    'root_initial_inspection_job': '1a29cf43482-d253-9049',
    'root_initial_inspection_error': 'wrong expected manifest filename after successful archive extraction',
    'root_manifest_recovery_job': '1a29cfbb0e2-d253-90fa',
    'functional_reruns_by_this_checker': 0,
    'limits': 'Exact C6 final Agentd target on native Linux; no C7, Windows, full-repository or training-performance qualification.'
}
out = ROOT / 'ROOT_C6_LINUX_CHECK_V2.json'
with out.open('x') as f:
    json.dump(answer, f, indent=2); f.write('\n')
print(json.dumps(answer))
