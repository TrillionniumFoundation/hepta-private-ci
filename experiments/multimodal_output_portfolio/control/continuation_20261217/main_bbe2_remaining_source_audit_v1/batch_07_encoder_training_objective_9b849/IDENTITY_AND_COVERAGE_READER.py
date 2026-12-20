"""Saved-byte identity and semantic-coverage accounting only; no repository imports."""
import collections
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/main_bbe2_remaining_source_audit_v1')
OUT = BASE / 'batch_07_encoder_training_objective_9b849'
PRIOR = BASE / 'batch_06_modal_training_chain_9b849'
COMMIT = '9b849ab60cb26677831b3fcac409317093e9585e'
TREE = '87bc796d1993c52fb13ebd1a45edd7b0cc446af2'
checks = []

def check(label, condition):
    checks.append({'label': label, 'passed': bool(condition)})
    if not condition:
        raise ValueError(label)

def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def write(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

tree_raw = (BASE / 'main_9b849_delta' / 'FULL_TREE_9B849.json').read_bytes()
prior_raw = (PRIOR / 'CURRENT_COVERAGE_V2.json').read_bytes()
check('fixed complete tree immutable Git pin', blob(tree_raw) == 'dd2065c4d76fe919e0f649046336ae1fd76b380a')
check('inherited302 immutable Git pin', blob(prior_raw) == '0041680f70c2a17a1deea4bd165dc726eed0b2eb')
tree, prior = json.loads(tree_raw), json.loads(prior_raw)
check('source commit and tree exact', tree['commit'] == COMMIT and tree['root_tree'] == TREE and prior['source_commit'] == COMMIT and prior['source_tree'] == TREE)
check('tree complete', tree['complete'] is True)
entries = {e['path']: e for e in tree['entries']}
check('14307 unique tree paths', len(entries) == len(tree['entries']) == 14307)
check('12636 fixed source blobs', sum(e['type'] == 'blob' for e in entries.values()) == 12636)
covered = {}
for inherited in prior['current_reviewed_files']:
    path = inherited['path']
    e = entries[path]
    check('inherited exact blob and size: ' + path, inherited['git_blob'] == e['sha'] and inherited['bytes'] == e['size'])
    covered[path] = dict(inherited, scope='inherited_full_semantic_coverage_same_blob_9b849')
check('302 unique inherited paths', len(covered) == 302)

pins = read(OUT / 'SOURCE_FETCH_PINS.json')
notes = read(OUT / 'READ_NOTES.json')
selection = read(OUT / 'SELECTION.json')
check('pins and notes fixed commit', pins['source_commit'] == notes['commit'] == selection['source_commit'] == COMMIT)
check('48 source pins notes selection', len(pins['files']) == len({e['path'] for e in pins['files']}) == len(notes['notes']) == selection['selected_count'] == 48)
check('selection same pins', pins['files'] == selection['files'])
records = []
for pin in sorted(pins['files'], key=lambda x: x['path']):
    path = pin['path']
    check('new path distinct: ' + path, path not in covered)
    raw = (OUT / 'sources' / path).read_bytes()
    expected = entries[path]
    note = notes['notes'][path]
    check('source Git identity: ' + path, blob(raw) == pin['git_blob'] == expected['sha'])
    check('source exact byte length: ' + path, len(raw) == pin['bytes'] == expected['size'])
    check('full file line count: ' + path, len(raw.splitlines()) == note['lines'])
    check('full read evidence exists: ' + path, bool(note['read_chunks']) and bool(note['note']))
    row = {
        'path': path, 'git_blob': blob(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
        'bytes': len(raw), 'lines': len(raw.splitlines()),
        'scope': 'new_entire_file_static_semantics_no_execution',
        'read_ranges': 'entire file', 'read_chunks': note['read_chunks'], 'finding': note['note'],
    }
    records.append(row)
    covered[path] = row
check('350 unique reviewed paths', len(covered) == 350)
check('18533 new full source lines', sum(e['lines'] for e in records) == 18533)
check('735074 new full source bytes', sum(e['bytes'] for e in records) == 735074)

inventory = {e['path']: e for e in read(BASE / 'INVENTORY.json')['files']}
classified = []
for path, entry in sorted(entries.items()):
    if entry['type'] != 'blob':
        continue
    if path in inventory:
        kind = inventory[path]['inventory_class']
        group = inventory[path]['directory_group']
    else:
        p = Path(path)
        group = '/'.join(p.parts[:2])
        check('known new source group: ' + path, group in ['codex-rs/hepta-infer-worker-host', 'codex-rs/hepta-neuron'])
        if p.suffix == '.md':
            kind = 'documentation_or_license'
        elif p.suffix == '.rs' and (p.stem.endswith('_tests') or '_test_support' in p.stem):
            kind = 'test_or_test_support_source'
        elif p.suffix == '.rs':
            kind = 'implementation_candidate'
        else:
            raise ValueError(path)
    classified.append({'path': path, 'inventory_class': kind, 'directory_group': group, 'read': path in covered})
classes = {e['path']: e for e in classified}
new_classes = collections.Counter(classes[e['path']]['inventory_class'] for e in records)
new_hepta_classes = collections.Counter(classes[e['path']]['inventory_class'] for e in records if classes[e['path']]['directory_group'].startswith('codex-rs/hepta-'))
check('24 implementation21 qualification3 tests', new_classes == {'implementation_candidate': 24, 'qualification_source': 21, 'test_or_test_support_source': 3})
check('24 Hepta implementation2 Hepta tests', new_hepta_classes == {'implementation_candidate': 24, 'test_or_test_support_source': 2})
remaining = collections.Counter(e['inventory_class'] for e in classified if not e['read'])
remaining_hepta = collections.Counter(e['inventory_class'] for e in classified if not e['read'] and e['directory_group'].startswith('codex-rs/hepta-'))
groups = {}
for e in classified:
    if not e['directory_group'].startswith('codex-rs/hepta-'):
        continue
    group = groups.setdefault(e['directory_group'], {'all': collections.Counter(), 'unread': collections.Counter()})
    group['all'][e['inventory_class']] += 1
    if not e['read']:
        group['unread'][e['inventory_class']] += 1
for name, count in prior['remaining_hepta_class_counts'].items():
    check('remaining Hepta delta: ' + name, remaining_hepta[name] == count - new_hepta_classes.get(name, 0))
for name, count in prior['remaining_repository_class_counts'].items():
    check('remaining repository delta: ' + name, remaining[name] == count - new_classes.get(name, 0))
write('SOURCE_IDENTITIES.json', records)
write('CURRENT_COVERAGE.json', {
    'schema': 'hepta.9b849.batch07.semantic-coverage.v1',
    'source_commit': COMMIT, 'source_tree': TREE,
    'prior_coverage_git_blob': blob(prior_raw), 'same_blob_inherited_count': 302,
    'new_full_read_count': len(records), 'new_full_lines': sum(e['lines'] for e in records),
    'new_full_bytes': sum(e['bytes'] for e in records), 'new_class_counts': dict(new_classes),
    'new_hepta_class_counts': dict(new_hepta_classes), 'new_full_read_files': records,
    'current_reviewed_path_count': len(covered),
    'current_reviewed_files': sorted(covered.values(), key=lambda x: x['path']),
    'remaining_repository_class_counts': dict(remaining),
    'remaining_hepta_class_counts': dict(remaining_hepta),
    'hepta_directory_counts': {k: {a: dict(b) for a, b in v.items()} for k, v in sorted(groups.items())},
    'scope': '302 inherited exact-blob full semantic reads plus48 new entire source files. Pure saved-byte metadata checks only; no repository imports, AST, scientific/Rust/Python tests, H/cloud, or refs. Qualification source presence is not execution evidence or default product integration.',
    'repository_code_executed': False, 'tests_executed': False, 'ref_updated': False,
})
write('IDENTITY_CHECKS.json', {'schema': 'hepta.audit.saved-byte-metadata-checks.v1', 'all_passed': all(e['passed'] for e in checks), 'checks': checks})
print(json.dumps({'all_checks_passed': True, 'checks': len(checks), 'new_full_files': len(records), 'new_full_lines': sum(e['lines'] for e in records), 'new_full_bytes': sum(e['bytes'] for e in records), 'inherited': 302, 'total_coverage': len(covered), 'new_class_counts': dict(new_classes), 'remaining_hepta': dict(remaining_hepta)}, ensure_ascii=False))

