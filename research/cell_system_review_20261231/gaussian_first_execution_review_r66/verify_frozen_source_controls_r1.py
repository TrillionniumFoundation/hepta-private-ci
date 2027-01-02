"""Read source/data identities and AST only; enter no candidate or control runner."""
from pathlib import Path
import ast
import hashlib
import json

OUT = Path(__file__).resolve().parent
N = Path('/tmp/hepta-a77714-prior-native78-control-r0')
G = Path('/tmp/hepta-a77714-gaussian-migration48-control-draft-r0/frozen')

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def functions(path):
    return {n.name: ast.dump(n, include_attributes=False)
            for n in ast.parse(path.read_bytes()).body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}

index = json.loads((N / 'DELIVERY_INDEX_R3.json').read_bytes())
for row in index['files']:
    raw = (N / row['label']).read_bytes()
    assert pin(raw) == {k: row[k] for k in ('bytes', 'sha256')}
    assert hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == row['git_blob']
manifest = json.loads((N / 'capsule/CONTROL_MANIFEST_R1.json').read_bytes())
names = {p.relative_to(N / 'capsule').as_posix() for p in (N / 'capsule').rglob('*') if p.is_file()}
assert len(names) == 51 and names == set(manifest['files']) | {'CONTROL_MANIFEST_R1.json'}
for name, expected in manifest['files'].items():
    assert pin((N / 'capsule' / name).read_bytes()) == expected
old_manifest = json.loads((N / 'before/CONTROL_MANIFEST_R1.json').read_bytes())
old_names = set(old_manifest['files']) | {'CONTROL_MANIFEST_R1.json'}
unchanged = [n for n in old_names if (N / 'before' / n).read_bytes() == (N / 'capsule' / n).read_bytes()]
assert len(unchanged) == 39
assert all(n in unchanged for n in old_names if n.startswith('prototype/'))
for n in ('ci/held_service.py', 'ci/launch_actions.py', 'source/native_stage.py',
          'source/compile_stage.py', 'source/case_io.py', 'source/call_layout.py',
          'source/native_common.py', 'source/stage_runtime.py', 'source/probe_environment.py'):
    assert n in unchanged
held = functions(N / 'capsule/ci/held_service.py')
launch = functions(N / 'capsule/ci/launch_actions.py')
assert held == functions(N / 'before/ci/held_service.py')
assert launch == functions(N / 'before/ci/launch_actions.py')
protocol = json.loads((N / 'capsule/NATIVE78_PROTOCOL_R3.json').read_bytes())
assert protocol['counts'] == {'ABI':12, 'ABI_refusals':12, 'Core_refusals':38,
    'adjacency':2, 'repeat':13, 'standard':51, 'success':28, 'total':78}
transport = json.loads((N / 'capsule/inputs/ACCEPTED_REFERENCE_ARTIFACT_FILES_R0.json').read_bytes())
assert len(transport['files']) == 406 and sum(r['bytes'] for r in transport['files'].values()) == 15401880
assert transport['reference_archive'] == protocol['accepted_reference_archive']
native_result = {'source_files': 51, 'delivery_payloads': len(index['files']),
    'byte_identical_original_files': len(unchanged), 'held_functions_unchanged': len(held),
    'launch_functions_unchanged': len(launch), 'original_transport_members': 406,
    'original_transport_expanded_bytes': 15401880, 'native_call_plan': protocol['counts'],
    'source_manifest': pin((N / 'capsule/CONTROL_MANIFEST_R1.json').read_bytes())}

original = json.loads(Path('/tmp/hepta-a77714-r30/ORIGINAL48_SOURCE_CAPSULE_R0.json').read_bytes())
candidate = json.loads((G / 'SOURCE_CAPSULE.json').read_bytes())
plan = json.loads((G / 'PROTOCOL.json').read_bytes())
for key, count in (('files', 48), ('before_files', 26)):
    a = {r['path']: r for r in original[key]}
    b = {r['path']: r for r in candidate[key]}
    assert len(a) == len(b) == count and set(a) == set(b)
    for path in a:
        assert a[path]['content'] == b[path]['content']
        raw = b[path]['content'].encode()
        assert pin(raw) == {k:b[path][k] for k in ('bytes','sha256')}
        assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == b[path]['git_blob']
paths = set(plan['allowed_overlay_paths'])
mutable = set(plan['source_mutations']['allowed'])
immutable = set(plan['immutable_context_paths'])
assert len(paths)==48 and len(mutable)==37 and len(immutable)==11
assert mutable.isdisjoint(immutable) and mutable | immutable == paths
before = {r['path']:r['content'] for r in candidate['before_files']}
after = {r['path']:r['content'] for r in candidate['files']}
assert all(before[p] == after[p] for p in immutable)
assert len(paths - set(before)) == 22
tests = plan['required_tests']
assert len(tests) == len({(r['binary_id'],r['name']) for r in tests}) == 52
expected = ' | '.join('test(='+r['name']+')' for r in tests)
for key in ('list_selected','selected_tests'):
    argv = plan['commands'][key]['argv']
    assert argv[argv.index('-E')+1] == expected
assert len(plan['commands']) == 13 and plan['required_selected_count'] == 52
assert plan['source_capsule_sha256'] == pin((G / 'SOURCE_CAPSULE.json').read_bytes())['sha256']
base = Path('/tmp/hepta-a77714-r30/featureless_control_original')
same = {}
for name in ('qualify_ci.py','source_guard.py'):
    old = functions(base/('qualify.py' if name == 'qualify_ci.py' else name))
    new = functions(G/name)
    same[name] = sorted(k for k in old.keys() & new.keys() if old[k] == new[k])
assert len(same['qualify_ci.py']) == 28 and len(same['source_guard.py']) == 11
lineage_result = {'candidate_sources_exact_to_reviewed_capsule':48,
    'full_parent_bytes_exact_to_reviewed_capsule':26, 'mutable_paths':37,
    'immutable_context_paths':11, 'new_paths':22, 'exact_test_ids':52,
    'commands':13, 'unchanged_AST_functions':same,
    'source_capsule':pin((G/'SOURCE_CAPSULE.json').read_bytes()),
    'protocol':pin((G/'PROTOCOL.json').read_bytes())}
result = {'schema':'hepta.cell.root-frozen-control-source-review.r0',
    'status':'passed_source_data_AST_only', 'native78':native_result,
    'migration48':lineage_result, 'candidate_imports':0, 'compiler_calls':0,
    'Rust_tests':0, 'native_calls':0, 'scientific_reference_evaluations':0,
    'dispatches':0}
(OUT/'ROOT_FROZEN_CONTROLS_STATIC_R1.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result,sort_keys=True))
