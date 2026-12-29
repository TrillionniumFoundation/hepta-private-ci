"""Independent source/metadata inspection only; never imports the candidate.

Reads pinned source text and public metadata, hashes bytes, parses ASTs, and
checks frozen matrix bookkeeping.  Does not evaluate any candidate function,
mathematical predicate, qualification, C0/CE/native/model/target operation.
"""
import ast
import hashlib
import json
from pathlib import Path

WORK = Path('/workspace/scratch/29c21622cfa1')
ROOT = WORK / 'runtime_hia_recursive_domain_profile_v1'
OUT = WORK / 'repo_audit_recursive_domain_profile_peer_v1'
EXPECTED_MF = '825b00a3990931b584ef70508d2078e07924230d9d844c525263db37385627af'
checks = []


def check(name, passed, detail=None):
    checks.append({'name': name, 'passed': bool(passed), 'detail': detail})


def ident(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest()}, raw


mf_id, mf_raw = ident(ROOT / 'SOURCE_MANIFEST.json')
check('fixed_manifest', mf_id['sha256'] == EXPECTED_MF and mf_id['bytes'] == 1690)
mf = json.loads(mf_raw)
packet_id, packet_raw = ident(ROOT / 'SOURCE_PACKET.json')
packet = json.loads(packet_raw)
check('fixed_packet', packet_id['bytes'] == 76930 and
      packet_id['sha256'] == '6bd68217972179478ffa995a4d45bc4ba068316200f005e64455c16cdd6bbec3')
check('packet_manifest_original_bytes', packet['source_manifest'].encode() == mf_raw)
check('packet_exact_member_set', set(packet['files']) == set(mf['files']))
check('manifest_ten_members', len(mf['files']) == 10)
members = []
trees = {}
for name, expected in mf['files'].items():
    path = ROOT / name
    current, raw = ident(path)
    check('identity:' + name,
          {k: current[k] for k in ('bytes', 'sha256')} == expected)
    text = packet['files'][name]
    check('packet_source_original_bytes:' + name, isinstance(text, str) and text.encode() == raw)
    if name.endswith('.py'):
        tree = ast.parse(raw, filename=str(path))
        compile(tree, str(path), 'exec', dont_inherit=True)
        trees[name] = tree
        current['AST_parse_and_compile_without_execution'] = True
    members.append(current)
check('six_python_ASTs', len(trees) == 6)
check('no_prior_actual_directory_observed', not (ROOT / 'actual_v1').exists())

binding = json.loads((ROOT / 'INPUT_BINDING.json').read_bytes())
input_ids = []
for key, descriptor in binding.items():
    if isinstance(descriptor, dict) and set(descriptor) == {'path', 'bytes', 'sha256'}:
        current, _ = ident(Path(descriptor['path']))
        check('public_prior_pin:' + key, current == descriptor)
        input_ids.append(dict(current, role=key))
check('seven_listed_public_prior_pins', len(input_ids) == 7)

static_raw = (ROOT / 'STATIC_PREPARATION.json').read_bytes()
static = json.loads(static_raw)
check('packet_static_original_bytes', packet['static_preparation'].encode() == static_raw)
inheritance = []
for name, row in static['inheritance'].items():
    old_id, old_raw = ident(Path(row['original']['path']))
    new_id, new_raw = ident(ROOT / name)
    check('inheritance:' + name, old_raw == new_raw and old_id == row['original'])
    inheritance.append({'new': new_id, 'old': old_id, 'byte_identical': old_raw == new_raw})

registry = None
for node in trees['source/record_readback.py'].body:
    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'REGISTRY' for t in node.targets):
        registry = ast.literal_eval(node.value)
if registry is None:
    for node in trees['source/record_readback.py'].body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
            try:
                value = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                continue
            if isinstance(value, dict) and set(value) == {'FeeSchedule', 'ActionWords', 'NodeContract'}:
                registry = value
check('reader_registry_found_in_AST', isinstance(registry, dict))
fields = {}
for node in trees['source/domain_profile.py'].body:
    if isinstance(node, ast.ClassDef) and node.name in ('FeeSchedule', 'ActionWords', 'NodeContract'):
        fields[node.name] = sorted(n.target.id for n in node.body
                                  if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name))
check('registry_fields_match_exact_dataclass_AST',
      registry is not None and {k: sorted(v) for k, v in registry.items()} == fields,
      fields)

matrix = json.loads((ROOT / 'QUALIFICATION_MATRIX.json').read_bytes())
groups = matrix['groups']
totals = {key: sum(g[key] for g in groups) for key in ('calls', 'returns', 'exceptions', 'checks')}
check('seven_sequential_groups', [g['id'] for g in groups] == ['R%02d' % i for i in range(1, 8)])
check('declared_matrix_totals', totals == {'calls': 39, 'returns': 33, 'exceptions': 6, 'checks': 50}, totals)
check('API_count_total', sum(matrix['boundary_API_breakdown'].values()) == 39)
check('admission_disposition_total', sum(matrix['admission_result_breakdown'].values()) == 34)
check('typed_record_total', matrix['boundary_counts']['typed_request_return_exception_records'] ==
      totals['calls'] + totals['returns'] + totals['exceptions'] == 78)

reference_names = [
    'root_n7_cpu_port_v1/candidate_v2/frozen_source/vendor_b2/core/modal_finite_objective.py',
    'root_n7_cpu_port_v1/candidate_v2/frozen_source/vendor_b2/core/modal_native_adapter.py',
    'root_n7_cpu_port_v1/candidate_v2/frozen_source/vendor_b2/research/mm4_fees.py',
]
references = [ident(WORK / name)[0] for name in reference_names]
control_ids = [ident(ROOT / name)[0] for name in
               ('HANDOFF_SOURCE_ONLY.json', 'STATIC_PREPARATION.json', 'DELIVERY_INDEX.json')]
result = {
    'schema': 'repo-audit.recursive-domain.static-inspection.v1',
    'scope': 'Source and metadata identity/AST only; no candidate import or numerical qualification',
    'passed': all(row['passed'] for row in checks),
    'checks': checks, 'check_count': len(checks),
    'source_manifest': mf_id, 'source_packet': packet_id,
    'members': members, 'public_prior_inputs_hashed': input_ids,
    'inheritance': inheritance, 'reference_source_identities': references,
    'control_identities': control_ids, 'matrix_declared_totals': totals,
    'candidate_imports': 0, 'candidate_function_calls': 0,
    'new_mathematical_or_scientific_cases': 0,
    'remote_H_Git_Rust_model_target_operations': 0,
}
raw = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
with (OUT / 'STATIC_IDENTITY_REVIEW.json').open('xb') as handle:
    handle.write(raw)
print(json.dumps({'passed': result['passed'], 'checks': len(checks),
                  'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}, sort_keys=True))
raise SystemExit(0 if result['passed'] else 1)
