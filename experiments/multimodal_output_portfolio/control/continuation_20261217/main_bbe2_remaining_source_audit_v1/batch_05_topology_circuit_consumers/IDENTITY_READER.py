"""Pure saved-source identity and coverage audit; never imports repository code."""
import collections
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/scratch/722d298732ac/.audit_tmp/main_bbe2_remaining_source_audit_v1')
OUT = BASE / 'batch_05_topology_circuit_consumers'
OLD = Path('/workspace/scratch/722d298732ac/.audit_tmp/ndu_main_bbe2_static_audit_v1/final/COVERAGE.json')
tree = json.loads((BASE / 'FULL_TREE.json').read_text())
inventory = json.loads((BASE / 'INVENTORY.json').read_text())
old = json.loads(OLD.read_text())
first = json.loads((BASE / 'batch_01_neuron_implementation/SOURCE_MANIFEST.json').read_text())
second = json.loads((BASE / 'batch_02_plasticity_owner_worker/SOURCE_MANIFEST.json').read_text())
third = json.loads((BASE / 'batch_03_native_provider_terminal_learning/SOURCE_MANIFEST.json').read_text())
fourth = json.loads((BASE / 'batch_04_composition_canonical_ci/SOURCE_MANIFEST.json').read_text())
ledger = json.loads((OUT / 'READ_LEDGER.json').read_text())
entries = {row['path']: row for row in tree['entries']}
inherited = {row['path'] for row in old['files']} | {row['path'] for row in first['new_full_files']} | {row['path'] for row in second['new_full_files']} | {row['path'] for row in third['new_full_files']} | {row['path'] for row in fourth['new_full_files']}
checks = []

def check(label, condition):
    checks.append({'label': label, 'passed': bool(condition)})
    if not condition:
        raise ValueError(label)

check('fixed_commit', tree['commit'] == ledger['fixed_commit'] == old['source_commit'] == first['source_commit'] == second['source_commit'] == third['source_commit'] == fourth['source_commit'])
check('fixed_tree', tree['root_tree'] == ledger['fixed_tree'] == old['source_tree'] == first['source_tree'] == second['source_tree'] == third['source_tree'] == fourth['source_tree'])
check('inherited_208', len(inherited) == 208)
check('ledger_unique', len({row['path'] for row in ledger['files']}) == len(ledger['files']))
new = []
for row in ledger['files']:
    path = row['path']
    raw = (BASE / 'source' / path).read_bytes()
    entry = entries[path]
    blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    check('new_read:' + path, path not in inherited)
    check('bytes:' + path, len(raw) == row['bytes'] == entry['size'])
    check('git_identity:' + path, blob == row['git_blob'] == entry['sha'])
    check('full_line_range:' + path, len(raw.decode('utf-8').splitlines()) == row['lines'])
    check('explicit_semantic_scope:' + path, row['read_ranges'] == 'entire file' and bool(row['note']) and row['executed'] is False)
    new.append(dict(row, sha256=hashlib.sha256(raw).hexdigest()))
check('new_22', len(new) == 22)
check('new_12280_lines', sum(row['lines'] for row in new) == 12280)
check('new_470176_bytes', sum(row['bytes'] for row in new) == 470176)
read_paths = inherited | {row['path'] for row in new}
check('cumulative230', len(read_paths) == 230)
priority = {'hepta-ndu','hepta-neuron','hepta-agentd','hepta-intelligence','hepta-infer-core',
            'hepta-infer-worker-host','hepta-inferd','hepta-plasticity','hepta-bellman-operator',
            'hepta-learning-artifacts','hepta-learning-ledger','hepta-context-compiler',
            'hepta-intuition','hepta-compiled-use','hepta-operator-acceptance','hepta-shadow-qualification'}
remaining = collections.Counter()
hepta_remaining = collections.Counter()
priority_remaining = collections.Counter()
directory_remaining = collections.defaultdict(collections.Counter)
for row in inventory['files']:
    if row['path'] in read_paths:
        continue
    kind = row['inventory_class']
    group = row['directory_group']
    remaining[kind] += 1
    if group.startswith('codex-rs/hepta-'):
        hepta_remaining[kind] += 1
        directory_remaining[group][kind] += 1
    if group.split('/')[-1] in priority:
        priority_remaining[kind] += 1
neuron_unread = directory_remaining['codex-rs/hepta-neuron']
check('neuron_impl_stays50_of50', neuron_unread.get('implementation_candidate', 0) == 0)
check('neuron51_test_support_unread', neuron_unread.get('test_or_test_support_source', 0) == 51)
check('neuron4_examples_unread', neuron_unread.get('example_source', 0) == 4)
manifest = {
    'schema': 'hepta.bbe2.topology-circuit-consumers-full-read.v1',
    'source_commit': ledger['fixed_commit'], 'source_tree': ledger['fixed_tree'],
    'inherited_94_coverage_blob': '61bc04ed6c1e6cde25ba8a00258bbd526156215c',
    'inherited_batch01_manifest_blob': '9feee46818f955c52448b19474df3ee152663b6f',
    'inherited_batch02_manifest_blob': '7a691f0e1a37a2a72c5d574ae198a94df017828d',
    'inherited_batch03_manifest_blob': '3f9ae976991de38cef6cfc534cb9084c6948ba69',
    'inherited_batch04_manifest_blob': '10148e5163a6a48afb540a13bdc1c0ca30508f6d',
    'initial_inventory_delivery': '6d00add70beef7a0e2258eb89669409d20d9a34e',
    'new_full_files': new, 'new_full_count': len(new),
    'new_inventory_class_counts': dict(collections.Counter(row['inventory_class'] for row in inventory['files'] if row['path'] in {item['path'] for item in new})),
    'new_full_lines': sum(row['lines'] for row in new),
    'new_full_bytes': sum(row['bytes'] for row in new),
    'combined_full_file_count': len(read_paths),
    'remaining_repository_class_counts': dict(remaining),
    'remaining_hepta_class_counts': dict(hepta_remaining),
    'remaining_priority16_class_counts': dict(priority_remaining),
    'remaining_hepta_directory_counts': {key: dict(value) for key, value in sorted(directory_remaining.items())},
    'execution': dict(ledger['execution'], this_metadata_reader=True),
    'scope': 'Full text and static semantics of 22 new paths; migration SQL and three qualification callers are separately classified. A path classification is not compilation inclusion or production use. Referenced separate tests/support remain unread. Metadata inventory, source reading and functional validation are not equated.'
}
(OUT / 'SOURCE_MANIFEST.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
(OUT / 'IDENTITY_CHECKS.json').write_text(json.dumps({'schema':'hepta.bbe2.topology-circuit-consumers-identity-checks.v1',
    'checks': checks, 'count':len(checks), 'passed':all(row['passed'] for row in checks),
    'scope':'Only source bytes, coverage arithmetic and declared read ledger; no repository execution.'}, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'new_files':len(new),'new_lines':manifest['new_full_lines'],'new_bytes':manifest['new_full_bytes'],
    'combined_full':len(read_paths),'checks':len(checks),'hepta_remaining':dict(hepta_remaining),
    'priority_remaining':dict(priority_remaining),'repository_remaining':dict(remaining)}, ensure_ascii=False))
