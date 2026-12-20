"""Recovery saved-byte identities and incremental coverage only; no repository imports."""
import collections
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/main_bbe2_remaining_source_audit_v1')
OUT = BASE / 'batch_08_objective_artifact_plasticity_9b849'
PRIOR_DIR = BASE / 'batch_07_encoder_training_objective_9b849'
COMMIT = '9b849ab60cb26677831b3fcac409317093e9585e'
TREE = '87bc796d1993c52fb13ebd1a45edd7b0cc446af2'
checks = []

def check(label, value):
    checks.append({'label': label, 'passed': bool(value)})
    if not value:
        raise ValueError(label)

def git_blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def write(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

tree_raw = (OUT / 'RECOVERY_INPUTS/FULL_TREE_9B849.json').read_bytes()
prior_raw = (OUT / 'RECOVERY_INPUTS/PRIOR_COVERAGE.json').read_bytes()
check('immutable full tree Git pin', git_blob(tree_raw) == 'dd2065c4d76fe919e0f649046336ae1fd76b380a')
check('immutable prior350 Git pin', git_blob(prior_raw) == '6599a82bf3c8744f25e175a97d35d7161118260f')
tree, prior = json.loads(tree_raw), json.loads(prior_raw)
check('same frozen source commit and tree', tree['commit'] == prior['source_commit'] == COMMIT and tree['root_tree'] == prior['source_tree'] == TREE)
check('tree complete', tree['complete'] is True)
entries = {row['path']: row for row in tree['entries']}
check('complete tree14307 paths12636blobs', len(entries) == len(tree['entries']) == 14307 and sum(row['type'] == 'blob' for row in entries.values()) == 12636)
covered = {}
for row in prior['current_reviewed_files']:
    path = row['path']
    check('inherited same blob and length: ' + path, row['git_blob'] == entries[path]['sha'] and row['bytes'] == entries[path]['size'])
    covered[path] = dict(row, scope='inherited_full_semantic_coverage_same_blob_9b849')
check('350 inherited distinct', len(covered) == 350)
pins = read(OUT / 'SOURCE_FETCH_PINS.json')
selection = read(OUT / 'SELECTION.json')
notes = read(OUT / 'READ_NOTES.json')
original = {row['path']: row for row in read(OUT / 'ORIGINAL_SOURCE_IDENTITIES.json')}
check('pins and selection commit exact', pins['source_commit'] == selection['source_commit'] == COMMIT)
check('pins and selection exact48', pins['files'] == selection['files'] and len(pins['files']) == len(notes) == len(original) == 48)
new_files = []
new_classes = collections.Counter()
new_groups = {}
for pin in sorted(pins['files'], key=lambda row: row['path']):
    path = pin['path']
    check('new distinct source: ' + path, path not in covered)
    raw = (OUT / 'sources' / path).read_bytes()
    note = notes[path]
    initial = original[path]
    check('source exact initial Git and tree: ' + path, git_blob(raw) == initial['git_blob'] == pin['git_blob'] == entries[path]['sha'])
    check('source exact initial SHA256: ' + path, hashlib.sha256(raw).hexdigest() == initial['sha256'])
    check('source exact initial length: ' + path, len(raw) == initial['bytes'] == pin['bytes'] == entries[path]['size'])
    check('source complete line count: ' + path, len(raw.splitlines()) == initial['lines'] == note['lines'])
    check('whole-file read record present: ' + path, bool(note['note']) and bool(note['read_chunks']))
    check('known Hepta Rust implementation or test scope: ' + path, path.startswith('codex-rs/hepta-') and path.endswith('.rs'))
    kind = 'test_or_test_support_source' if Path(path).stem.endswith('_tests') else 'implementation_candidate'
    new_classes[kind] += 1
    group = '/'.join(Path(path).parts[:2])
    new_groups.setdefault(group, collections.Counter())[kind] += 1
    row = {'path': path, 'git_blob': git_blob(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw), 'lines': len(raw.splitlines()), 'scope': 'new_entire_file_static_semantics_no_execution', 'read_ranges': 'entire file', 'read_chunks': note['read_chunks'], 'finding': note['note']}
    new_files.append(row)
    covered[path] = row
check('48 new full files45implementation3tests', len(new_files) == 48 and new_classes == {'implementation_candidate': 45, 'test_or_test_support_source': 3})
check('16334lines587223bytes', sum(row['lines'] for row in new_files) == 16334 and sum(row['bytes'] for row in new_files) == 587223)
check('398 total full source paths', len(covered) == 398)
remaining_repo = dict(prior['remaining_repository_class_counts'])
remaining_hepta = dict(prior['remaining_hepta_class_counts'])
groups = json.loads(json.dumps(prior['hepta_directory_counts']))
for kind, count in new_classes.items():
    check('remaining prior category sufficient: ' + kind, remaining_repo[kind] >= count and remaining_hepta[kind] >= count)
    remaining_repo[kind] -= count
    remaining_hepta[kind] -= count
for group, counts in new_groups.items():
    for kind, count in counts.items():
        check('remaining directory category sufficient: ' + group + '/' + kind, groups[group]['unread'][kind] >= count)
        groups[group]['unread'][kind] -= count
        if groups[group]['unread'][kind] == 0:
            del groups[group]['unread'][kind]
check('582remaining Hepta implementation587tests', remaining_hepta['implementation_candidate'] == 582 and remaining_hepta['test_or_test_support_source'] == 587)
for group, count in [('codex-rs/hepta-objective', 16), ('codex-rs/hepta-learning-artifacts', 37), ('codex-rs/hepta-plasticity', 18)]:
    check('implementation full coverage: ' + group, groups[group]['all']['implementation_candidate'] == count and groups[group]['unread'].get('implementation_candidate', 0) == 0)
check('Agentd58of83implementation', groups['codex-rs/hepta-agentd']['all']['implementation_candidate'] == 83 and groups['codex-rs/hepta-agentd']['unread']['implementation_candidate'] == 25)
prior_delivery = read(PRIOR_DIR / 'DELIVERY.json')
check('restored batch07 DELIVERY pin', git_blob((PRIOR_DIR / 'DELIVERY.json').read_bytes()) == 'f6f64d0aa5cf68710193a81233a2a25881dd8783')
for item in prior_delivery['payload_files']:
    raw = (PRIOR_DIR / item['path']).read_bytes()
    check('restored batch07 payload: ' + item['path'], git_blob(raw) == item['git_blob'] and len(raw) == item['bytes'] and hashlib.sha256(raw).hexdigest() == item['sha256'])
write('SOURCE_IDENTITIES.json', new_files)
write('CURRENT_COVERAGE.json', {
    'schema': 'hepta.9b849.batch08.semantic-coverage.recovered-v1',
    'source_commit': COMMIT, 'source_tree': TREE,
    'prior_coverage_git_blob': git_blob(prior_raw), 'same_blob_inherited_count': 350,
    'new_full_read_count': 48, 'new_full_lines': 16334, 'new_full_bytes': 587223,
    'new_class_counts': dict(new_classes), 'new_hepta_class_counts': dict(new_classes),
    'new_full_read_files': new_files, 'current_reviewed_path_count': len(covered),
    'current_reviewed_files': sorted(covered.values(), key=lambda row: row['path']),
    'remaining_repository_class_counts': remaining_repo,
    'remaining_hepta_class_counts': remaining_hepta,
    'hepta_directory_counts': groups,
    'scope': '350 inherited exact-blob full semantic reads plus48 entirely read sources. Coverage recalculated after tool environment change from fixed complete tree, immutable prior350 coverage and exact retained source bytes; category counts incrementally inherited from that pinned classification. Original pre-change complete-inventory metadata pass68c64b657checks preserved as history. No repository imports, AST, tests, science, H/cloud, or ref changes.',
    'repository_code_executed': False, 'tests_executed': False, 'ref_updated': False,
})
write('IDENTITY_CHECKS.json', {'schema': 'hepta.audit.saved-byte-recovery-metadata-checks.v1', 'all_passed': all(row['passed'] for row in checks), 'checks': checks})
print(json.dumps({'all_checks_passed': True, 'checks': len(checks), 'restored_source_files': len(new_files), 'restored_source_bytes': sum(row['bytes'] for row in new_files), 'inherited': 350, 'total_coverage': len(covered), 'remaining_hepta': remaining_hepta}, ensure_ascii=False))
