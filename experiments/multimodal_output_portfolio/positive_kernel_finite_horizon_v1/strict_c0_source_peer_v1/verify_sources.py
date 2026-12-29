"""Independent file/AST audit only. Never import or evaluate candidate modules."""
import ast
import hashlib
import json
import os
from pathlib import Path
import stat

ROOT = Path('/workspace/scratch/29c21622cfa1/ndu_b2_strict_c0_v1')
OUT = Path(__file__).resolve().parent
checks = []
reads = {}


def need(name, condition):
    checks.append({'name': name, 'passed': bool(condition)})


def read(path, role):
    before = path.lstat()
    raw = path.read_bytes()
    after = path.lstat()
    info = {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'role': role, 'regular_not_symlink': stat.S_ISREG(before.st_mode),
            'unchanged_during_read': all(getattr(before, f) == getattr(after, f)
                for f in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))}
    reads[str(path)] = info
    need('regular:' + str(path), info['regular_not_symlink'])
    need('unchanged:' + str(path), info['unchanged_during_read'])
    return raw, {'bytes': len(raw), 'sha256': info['sha256']}


def save(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    path = OUT / name
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise ValueError('Peer file readback mismatch')
    directory = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


handoff_raw, handoff_pin = read(ROOT / 'HANDOFF.json', 'fully_read_handoff')
handoff = json.loads(handoff_raw)
mf_raw, mf_pin = read(ROOT / 'SOURCE_MANIFEST.json', 'fully_read_manifest')
mf = json.loads(mf_raw)
need('manifest_handoff_pin', mf_pin == {k: handoff['source_manifest'][k] for k in ('bytes', 'sha256')})
need('nineteen_members', len(mf['files']) == 19)
before = {}
asts = {}
for name, pin in mf['files'].items():
    raw, actual = read(ROOT / name, 'full_source_or_protocol_read')
    before[name] = actual
    need('manifest_member:' + name, actual == pin)
    if name.endswith('.py'):
        tree = ast.parse(raw, filename=name)
        compile(tree, name, 'exec', dont_inherit=True)
        asts[name] = {'AST': True, 'compile_only': True, 'executed': False,
                      'imports': [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
                          + [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]}
need('fifteen_python_AST_only', len(asts) == 15)
for key in ('counting_scope_addendum', 'static_preparation'):
    item = handoff[key]
    raw, pin = read(Path(item['path']), 'fully_read_supplement')
    need('handoff:' + key, pin == {k: item[k] for k in ('bytes', 'sha256')})

binding = json.loads((ROOT / 'INPUT_BINDING.json').read_bytes())
copies = []
for item in binding['sources']:
    raw, pin = read(Path(item['original_path']), 'original_source_identity_and_exact_copy_comparison')
    frozen = (ROOT / item['frozen_copy']).read_bytes()
    expected = {k: item[k] for k in ('bytes', 'sha256')}
    need('original_source_pin:' + item['frozen_copy'], pin == expected)
    need('original_source_equal:' + item['frozen_copy'], raw == frozen)
    copies.append({'original_path': item['original_path'], 'frozen_copy': item['frozen_copy'],
                   'identity': pin, 'byte_equal': raw == frozen})
raw, result_pin = read(Path(binding['result']['path']), 'B2_original_SHA_only_not_parsed_or_evaluated')
need('B2_input_pin', result_pin == {k: binding['result'][k] for k in ('bytes', 'sha256')})
del raw
need('eleven_inherited_sources', len(copies) == 11)

protocol = json.loads((ROOT / 'PROTOCOL.json').read_bytes())
counts = json.loads((ROOT / 'COUNTING_SCOPE_ADDENDUM.json').read_bytes())
expected_matrix = {'C0_requests': 35, 'C0_returns': 34, 'LSE_breakdown': {
    'equal_context_endpoints': 16, 'mathematical_log_two': 1,
    'row_action_endpoints': 16, 'row_mass': 4}, 'bisections_per_target': 192,
    'child_references_per_record': 2, 'equal_context_references': 8,
    'expected_C0_rejections': 1, 'inverse_targets': 68,
    'models_native_targets_score_Qhat_calls': 0, 'polynomial_evaluations': 13328,
    'row_references': 8, 'saved_record_count': 16, 'strict_exp_point_calls': 34,
    'strict_logsumexp_calls': 37, 'synthetic_groups': 4, 'total_bisection_midpoints': 13056}
need('declared_matrix', protocol['fixed_matrix'] == expected_matrix)
need('count_addendum_bound', counts['source_manifest_unchanged'] == mf_pin['sha256'])
need('nested_entry_counts', counts['fixed_success_counts'] == {
    'direct_C0_exp_point_entries': 34, 'direct_LSE_entries': 37,
    'nested_exp_point_invocations_inside_LSE_by_frozen_source_structure': 134,
    'nested_log_point_invocations_inside_LSE_by_structure': 74,
    'total_exp_point_invocations_including_LSE_by_structure': 168})
request = json.loads((ROOT / 'PENDING_RUN_REQUEST.json').read_bytes())
need('pending_root_sole_execution', request['root_sole_execution'] is True)
need('limits_55_40_45_512', request['limits']['child_wall_seconds'] == 55
     and request['limits']['CPU_soft_hard_seconds'] == [40, 45]
     and request['limits']['AS_bytes'] == 536870912
     and request['limits']['outer_archive_and_full_readback_outside_child_wall'] is True)
after = {name: {'bytes': len((ROOT / name).read_bytes()),
                'sha256': hashlib.sha256((ROOT / name).read_bytes()).hexdigest()}
         for name in mf['files']}
need('all_manifest_sources_unchanged', before == after)
save('READ_LIST.json', {'schema': 'ndu.strict-c0.independent-read-list.v1',
    'source_root': str(ROOT), 'handoff': handoff_pin, 'manifest': mf_pin,
    'files': list(reads.values()), 'scope': 'Full 19-member source/protocol reading; original B2 RESULT hashed only.'})
save('CHECKS.json', {'schema': 'ndu.strict-c0.static-peer-checks.v1',
    'passed': all(x['passed'] for x in checks), 'checks': checks,
    'check_count': len(checks), 'AST_only': asts, 'inherited_exact_copies': copies,
    'source_before': before, 'source_after': after,
    'no_candidate_imports_or_functions': True, 'candidate_numeric_cases': 0,
    'B2_original_parsed': False, 'new_H_Git_Rust_CI_model_native_target_calls': 0,
    'checks_are_metadata_and_AST_not_scientific_experiments': True})
print(json.dumps({'passed': all(x['passed'] for x in checks), 'metadata_checks': len(checks),
                  'source_members': len(mf['files']), 'AST_only': len(asts),
                  'inherited_exact_copies': len(copies), 'candidate_calls': 0}))
