"""Byte identity, exact static proposal diff, and incremental coverage only."""
import collections
import difflib
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/main_bbe2_remaining_source_audit_v1')
OUT = BASE / 'batch_09_prompt_inference_ndu_evaluation_9b849'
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

tree_raw = (BASE / 'batch_08_objective_artifact_plasticity_9b849/RECOVERY_INPUTS/FULL_TREE_9B849.json').read_bytes()
prior_raw = (OUT / 'RECOVERY_INPUTS/PRIOR_COVERAGE.json').read_bytes()
check('immutable full tree Git pin', git_blob(tree_raw) == 'dd2065c4d76fe919e0f649046336ae1fd76b380a')
check('immutable prior398 Git pin', git_blob(prior_raw) == '8b5f28c66c9b21cb83168f010d86c6982f08a7cc')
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
check('398 inherited distinct', len(covered) == 398)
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
check('48 new full files44implementation4tests', len(new_files) == 48 and new_classes == {'implementation_candidate': 44, 'test_or_test_support_source': 4})
check('19073lines706046bytes', sum(row['lines'] for row in new_files) == 19073 and sum(row['bytes'] for row in new_files) == 706046)
check('446 total full source paths', len(covered) == 446)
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
check('538remaining Hepta implementation583tests', remaining_hepta['implementation_candidate'] == 538 and remaining_hepta['test_or_test_support_source'] == 583)
for group, count in [('codex-rs/hepta-intelligence', 23), ('codex-rs/hepta-context-compiler', 8), ('codex-rs/hepta-codex-adapter', 6)]:
    check('implementation full coverage: ' + group, groups[group]['all']['implementation_candidate'] == count and groups[group]['unread'].get('implementation_candidate', 0) == 0)
proposal_paths = [
    'codex-rs/hepta-context-compiler/src/provider_request.rs',
    'codex-rs/hepta-context-compiler/src/v2.rs',
    'codex-rs/hepta-context-compiler/src/provider_request_tests.rs',
]
proposal_diffs = []
proposal_pins = []
for path in proposal_paths:
    source = (OUT / 'sources' / path).read_bytes()
    proposed = (OUT / 'proposal' / path).read_bytes()
    check('proposal source is reviewed exact selected preimage: ' + path, git_blob(source) == entries[path]['sha'] and path in notes)
    check('proposal distinct utf8 text and trailing newline: ' + path, source != proposed and proposed.decode('utf-8').endswith('\n'))
    proposal_diffs.append(''.join(difflib.unified_diff(source.decode('utf-8').splitlines(keepends=True), proposed.decode('utf-8').splitlines(keepends=True), fromfile='a/' + path, tofile='b/' + path)))
    proposal_pins.append({'path': path, 'original_git_blob': git_blob(source), 'proposed_git_blob': git_blob(proposed), 'bytes': len(proposed), 'lines': len(proposed.splitlines()), 'sha256': hashlib.sha256(proposed).hexdigest(), 'status': 'static proposal only; not applied to any repository tree; Rust tests not run'})
patch = (OUT / 'CANONICAL_REALIZATION_VALIDATION_PROPOSAL.patch').read_text(encoding='utf-8')
check('exact three file unified static patch', patch == ''.join(proposal_diffs) and patch.count('\n@@ ') == 3)
write('PROPOSAL_SOURCE_IDENTITIES.json', proposal_pins)
write('SOURCE_IDENTITIES.json', new_files)
write('CURRENT_COVERAGE.json', {
    'schema': 'hepta.9b849.batch09.semantic-coverage.v1',
    'source_commit': COMMIT, 'source_tree': TREE,
    'prior_coverage_git_blob': git_blob(prior_raw), 'same_blob_inherited_count': 398,
    'new_full_read_count': 48, 'new_full_lines': 19073, 'new_full_bytes': 706046,
    'new_class_counts': dict(new_classes), 'new_hepta_class_counts': dict(new_classes),
    'new_full_read_files': new_files, 'current_reviewed_path_count': len(covered),
    'current_reviewed_files': sorted(covered.values(), key=lambda row: row['path']),
    'remaining_repository_class_counts': remaining_repo,
    'remaining_hepta_class_counts': remaining_hepta,
    'hepta_directory_counts': groups,
    'scope': '398 inherited exact-blob full semantic reads plus48 entirely read sources. Category counts incrementally inherit the pinned prior398 coverage on the same complete fixed tree; original classification inventory is not reconstructed or claimed freshly rerun. Static narrow input-validation proposal retained separately. No repository imports, AST, project tests, science, H/cloud, or ref changes.',
    'repository_code_executed': False, 'tests_executed': False, 'ref_updated': False,
})
write('IDENTITY_CHECKS.json', {'schema': 'hepta.audit.saved-byte-metadata-checks.v1', 'all_passed': all(row['passed'] for row in checks), 'checks': checks})
print(json.dumps({'all_checks_passed': True, 'checks': len(checks), 'new_source_files': len(new_files), 'new_source_lines': sum(row['lines'] for row in new_files), 'new_source_bytes': sum(row['bytes'] for row in new_files), 'inherited': 398, 'total_coverage': len(covered), 'remaining_hepta': remaining_hepta, 'proposal_files': len(proposal_pins)}, ensure_ascii=False))
