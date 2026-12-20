"""Saved-byte identity and coverage accounting only; never imports repository code."""
import collections
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/main_bbe2_remaining_source_audit_v1')
OUT = BASE / 'batch_06_modal_training_chain_9b849'
PRIOR = BASE / 'main_9b849_delta'
COMMIT = '9b849ab60cb26677831b3fcac409317093e9585e'
TREE = '87bc796d1993c52fb13ebd1a45edd7b0cc446af2'
checks = []

def check(label, value):
    checks.append({'label': label, 'passed': bool(value)})
    if not value:
        raise ValueError(label)

def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def write(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

tree_raw = (PRIOR / 'FULL_TREE_9B849.json').read_bytes()
coverage_raw = (PRIOR / 'CURRENT_COVERAGE.json').read_bytes()
check('fixed complete tree immutable Git pin', blob(tree_raw) == 'dd2065c4d76fe919e0f649046336ae1fd76b380a')
check('inherited 254 ledger immutable Git pin', blob(coverage_raw) == '8a53aabe3c157fd37b2c2629d675f51f8c3f2d66')
tree = json.loads(tree_raw)
prior = json.loads(coverage_raw)
check('same source commit and root', tree['commit'] == COMMIT and tree['root_tree'] == TREE and prior['source_commit'] == COMMIT and prior['source_tree'] == TREE)
check('fixed tree complete', tree['complete'] is True)
entries = {e['path']: e for e in tree['entries']}
check('no duplicate tree paths', len(entries) == len(tree['entries']) == 14307)
check('fixed file count', sum(e['type'] == 'blob' for e in entries.values()) == 12636)
covered = {}
for inherited in prior['current_reviewed_files']:
    path = inherited['path']
    e = entries[path]
    check('same inherited blob and size: ' + path, inherited['git_blob'] == e['sha'] and inherited['bytes'] == e['size'])
    covered[path] = dict(inherited, scope='inherited_full_semantic_coverage_same_blob_9b849')
check('254 unique inherited sources', len(covered) == 254)

pins = read(OUT / 'SOURCE_FETCH_PINS_V2.json')
notes = read(OUT / 'READ_NOTES_V2.json')
check('pins and notes fixed commit', pins['source_commit'] == notes['source_commit'] == COMMIT)
check('48 unique source paths', len(pins['files']) == len({e['path'] for e in pins['files']}) == len(notes['files']) == 48)
records = []
for pin in sorted(pins['files'], key=lambda x: x['path']):
    path = pin['path']
    check('new coverage distinct: ' + path, path not in covered)
    raw = (OUT / 'source' / path).read_bytes()
    expected = entries[path]
    note = notes['files'][path]
    check('source Git pin: ' + path, blob(raw) == pin['git_blob'] == expected['sha'])
    check('source byte length: ' + path, len(raw) == pin['bytes'] == expected['size'])
    check('source full line count: ' + path, len(raw.splitlines()) == note['lines'])
    check('full-read evidence recorded: ' + path, bool(note['read_chunks']) and bool(note['note']))
    row = {
        'path': path, 'git_blob': blob(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
        'bytes': len(raw), 'lines': len(raw.splitlines()),
        'scope': 'new_entire_file_static_semantics_no_execution',
        'read_ranges': 'entire file', 'read_chunks': note['read_chunks'],
        'finding': note['note'],
    }
    records.append(row)
    covered[path] = row
check('302 unique reviewed paths', len(covered) == 302)
check('20892 new full source lines', sum(x['lines'] for x in records) == 20892)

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
        check('known new Hepta source group: ' + path, group in ['codex-rs/hepta-infer-worker-host', 'codex-rs/hepta-neuron'])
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
check('44 implementation and4 test/support files', new_classes == {'implementation_candidate': 44, 'test_or_test_support_source': 4})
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
    check('remaining class delta: ' + name, remaining_hepta[name] == count - new_classes.get(name, 0))
for name, count in prior['remaining_repository_class_counts'].items():
    check('repository remaining class delta: ' + name, remaining[name] == count - new_classes.get(name, 0))

anchors = []
for name in ['lib.rs', 'config.rs', 'runtime.rs', 'objective_runtime.rs']:
    path = 'codex-rs/hepta-agentd/src/' + name
    raw = (BASE / 'source' / path).read_bytes()
    check('inherited entry anchor pin: ' + path, blob(raw) == entries[path]['sha'])
    anchors.append({'path': path, 'git_blob': blob(raw), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'coverage': 'inherited_full_read_same_blob'})
write('SOURCE_IDENTITIES_V2.json', records)
write('INHERITED_ENTRY_ANCHORS_V2.json', anchors)
write('CURRENT_COVERAGE_V2.json', {
    'schema': 'hepta.9b849.batch06.semantic-coverage.v2',
    'source_commit': COMMIT, 'source_tree': TREE,
    'prior_coverage_git_blob': blob(coverage_raw), 'same_blob_inherited_count': 254,
    'new_full_read_count': len(records), 'new_full_lines': sum(x['lines'] for x in records),
    'new_full_bytes': sum(x['bytes'] for x in records), 'new_class_counts': dict(new_classes),
    'new_full_read_files': records, 'current_reviewed_path_count': len(covered),
    'current_reviewed_files': sorted(covered.values(), key=lambda x: x['path']),
    'remaining_repository_class_counts': dict(remaining),
    'remaining_hepta_class_counts': dict(remaining_hepta),
    'hepta_directory_counts': {k: {a: dict(b) for a, b in v.items()} for k, v in sorted(groups.items())},
    'scope': 'Inherited 254 exact-blob semantic bodies plus48 new entire files. No repo/Rust/scientific code imports, compiler, AST, tests, H or cloud calls. Source presence does not establish module integration or runtime behavior.',
    'repository_code_executed': False, 'tests_executed': False, 'ref_updated': False,
})
write('IDENTITY_CHECKS_V2.json', {'schema': 'hepta.audit.saved-byte-metadata-checks.v1', 'all_passed': all(x['passed'] for x in checks), 'checks': checks})
print(json.dumps({'all_checks_passed': True, 'checks': len(checks), 'new_full_files': len(records), 'new_full_lines': sum(x['lines'] for x in records), 'new_full_bytes': sum(x['bytes'] for x in records), 'inherited': 254, 'total_coverage': len(covered), 'new_class_counts': dict(new_classes), 'remaining_hepta': dict(remaining_hepta)}, ensure_ascii=False))
