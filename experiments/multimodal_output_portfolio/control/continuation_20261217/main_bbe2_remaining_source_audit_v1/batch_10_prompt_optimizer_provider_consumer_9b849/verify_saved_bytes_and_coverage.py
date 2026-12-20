"""Saved bytes, exact static proposal diff, and incremental coverage only.
No repository imports, AST, compilation, tests, model inference or cloud actions.
"""
import collections
import difflib
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/main_bbe2_remaining_source_audit_v1')
OUT = BASE / 'batch_10_prompt_optimizer_provider_consumer_9b849'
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
check('immutable prior446 Git pin', git_blob(prior_raw) == '72eab2669141e290c5bb7193d085d4a2e6a2058b')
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
check('446 inherited distinct', len(covered) == 446)
pins = read(OUT / 'SOURCE_FETCH_PINS.json')
selection = read(OUT / 'SELECTION.json')
notes = read(OUT / 'READ_NOTES.json')
original = {row['path']: row for row in read(OUT / 'ORIGINAL_SOURCE_IDENTITIES.json')}
check('pins and selection commit exact', pins['source_commit'] == selection['source_commit'] == COMMIT)
check('pins and selection exact48', pins['files'] == selection['files'] and len(pins['files']) == len(notes) == len(original) == 48)
new_files = []
new_classes = collections.Counter()
new_hepta_classes = collections.Counter()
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
    check('frozen Codex Rust source scope: ' + path, path.startswith('codex-rs/') and path.endswith('.rs'))
    kind = 'test_or_test_support_source' if Path(path).stem.endswith('_tests') else 'implementation_candidate'
    is_hepta = path.startswith('codex-rs/hepta-')
    check('explicit selection classification agrees: ' + path, pin['class'] == kind and pin['hepta'] == is_hepta)
    new_classes[kind] += 1
    if is_hepta:
        new_hepta_classes[kind] += 1
        group = '/'.join(Path(path).parts[:2])
        new_groups.setdefault(group, collections.Counter())[kind] += 1
    row = {'path': path, 'git_blob': git_blob(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw), 'lines': len(raw.splitlines()), 'scope': 'new_entire_file_static_semantics_no_execution', 'read_ranges': 'entire file', 'read_chunks': note['read_chunks'], 'finding': note['note']}
    new_files.append(row)
    covered[path] = row
check('48 new full files40implementation8tests', len(new_files) == 48 and new_classes == {'implementation_candidate': 40, 'test_or_test_support_source': 8})
check('27Hepta implementation4tests', new_hepta_classes == {'implementation_candidate': 27, 'test_or_test_support_source': 4})
check('27405lines1030602bytes', sum(row['lines'] for row in new_files) == 27405 and sum(row['bytes'] for row in new_files) == 1030602)
check('494 total full source paths', len(covered) == 494)
remaining_repo = dict(prior['remaining_repository_class_counts'])
remaining_hepta = dict(prior['remaining_hepta_class_counts'])
groups = json.loads(json.dumps(prior['hepta_directory_counts']))
for kind, count in new_classes.items():
    check('remaining repository category sufficient: ' + kind, remaining_repo[kind] >= count)
    remaining_repo[kind] -= count
for kind, count in new_hepta_classes.items():
    check('remaining Hepta category sufficient: ' + kind, remaining_hepta[kind] >= count)
    remaining_hepta[kind] -= count
for group, counts in new_groups.items():
    for kind, count in counts.items():
        check('remaining directory category sufficient: ' + group + '/' + kind, groups[group]['unread'][kind] >= count)
        groups[group]['unread'][kind] -= count
        if groups[group]['unread'][kind] == 0:
            del groups[group]['unread'][kind]
check('511remaining Hepta implementation579tests', remaining_hepta['implementation_candidate'] == 511 and remaining_hepta['test_or_test_support_source'] == 579)
check('3884remaining repo implementation2026tests', remaining_repo['implementation_candidate'] == 3884 and remaining_repo['test_or_test_support_source'] == 2026)
for group, count in [('codex-rs/hepta-prompt-optimizer', 19), ('codex-rs/hepta-prompt-registry', 8)]:
    check('implementation full coverage: ' + group, groups[group]['all']['implementation_candidate'] == count and groups[group]['unread'].get('implementation_candidate', 0) == 0)
path = 'codex-rs/hepta-prompt-registry/src/durable.rs'
source = (OUT / 'sources' / path).read_bytes()
proposed = (OUT / 'proposal' / path).read_bytes()
check('proposal source is reviewed exact selected preimage', git_blob(source) == 'a7cae3ecdab8cc78032e20401f57fbf02a02a9f5' == entries[path]['sha'] and path in notes)
check('proposal distinct utf8 text and trailing newline', source != proposed and proposed.decode('utf-8').endswith('\n'))
delta = ''.join(difflib.unified_diff(source.decode('utf-8').splitlines(keepends=True), proposed.decode('utf-8').splitlines(keepends=True), fromfile='a/' + path, tofile='b/' + path))
patch = (OUT / 'PROFILE_REOPEN_CONSISTENCY_PROPOSAL.patch').read_text(encoding='utf-8')
check('exact one file two hunk static patch', patch == delta and patch.count('\n@@ ') == 2)
check('proposal has two identity fields and one new regression fixture', delta.count('+                    binding.model_id.clone(),') == 1 and delta.count('+                    binding.model_version.clone(),') == 1 and proposed.count(b'fn restart_preserves_distinct_model_identity_profiles()') == 1)
proposal_pins = [{'path': path, 'original_git_blob': git_blob(source), 'proposed_git_blob': git_blob(proposed), 'bytes': len(proposed), 'lines': len(proposed.splitlines()), 'sha256': hashlib.sha256(proposed).hexdigest(), 'status': 'static proposal only; not applied to any repository tree; Rust tests not run'}]
write('PROPOSAL_SOURCE_IDENTITIES.json', proposal_pins)
write('SOURCE_IDENTITIES.json', new_files)
write('CURRENT_COVERAGE.json', {
    'schema': 'hepta.9b849.batch10.semantic-coverage.v1',
    'source_commit': COMMIT, 'source_tree': TREE,
    'prior_coverage_git_blob': git_blob(prior_raw), 'same_blob_inherited_count': 446,
    'new_full_read_count': 48, 'new_full_lines': 27405, 'new_full_bytes': 1030602,
    'new_class_counts': dict(new_classes), 'new_hepta_class_counts': dict(new_hepta_classes),
    'new_full_read_files': new_files, 'current_reviewed_path_count': len(covered),
    'current_reviewed_files': sorted(covered.values(), key=lambda row: row['path']),
    'remaining_repository_class_counts': remaining_repo,
    'remaining_hepta_class_counts': remaining_hepta,
    'hepta_directory_counts': groups,
    'scope': '446 inherited exact-blob full semantic reads plus48 entirely read sources. Category counts incrementally inherit pinned prior446 coverage on the same complete fixed tree; original classification inventory is not reconstructed or claimed freshly rerun. codex-rs/ext/hepta-prompt follows original non-hepta-prefix census classification despite Hepta semantic relevance. All19 prompt-optimizer implementation-class paths read includes7 policy-family files not declared by crate lib.rs; read coverage is not runtime integration. Static narrow persistence-consistency proposal retained separately. No repository imports, AST, project tests, science, H/cloud, or ref changes.',
    'repository_code_executed': False, 'tests_executed': False, 'ref_updated': False,
})
write('IDENTITY_CHECKS.json', {'schema': 'hepta.audit.saved-byte-metadata-checks.v1', 'all_passed': all(row['passed'] for row in checks), 'checks': checks})
print(json.dumps({'all_checks_passed': True, 'checks': len(checks), 'new_source_files': len(new_files), 'new_source_lines': sum(row['lines'] for row in new_files), 'new_source_bytes': sum(row['bytes'] for row in new_files), 'inherited': 446, 'total_coverage': len(covered), 'remaining_hepta': remaining_hepta, 'proposal_files': len(proposal_pins)}, ensure_ascii=False))
