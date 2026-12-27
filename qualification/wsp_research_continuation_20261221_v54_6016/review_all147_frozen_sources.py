"""Metadata-only root review: bytes, AST, archive members; never target imports."""
import ast
import hashlib
import io
import json
import zipfile
from pathlib import Path

BASE = Path('/tmp/wsp601614-shared147-real-input-source-20261221-v1')
DEST = Path('/tmp/wsp601614-root-v51-recovery-20261221/continuation_v54')

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def read_json(name):
    return json.loads((BASE / name).read_bytes())

ready = read_json('READY_FOR_ROOT_REVIEW.json')
protocol = read_json('PROTOCOL_FROZEN.json')
config = read_json('BOOTSTRAP_CONFIG.json')
mirror = read_json('LOCAL_BYTE_MIRROR.json')['files']
checked = []
for name, spec in ready['review_files'].items():
    raw = Path(spec['path']).read_bytes()
    assert pin(raw) == {k: spec[k] for k in ('bytes', 'sha256')}, name
    checked.append({'role': 'review/' + name, **pin(raw)})
for name, spec in mirror.items():
    raw = Path(spec['local_path']).read_bytes()
    assert pin(raw) == {k: spec[k] for k in ('bytes', 'sha256')}, name
    checked.append({'role': name, **pin(raw)})

archive_rows = []
for name, members in config['members'].items():
    raw = (BASE / name).read_bytes()
    assert pin(raw) == config['private_files'][name], name
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        assert len(names) == len(set(names)) == len(members)
        assert set(names) == set(members)
        for member, spec in members.items():
            body = z.read(member)
            assert pin(body) == {k: spec[k] for k in ('bytes', 'sha256')}
        archive_rows.append({'path': name, **pin(raw), 'members': len(names),
                             'uncompressed_bytes': sum(v['bytes'] for v in members.values())})
    assert all('after_only' not in n and 'saved_reference_reader' not in n and
               'compare_after_complete' not in n for n in names)

template = ast.parse((BASE / 'cloud_source_template.py').read_text())
bound = ast.parse((BASE / 'cloud_source.py').read_text())
def separate_config(tree):
    keep, values = [], []
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and \
           isinstance(node.targets[0], ast.Name) and node.targets[0].id == 'CONFIG':
            values.append(ast.literal_eval(node.value))
        else:
            keep.append(node)
    assert len(values) == 1
    return ast.dump(ast.Module(body=keep, type_ignores=[]), include_attributes=False), values[0]
template_body, template_config = separate_config(template)
bound_body, bound_config = separate_config(bound)
assert template_config == {'UNBOUND': True} and bound_config == config
assert template_body == bound_body
canonical = (json.dumps({k: v for k, v in config.items() if k != 'source_contract_sha256'},
             sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False) + '\n').encode()
assert hashlib.sha256(canonical).hexdigest() == config['source_contract_sha256']
assert pin((BASE / 'scientific_entry.py').read_bytes()) == config['entry_pin']
assert pin((BASE / 'PROTOCOL_FROZEN.json').read_bytes()) == config['protocol_pin']

by_remote = {v['remote_path']: v for v in mirror.values()}
protocol_checks = []
for group in ('sources', 'control_sources', 'inputs', 'references', 'qualified_original_math_sources'):
    for name, spec in protocol[group].items():
        actual = by_remote[spec['path']]
        assert all(actual[k] == spec[k] for k in ('bytes', 'sha256'))
        protocol_checks.append(group + '/' + name)
assert len(protocol['inputs']) == 59 and len(protocol['sources']) == 18
assert len(protocol['references']) == 9
assert protocol['case']['common_parent_sha256'] == '563ac58c18ffc34e9f5914ec3ad02fa324622e734f8fb55efc266d69ed748a86'
assert protocol['case']['states'] == 319
assert protocol['case']['families'] == 147
assert protocol['case']['geometric_empty'] == 52 and protocol['case']['geometric_nonempty'] == 95
unchanged = []
for name in ('f32_direct_projection.py', 'exact_rounding.py', 'exact_words.py',
             'software_backend.py', 'shared147_inverse.py'):
    assert protocol['sources'][name]['sha256'] == protocol['qualified_original_math_sources'][name]['sha256']
    unchanged.append(name)

report = {
 'schema': 'hepta.root.all147.frozen-byte-and-static-review.v1',
 'scientific_key': protocol['scientific_key'],
 'ready': pin((BASE / 'READY_FOR_ROOT_REVIEW.json').read_bytes()),
 'protocol': pin((BASE / 'PROTOCOL_FROZEN.json').read_bytes()),
 'source': pin((BASE / 'cloud_source.py').read_bytes()),
 'checks': checked, 'protocol_bound_files': protocol_checks,
 'archives': archive_rows, 'unchanged_qualified_math': unchanged,
 'cloud_body_ast_exactly_template_except_literal_CONFIG': True,
 'source_contract_canonical_hash_matches': True,
 'old_Q56_reference_absent_from_scientific_archives': True,
 'metadata_only': True, 'new_target_imports': 0, 'new_scientific_evaluations': 0,
 'planned_coordinate_families': 147, 'planned_nonempty_domains': 95,
 'planned_geometric_empty_domains_retained': 52,
 'actual_cloud_plan_or_execute_performed_by_review': False,
 'fresh_actual_normal_plan_and_registered_route_still_required_before_execution': True,
 'static_review_does_not_establish_runtime_completion': True,
 'no_production_or_Pocket4_mutation': True,
}
out = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
path = DEST / 'ROOT_ALL147_FROZEN_SOURCE_BYTE_REVIEW.json'
with path.open('xb') as handle:
    handle.write(out)
print(json.dumps({'path': str(path), **pin(out), 'files_checked': len(checked),
                  'protocol_files_bound': len(protocol_checks), 'archives': archive_rows,
                  'new_scientific_evaluations': 0}, ensure_ascii=False))
