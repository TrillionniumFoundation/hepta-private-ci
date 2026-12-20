"""Pure identity/coverage ledger check. Does not import or execute repository code."""
import collections
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/scratch/722d298732ac/.audit_tmp/main_bbe2_remaining_source_audit_v1')
OLD = Path('/workspace/scratch/722d298732ac/.audit_tmp/ndu_main_bbe2_static_audit_v1/final/COVERAGE.json')
OUT = BASE / 'batch_01_neuron_implementation'
OUT.mkdir(exist_ok=True)
tree = json.loads((BASE / 'FULL_TREE.json').read_text())
inventory = json.loads((BASE / 'INVENTORY.json').read_text())
old = json.loads(OLD.read_text())
progress = json.loads((BASE / 'SEMANTIC_PROGRESS.json').read_text())
entries = {r['path']: r for r in tree['entries']}
before = {r['path']: r for r in old['files']}
checks = []
def check(label, condition):
    checks.append({'label': label, 'passed': bool(condition)})
    if not condition:
        raise ValueError(label)
check('fixed_commit', tree['commit'] == progress['commit'] == old['source_commit'])
check('fixed_tree', tree['root_tree'] == progress['root_tree'] == old['source_tree'])
check('initial_full_94', len(before) == 94)
new = []
for r in progress['files']:
    p = r['path']
    check('not_inherited_twice:' + p, p not in before)
    raw = (BASE / 'source' / p).read_bytes()
    blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    e = entries[p]
    check('size:' + p, len(raw) == r['bytes'] == e['size'])
    check('blob:' + p, blob == r['blob'] == e['sha'])
    text = raw.decode('utf-8')
    lines = len(text.splitlines())
    check('lines:' + p, lines == r['lines'])
    new.append(dict(r, sha256=hashlib.sha256(raw).hexdigest()))
read_paths = set(before) | {r['path'] for r in new}
neuron_impl = [r for r in inventory['files']
               if r['directory_group'] == 'codex-rs/hepta-neuron'
               and r['inventory_class'] == 'implementation_candidate']
check('new37', len(new) == 37)
check('new12622lines', sum(r['lines'] for r in new) == 12622)
check('neuron50', len(neuron_impl) == 50)
check('neuron_all50_covered', all(r['path'] in read_paths for r in neuron_impl))
remaining = collections.Counter()
hepta_remaining = collections.Counter()
priority = {'hepta-ndu','hepta-neuron','hepta-agentd','hepta-intelligence','hepta-infer-core',
            'hepta-infer-worker-host','hepta-inferd','hepta-plasticity','hepta-bellman-operator',
            'hepta-learning-artifacts','hepta-learning-ledger','hepta-context-compiler',
            'hepta-intuition','hepta-compiled-use','hepta-operator-acceptance','hepta-shadow-qualification'}
priority_remaining = collections.Counter()
for r in inventory['files']:
    if r['path'] in read_paths:
        continue
    kind = r['inventory_class']
    remaining[kind] += 1
    if r['directory_group'].startswith('codex-rs/hepta-'):
        hepta_remaining[kind] += 1
    if r['directory_group'].split('/')[-1] in priority:
        priority_remaining[kind] += 1
manifest = {
    'schema': 'hepta.bbe2.neuron-implementation-full-read.v1',
    'source_commit': progress['commit'], 'source_tree': progress['root_tree'],
    'inherited_94_coverage_blob': '61bc04ed6c1e6cde25ba8a00258bbd526156215c',
    'initial_inventory_delivery': '6d00add70beef7a0e2258eb89669409d20d9a34e',
    'new_full_files': new, 'new_full_count': len(new),
    'new_full_lines': sum(r['lines'] for r in new), 'new_full_bytes': sum(r['bytes'] for r in new),
    'inherited_neuron_implementation': [before[r['path']] for r in neuron_impl if r['path'] in before],
    'neuron_implementation_total': len(neuron_impl), 'combined_full_file_count': len(read_paths),
    'remaining_repository_class_counts': dict(remaining),
    'remaining_hepta_class_counts': dict(hepta_remaining),
    'remaining_priority16_class_counts': dict(priority_remaining),
    'semantic_scope': 'Exact fixed-source full reads only; inventory, examples, tests, caller searches and dynamic activation are separately scoped.',
    'execution': {'rust_or_repository_code': False, 'tests': False, 'ast': False, 'models': False,
                  'solvers': False, 'h': False, 'hia': False, 'refs': False,
                  'this_metadata_reader': True}
}
(OUT / 'SOURCE_MANIFEST.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
(OUT / 'IDENTITY_CHECKS.json').write_text(json.dumps({'schema':'hepta.bbe2.neuron-identity-checks.v1',
    'checks': checks, 'passed': all(r['passed'] for r in checks),
    'count':len(checks), 'scope':'Identity and coverage only; not implementation tests.'},
    ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'new_files': len(new), 'new_lines': manifest['new_full_lines'],
 'new_bytes':manifest['new_full_bytes'], 'neuron_impl_total':len(neuron_impl),
 'combined_full':len(read_paths), 'checks':len(checks),
 'remaining_hepta':dict(hepta_remaining), 'remaining_priority16':dict(priority_remaining)},
 ensure_ascii=False))
