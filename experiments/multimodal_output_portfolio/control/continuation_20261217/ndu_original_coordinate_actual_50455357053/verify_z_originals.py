"""One fixed ZIP, data only. Archive sources are never imported or executed."""
import collections
import hashlib
import json
import pathlib
import re
import stat
import xml.etree.ElementTree as ET
import zipfile

ARCHIVE = pathlib.Path('/workspace/scratch/722d298732ac/ndu_data_checks/ndu_original_coordinate_50455357053.zip')
OUT = ARCHIVE.parent / 'repo_audit_z_50455357053_actual'
SOURCE = '428e2a64f20735bbf05ddaa560ee40251677462e'
TREE = '03dcc28c9ed65df522990ad613663e0672bbdc25'
BASE = '7ff9f589df37f749516012f453e64ed727470555'
EVENT = '2d32129016f78f1ca5005445d9ae059eca57d381'
REQUIRED = [
 'evaluator::tests::invalid_scalarization_is_rejected_for_every_frontier_shape',
 'owner::tests::owner_rejects_invalid_scalarization_before_opening_projection_store',
 'coefficient_profile::tests::solved_regression_projects_original_coordinates_for_increment_and_rate_profiles',
 'coefficient_profile::tests::solved_regression_rejects_whitened_profile_without_disabling_whitened_conversion',
]
checks = []
def check(name, condition):
    checks.append({'name': name, 'passed': bool(condition)})
    if not condition:
        raise ValueError(name)
def ident(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest(), 'git_blob': hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest()}
def pairs(rows):
    d = {}
    for k, v in rows:
        if k in d:
            raise ValueError('duplicate JSON key: ' + k)
        d[k] = v
    return d
def parse(b):
    return json.loads(b, object_pairs_hook=pairs)
def pin(name, b, expected):
    a = ident(b)
    check(name + ': full identity', all(a[k] == expected[k] for k in a))
    return a
def safe(name):
    return bool(name) and not name.startswith('/') and '\\' not in name and ':' not in name and all(p not in ('', '.', '..') for p in name.split('/'))

archive_id = ident(ARCHIVE.read_bytes())
check('ZIP fixed bytes/SHA', archive_id['bytes'] == 2120022 and archive_id['sha256'] == '571095e492fb8af7c6cd973b6cbf579fc0b67ac285bf9df4ff2c8b1cb019175f')
content, members = {}, []
with zipfile.ZipFile(ARCHIVE) as z:
    infos = z.infolist()
    check('584 unique members', len(infos) == len({i.filename for i in infos}) == 584)
    check('8324961 expanded bytes', sum(i.file_size for i in infos) == 8324961)
    for i in infos:
        check(i.filename + ': regular safe path', safe(i.filename) and not i.is_dir() and stat.S_IFMT(i.external_attr >> 16) in (0, stat.S_IFREG) and not i.flag_bits & 1)
        b = z.read(i)
        check(i.filename + ': whole length/CRC', len(b) == i.file_size)
        content[i.filename] = b
        members.append({'path': i.filename, 'crc32': format(i.CRC, '08x'), **ident(b)})
manifest = parse(content['gate/artifact_manifest.json'])['files']
check('578 exact manifest members', len(manifest) == 578 and {'gate/' + p for p in manifest} == {p for p in content if p.startswith('gate/')} - {'gate/artifact_manifest.json'})
for p, s in manifest.items():
    check(p + ': safe manifest path', safe(p))
    pin(p, content['gate/' + p], s)
outer = {'setup/rustup.stderr', 'setup/rustup.stdout', 'workflow_context.json', 'workflow_steps.json', 'workflow_metadata.sha256'}
check('five exact outer files', {p for p in content if not p.startswith('gate/')} == outer)
checksum_rows = content['workflow_metadata.sha256'].decode().splitlines()
check('two outer checksums', len(checksum_rows) == 2)
for row in checksum_rows:
    digest, p = row.split('  ', 1)
    name = pathlib.PurePosixPath(p).name
    check('outer checksum ' + name, name in ('workflow_context.json', 'workflow_steps.json') and ident(content[name])['sha256'] == digest)
r = parse(content['gate/execution_receipt.json'])
run_path = next(p for p in content if p.startswith('gate/engineering/') and p.endswith('/RUN_ACTIONS.json'))
wf_path = 'gate/engineering/.github/workflows/ndu-original-coordinate-engineering-v1.yml'
helper_path = next(p for p in content if p.startswith('gate/engineering/') and p.endswith('/run_ndu_original_coordinate_ci.py'))
for p, sha in [(run_path, '078c260ede6e343a9767297163c7b17fac81f57e'), (wf_path, 'acf384006372ec36f6c1d704fe3402946b02071a'), (helper_path, '6c91bb11ba0f0d88294489234713cccb88dcc55a')]:
    check('fixed engineering ' + p, ident(content[p])['git_blob'] == sha)
run = parse(content[run_path])
context = parse(content['workflow_context.json'])
steps = parse(content['workflow_steps.json'])
check('exact workflow context', context == {'sha': EVENT, 'run_id': '50455357053', 'run_attempt': '1', 'source_commit': SOURCE, 'format_base': BASE})
check('receipt source/tree/event/base', (r['source_commit'], r['source_tree'], r['engineering_event_sha'], r['format_base']) == (SOURCE, TREE, EVENT, BASE))
check('RUN source/tree/base/packages', (run['source_commit'], run['source_tree'], run['base_commit'], run['packages']) == (SOURCE, TREE, BASE, ['codex-hepta-ndu']))
check('four exact required tests', run['required_tests'] == REQUIRED)
check('workflow original steps succeeded', all(s['outcome'] == s['conclusion'] == 'success' for s in steps.values()))
check('exact original checkouts', steps['engineering']['outputs']['commit'] == EVENT and steps['source']['outputs']['commit'] == SOURCE)
check('70 unique pins', len(run['pins']) == len({p['path'] for p in run['pins']}) == 70)
check('exact two Rust changes', set(run['changed_rust']) == {'codex-rs/hepta-ndu/src/coefficient_profile.rs', 'codex-rs/hepta-ndu/src/coefficient_profile_tests.rs'})
verified = {(p['scope'], p['path']): p for p in r['verified_pins']}
check('72 verified source/engineering pins', len(verified) == len(r['verified_pins']) == 72)
for p in run['pins']:
    pin('source ' + p['path'], content['gate/source/' + p['path']], p)
    pin('receipt source ' + p['path'], content['gate/source/' + p['path']], verified[('source', p['path'])])
for p in run['engineering_sources']:
    pin('engineering ' + p['path'], content['gate/engineering/' + p['path']], p)

commands = r['commands']
check('46 unique command labels', len(commands) == len({c['label'] for c in commands}) == 46)
for i, c in enumerate(commands):
    p = 'gate/logs/' + str(i).zfill(2) + '_' + c['label'] + '.json'
    check(p + ': metadata equality', parse(content[p]) == c)
    check(c['label'] + ': completed0/group_absent', c['state'] == 'completed' and c['exit_code'] == 0 and c['group_absent'] is True)
    for s in ('stdout', 'stderr'):
        pin(c['label'] + ':' + s, content['gate/' + c[s]['path']], c[s])
by_label = {c['label']: c for c in commands}
def stdout(label):
    return content['gate/' + by_label[label]['stdout']['path']]
for label, expected in [('event_head', EVENT), ('source_head', SOURCE), ('source_tree', TREE), ('base_distance', '1')]:
    check(label + ': original stdout', stdout(label).decode().strip() == expected)
for label, args in [('just_test', ['test', '--locked', '-p', 'codex-hepta-ndu']), ('just_fix', ['fix', '-p', 'codex-hepta-ndu']), ('just_fmt', ['fmt', '--base', BASE])]:
    check(label + ': exact phase', by_label[label]['argv'][1:] == args and r['phases'][label] == by_label[label])
check('unchanged original budget', r['limits'] == {'cleanup': 2, 'command_deadline': 2040, 'final_capture': 90, 'fix': 600, 'fmt': 120, 'short': 30, 'test': 1200})
check('test/fix/fmt actual chronology', by_label['just_test']['start_unix'] + by_label['just_test']['elapsed_seconds'] <= by_label['just_fix']['start_unix'] and by_label['just_fix']['start_unix'] + by_label['just_fix']['elapsed_seconds'] <= by_label['just_fmt']['start_unix'])
snapshots = r['snapshots']
check('five exact snapshots', set(snapshots) == {'before_test', 'after_test', 'after_fix', 'after_fmt', 'final'})
for stage, snapshot in snapshots.items():
    check(stage + ': original head', stdout(stage + '_head').decode().strip() == SOURCE)
    patch = content['gate/stages/' + stage + '/source.patch']
    pin(stage + ': patch', patch, snapshot['patch'])
    check(stage + ': empty full patch/status/names/untracked', patch == stdout(stage + '_patch') == stdout(stage + '_status') == stdout(stage + '_names') == stdout(stage + '_untracked') == b'')
    check(stage + ': all pin paths', set(snapshot['files']) == {p['path'] for p in run['pins']})
    for p in run['pins']:
        data = content['gate/stages/' + stage + '/files/' + p['path']]
        pin(stage + ':' + p['path'] + ': before', data, snapshot['files'][p['path']]['before'])
        pin(stage + ':' + p['path'] + ': after', data, snapshot['files'][p['path']]['after'])
        pin(stage + ':' + p['path'] + ': frozen source', data, p)
    check(stage + ': clean flags', snapshot['worktree_clean'] is True and snapshot['pinned_bytes_unchanged'] is True and snapshot['tracked_changed'] == snapshot['untracked'] == [])
xml = content['gate/junit.xml']
check('XML no DTD/entities', b'<!DOCTYPE' not in xml.upper() and b'<!ENTITY' not in xml.upper())
root = ET.fromstring(xml)
cases = root.findall('.//testcase')
case_rows = [{'attributes': dict(c.attrib), 'child_tags': [x.tag for x in c]} for c in cases]
check('155 unique XML cases', len(cases) == len({(c.get('classname'), c.get('name')) for c in cases}) == 155)
check('no XML failure/error/skip/retry children', all(not list(c) for c in cases))
check('root XML declared counts', all(root.get(k) == v for k, v in {'tests': '155', 'skipped': '0', 'failures': '0', 'errors': '0'}.items()))
groups = dict(collections.Counter(c.get('classname') for c in cases))
check('actual 149 library/6 binary cases', groups == {'codex-hepta-ndu': 149, 'codex-hepta-ndu::bin/ndu-modality-portfolio': 6})
for name in REQUIRED:
    found = [c for c in case_rows if c['attributes']['name'] == name]
    check('required unique successful original ' + name, len(found) == 1 and found[0] == r['junit']['required_tests'][name] and found[0]['attributes']['classname'] == 'codex-hepta-ndu' and not found[0]['child_tags'])
pin('XML original', xml, r['junit_original'])
pin('XML receipt', xml, r['junit'])
stderr = content['gate/' + by_label['just_test']['stderr']['path']].decode()
check('nextest summary agrees', re.findall(r'Summary\s+\[[^\]]+\]\s+(\d+) tests run: (\d+) passed, (\d+) skipped', stderr) == [('155', '155', '0')])
check('155 actual PASS lines', len(re.findall(r'^\s+PASS \[', stderr, re.M)) == 155)
check('gate true/reexecution false', r['gate_passed'] is True and r['tests_passed'] is True and r['fix_exit_zero'] is True and r['fmt_exit_zero'] is True and r['postprocessed_content_tested'] is False and r['gate_command_replays'] == 0)
check('no science/authority claim', r['scientific_trial'] is False and r['production_authority'] is False)

OUT.mkdir(exist_ok=False)
def save(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
save('CHECKS.json', {'schema': 'hepta.z-ci-original-independent-checks.v1', 'archive': archive_id, 'checks': checks, 'count': len(checks), 'passed': all(c['passed'] for c in checks)})
save('ZIP_MEMBERS.json', {'archive': archive_id, 'members': members, 'expanded_bytes': sum(len(b) for b in content.values()), 'manifest_members': len(manifest)})
save('COMMANDS.json', [{k: c[k] for k in ('label', 'argv', 'cwd', 'state', 'exit_code', 'group_absent', 'elapsed_seconds', 'timeout_seconds')} for c in commands])
save('JUNIT_CASES.json', case_rows)
report = {'schema': 'hepta.z-ci-original-independent-reception.v1', 'archive_path': str(ARCHIVE), 'archive': archive_id, 'run_id': 50455357053, 'job_id': 155682577901, 'event': EVENT, 'source': SOURCE, 'tree': TREE, 'base': BASE, 'checks_passed': len(checks), 'zip_members': 584, 'manifest_members': 578, 'expanded_bytes': 8324961, 'source_pins': 70, 'snapshots': 5, 'commands': 46, 'junit': {'testcases': 155, 'passed': 155, 'failures': 0, 'errors': 0, 'xml_skipped': 0, 'nextest_skipped': 0, 'by_binary': groups, 'required': REQUIRED}, 'phases': {k: {f: v[f] for f in ('argv', 'elapsed_seconds', 'exit_code', 'group_absent')} for k, v in r['phases'].items()}, 'source_changes_at_all_stages': [], 'all_350_snapshots_equal_pins': True, 'final_patch_bytes': 0, 'postprocessed_content_tested_flag': False, 'source_bytes_equal_tested_input': True, 'postprocessing_reexecution_claimed': False, 'candidate_or_test_executed_during_review': False, 'H_called': False, 'ref_modified': False, 'aggregate_reaped_cpu_seconds_reported': r['aggregate_reaped_cpu_seconds'], 'usage_reported': r['usage_before_publication'], 'memory_caveat': 'OS-reported own/reaped-child high-water values are not additive or an exclusive allocation bound.'}
save('RECEPTION.json', report)
selected = {'EXECUTION_RECEIPT.original.json': 'gate/execution_receipt.json', 'ARTIFACT_MANIFEST.original.json': 'gate/artifact_manifest.json', 'JUNIT.original.xml': 'gate/junit.xml', 'WORKFLOW_CONTEXT.original.json': 'workflow_context.json', 'WORKFLOW_STEPS.original.json': 'workflow_steps.json', 'WORKFLOW_METADATA.original.sha256': 'workflow_metadata.sha256', 'RUN_ACTIONS.original.json': run_path, 'WORKFLOW.original.yml': wf_path, 'FINAL_SOURCE.original.patch': 'gate/stages/final/source.patch', 'TEST_STDERR.original.txt': 'gate/' + by_label['just_test']['stderr']['path'], 'FIX_STDERR.original.txt': 'gate/' + by_label['just_fix']['stderr']['path']}
for name, source in selected.items():
    (OUT / name).write_bytes(content[source])
save('DELIVERY_LOCAL.json', {'directory': str(OUT), 'archive': archive_id, 'files': [{'name': p.name, **ident(p.read_bytes())} for p in sorted(OUT.iterdir()) if p.is_file()]})
print(json.dumps({'passed': True, 'checks': len(checks), 'out': str(OUT), 'junit': 155, 'final_patch_bytes': 0}))
