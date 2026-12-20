"""Pure metadata/coverage inventory; never imports or executes repository source."""
import collections
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/scratch/722d298732ac/.audit_tmp/main_bbe2_remaining_source_audit_v1')
OLD = Path('/workspace/scratch/722d298732ac/.audit_tmp/ndu_main_bbe2_static_audit_v1/final/COVERAGE.json')
tree = json.loads((BASE / 'FULL_TREE.json').read_text())
coverage = json.loads(OLD.read_text())
read = {(x['path'], x['blob']): x for x in coverage['files']}
entries = tree['entries']
by_path = {x['path']: x for x in entries}
assert len(by_path) == len(entries)
assert tree['complete'] and len(tree['top_level_recursive_trees']) == 23
assert all(not x['truncated'] for x in tree['top_level_recursive_trees'])
tree_checks = []
for parent in [''] + [x['path'] for x in entries if x['type'] == 'tree']:
    prefix = parent + '/' if parent else ''
    children = [x for x in entries if x['path'].startswith(prefix)
                and '/' not in x['path'][len(prefix):]]
    children.sort(key=lambda x: (x['path'][len(prefix):] + ('/' if x['type'] == 'tree' else '')).encode())
    raw = b''.join((('40000' if x['type'] == 'tree' else x['mode']) + ' ' + x['path'][len(prefix):]).encode()
                   + b'\0' + bytes.fromhex(x['sha']) for x in children)
    actual = hashlib.sha1(b'tree ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    expected = tree['root_tree'] if not parent else by_path[parent]['sha']
    assert actual == expected, (parent, actual, expected)
    tree_checks.append({'path': parent or '/', 'sha': expected, 'direct_entries': len(children)})
for item in coverage['files']:
    current = by_path[item['path']]
    assert current['type'] == 'blob' and current['sha'] == item['blob'] and current['size'] == item['bytes']

code_extensions = {'.rs', '.py', '.sh', '.bash', '.js', '.mjs', '.cjs', '.ts', '.tsx', '.jsx',
                   '.c', '.cc', '.cpp', '.h', '.hpp', '.go', '.rb', '.ps1', '.bat'}
data_dirs = {'fixtures', 'fixture', 'snapshots', 'testdata', 'data', 'results', 'result', 'evidence',
             'artifacts', 'originals', 'source_originals', 'target', 'dist', 'node_modules'}
archive_dirs = {'reference', 'development_source', 'source_v1', 'source_v2', 'source_v3',
                'development01', 'development02', 'development03'}

def classification(path):
    p = Path(path)
    parts = p.parts
    stem = p.stem
    if any(x in {'vendor', 'third_party', 'external'} for x in parts):
        return 'external_or_vendor'
    if any(x in {'generated', 'gen'} for x in parts) or '.generated.' in p.name:
        return 'path_marked_generated'
    if any(x in data_dirs for x in parts):
        return 'data_fixture_or_saved_output'
    if any(x in archive_dirs for x in parts) or p.name.startswith('executed_'):
        return 'archived_source_copy_or_reference'
    if path.startswith('.github/workflows/') and p.suffix in {'.yml', '.yaml'}:
        return 'workflow'
    if p.suffix in code_extensions:
        if (any(x in {'test', 'tests', 'benches', 'ui'} for x in parts)
            or stem in {'test', 'tests'} or stem.startswith('test_') or stem.endswith('_tests')
            or stem.endswith('_test') or '.test.' in p.name or '_test_support' in stem):
            return 'test_or_test_support_source'
        if 'examples' in parts:
            return 'example_source'
        if path.startswith(('qualification/', 'qa/')):
            return 'qualification_source'
        return 'implementation_candidate'
    if p.suffix in {'.bzl', '.bazel', '.toml', '.yaml', '.yml', '.nix', '.proto'} or p.name in {'justfile', 'BUILD', 'Dockerfile'}:
        return 'build_configuration_or_interface_definition'
    if p.suffix in {'.md', '.txt', '.rst', '.adoc'} or p.name in {'LICENSE', 'NOTICE'}:
        return 'documentation_or_license'
    return 'other_data_or_unclassified'

def group(path):
    parts = Path(path).parts
    if len(parts) >= 2 and parts[0] == 'codex-rs':
        return '/'.join(parts[:2])
    if len(parts) >= 2 and parts[0] in {'tools', 'apps', 'research', 'experiments'}:
        return '/'.join(parts[:2])
    return parts[0] if len(parts) > 1 else '(repository root)'

files = []
for e in entries:
    if e['type'] != 'blob':
        continue
    key = (e['path'], e['sha'])
    old = read.get(key)
    files.append({'path': e['path'], 'blob': e['sha'], 'bytes': e['size'], 'mode': e['mode'],
                  'directory_group': group(e['path']), 'inventory_class': classification(e['path']),
                  'semantic_status': 'full_read_in_frozen_94' if old else 'metadata_only_in_this_ledger',
                  'reader': old['read']['reader'] if old else None})
groups = {}
for f in files:
    g = groups.setdefault(f['directory_group'], {'all_files': 0, 'classes': {}, 'full_read': 0, 'metadata_only': 0})
    g['all_files'] += 1
    state = 'full_read' if f['reader'] else 'metadata_only'
    g[state] += 1
    c = g['classes'].setdefault(f['inventory_class'], {'all': 0, 'full_read': 0, 'metadata_only': 0, 'bytes': 0})
    c['all'] += 1
    c[state] += 1
    c['bytes'] += f['bytes']
counts = collections.Counter(x['inventory_class'] for x in files)
hepta = [f for f in files if f['directory_group'].startswith('codex-rs/hepta-')]
hepta_counts = collections.Counter((f['inventory_class'], f['semantic_status']) for f in hepta)
report = {'schema': 'hepta.main-bbe2.remaining-source-inventory.v1', 'repository': tree['repository'],
          'commit': tree['commit'], 'tree': tree['root_tree'],
          'counts': {'all_tree_entries': len(entries), 'all_files': len(files), 'all_directories': len(tree_checks)-1,
                     'gitlink_entries': sum(x['type'] == 'commit' for x in entries),
                     'previous_full_read_files': len(read), 'metadata_only_files_in_this_ledger': len(files)-len(read),
                     'classifications': dict(sorted(counts.items())),
                     'hepta_crates': len({f['directory_group'] for f in hepta}), 'hepta_files': len(hepta)},
          'hepta_class_counts': [{'class': k[0], 'status': k[1], 'count': v} for k, v in sorted(hepta_counts.items())],
          'classification_scope': ['Path-based conservative inventory, not a claim of source authorship or semantic correctness.',
                                   'Archived source copies, explicit fixtures/results, generated-labelled paths and vendor are separate.',
                                   'Inline tests may occur inside implementation candidates; filename counts are not function counts.',
                                   'metadata_only_in_this_ledger means not claimed by the frozen 94-file ledger; another agent may hold separate evidence.',
                                   'No HIA-named path exists in this exact tree; this is not a claim that no implementation contains HIA integration.'],
          'groups': dict(sorted(groups.items())), 'files': files,
          'source_or_tests_executed': False, 'models_executed': False, 'ref_updated': False}
checks = {'schema': 'hepta.fixed-tree.pure-metadata-checks.v1', 'tree_rehash_checks': tree_checks,
          'tree_rehash_count': len(tree_checks), 'previous_identity_checks': len(read),
          'tree_truncated': False, 'duplicate_paths': 0, 'all_passed': True,
          'scope': 'Tree SHA1 serialization and original coverage tuple identities; no repository code was run.'}
for name, data in [('INVENTORY.json', report), ('METADATA_CHECKS.json', checks)]:
    (BASE / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'counts': report['counts'], 'hepta_class_counts': report['hepta_class_counts'],
                  'tree_rehashes': len(tree_checks),
                  'hepta_groups': {k: v for k, v in groups.items() if k.startswith('codex-rs/hepta-')}}, ensure_ascii=False))
