"""Authoring metadata and AST only; never import/evaluate candidate code."""
import ast
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent
OLD = WORK / 'ndu_b2_strict_c0_v1'
DOMAIN = WORK / 'root_b2_recursive_domain_extension_v2'
B2 = WORK / 'hepta-private-ci/experiments/multimodal_output_portfolio/four_modal_training_20261227/recovery_actual_v2r2/RESULT.original.json'


def pin(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def raw_save(path, raw):
    with path.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    assert path.read_bytes() == raw


def save(name, value):
    raw_save(ROOT / name, (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode())


inherit = {}
for name, expected in (
    ('audit_io.py', '561a122a2a36fe2704b2d0e8c508ef50b5dff211409667380ba3f9fdca8cc875'),
    ('run_once.py', 'f29cba2168f04eac8e7f179490033cc14938002b6f20da7ef13a5c4b15797826')):
    original = OLD / 'source' / name
    info = pin(original)
    assert info['sha256'] == expected
    raw_save(ROOT / 'source' / name, original.read_bytes())
    inherit['source/' + name] = {'original': info, 'new': pin(ROOT / 'source' / name), 'byte_identical': True}

assert pin(B2)['bytes'] == 1311551 and pin(B2)['sha256'] == '1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a'
binding = {'schema': 'ndu.b2.recursive-domain.qualification-inputs.v1',
    'B2_result': pin(B2), 'cost_v2_result': pin(DOMAIN / 'actual_v1/RESULT.json'),
    'cost_v2_status': pin(DOMAIN / 'actual_v1/STATUS.json'),
    'cost_v2_process': pin(DOMAIN / 'run_control_v1/PROCESS.json'),
    'cost_v2_theory': pin(DOMAIN / 'THEORY_ZH.md'),
    'cost_v2_source_manifest': pin(DOMAIN / 'SOURCE_MANIFEST.json'),
    'cost_v2_checker_source': pin(DOMAIN / 'source/check_fixed_cost_domain.py'),
    'fixed_result_scope': 'Two saved physical rows in baseline/shared; no new state, target or scoring',
    'source_only_preparation': True, 'root_sole_execution': True}
save('INPUT_BINDING.json', binding)

matrix = {
    'schema': 'ndu.b2.recursive-domain.fixed-qualification-matrix.v1',
    'fixed_fixture': {
        'modalities': [0, 1, 2, 3], 'weights': ['3fe0000000000000'] * 2,
        'increments': ['bff0000000000000', '3ff0000000000000'],
        'children': ['3fd0000000000000', '3fe8000000000000'],
        'rho_kappa_A': ['3fb8000000000000', '3fa0000000000000', '3fc8000000000000'],
        'log_policy': ['0000000000000000'] * 5,
        'Stop_gross_range': ['0/1', '1/1'], 'all_eight_terminal_gross_ranges': ['0/1', '1/1'],
        'fee_input_visible_counts': [0, 26357, 26358],
        'fees': 'Exact frozen original_fees; all complete constructed request/return objects retained',
        'boundary_child_word': 'bfd999999999999a',
        'interpretations': ['nominal-rational-minus-two-fifths', 'exact-real-of-binary64-bfd999999999999a']},
    'groups': [
        {'id': 'R01', 'calls': 6, 'returns': 6, 'exceptions': 0, 'checks': 12,
         'meaning': 'Full [0,1] gross ranges, two explicit boxes, original boundary-word decoder, nominal rejects boundary child while word-real accepts; raw/IEEE null allowances'},
        {'id': 'R02', 'calls': 6, 'returns': 6, 'exceptions': 0, 'checks': 10,
         'meaning': 'Original costs at V=26357 and V=26358, both boxes, all four current modalities; existing independently saved exact cost oracle'},
        {'id': 'R03', 'calls': 5, 'returns': 5, 'exceptions': 0, 'checks': 5,
         'mutations': [
             {'modality': 2, 'raw_weight_words': ['0000000000000000', '3ff0000000000000']},
             {'modality': 3, 'increment_words': ['bfe0000000000000', '3fe0000000000000']},
             {'modality': 1, 'coefficient_words': ['0000000000000000', '3fa0000000000000', '3fc8000000000000']},
             {'modality': 3, 'coefficient_words': ['3fb8000000000000', 'bfa0000000000000', '3fc8000000000000']},
             {'modality': 0, 'coefficient_words': ['3fb8000000000000', '3fa0000000000000', '3fe0000000000000']}]},
        {'id': 'R04', 'calls': 5, 'returns': 5, 'exceptions': 0, 'checks': 5,
         'meaning': 'Individually add1/100 to current[0..3]; then move1/2000 from current[2] to terminal[2], which must still fail even though total path charge is equal'},
        {'id': 'R05', 'calls': 4, 'returns': 2, 'exceptions': 2, 'checks': 4,
         'meaning': 'Stop gross[-1/1000,1/2], terminal[3][+] gross[0,1001/1000], then omit one terminal modality and one continuation modality'},
        {'id': 'R06', 'calls': 4, 'returns': 0, 'exceptions': 4, 'checks': 4,
         'meaning': 'Reject old-profile/raw-unknown/IEEE-unknown interpretation strings; reject NaN coefficient word7ff8000000000000'},
        {'id': 'R07', 'calls': 9, 'returns': 9, 'exceptions': 0, 'checks': 10,
         'meaning': 'One complete fixed-B2 public-byte conversion; all four node contracts in both boxes, actual complete Stop/terminal gross points and original all-modality charges'}],
    'boundary_counts': {'requests': 39, 'returns': 33, 'expected_exceptions': 6,
                        'typed_request_return_exception_records': 78, 'groups': 7, 'checks': 50},
    'boundary_API_breakdown': {'original_fees': 3, 'word_real': 1, 'build_b2_contracts': 1,
                              'admit_node': 34},
    'admission_result_breakdown': {'admitted': 13, 'well_formed_mathematical_gate_failure': 15,
                                  'structural_or_unsupported_refusal': 6},
    'readback_parser_calls': 1,
    'internal_helper_calls_are_not_claimed_fully_instrumented': True,
    'these_are_one_pure_qualification_not_39_independent_experiments': True,
    'source_only_not_executed': True,
}
save('QUALIFICATION_MATRIX.json', matrix)
request = {'schema': 'ndu.b2.recursive-domain.pending-root-once.v1',
    'status': 'PENDING_SOURCE_REVIEW_NO_EXECUTION', 'root_sole_execution': True,
    'argv': ['python', '-I', '-B', str(ROOT / 'source/run_once.py')], 'cwd': str(ROOT),
    'output_root': str(ROOT / 'actual_v1'), 'archive': str(ROOT / 'ACTUAL.original.zip'),
    'child_wall_seconds': 55, 'child_CPU_soft_hard_seconds': [40, 45],
    'child_AS_bytes': 536870912, 'child_single_file_cap_bytes': 8388608,
    'child_retained_total_cap_bytes': 33554432,
    'outer_archive_outside_child_wall': True, 'whole_family_limits_not_claimed': True,
    'retry': False, 'source_and_existing_public_metadata_only': True,
    'model_native_target_exp_log_C0_CE_calls': 0}
save('PENDING_RUN_REQUEST.json', request)

names = ['INPUT_BINDING.json', 'QUALIFICATION_MATRIX.json', 'PENDING_RUN_REQUEST.json', 'PROTOCOL_ZH.md']
names += sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'source').glob('*.py'))
members = {n: {k: pin(ROOT / n)[k] for k in ('bytes', 'sha256')} for n in names}
save('SOURCE_MANIFEST.json', {'schema': 'ndu.b2.recursive-domain.source.v1', 'files': members,
    'source_only_not_run': True, 'fixed_matrix': {'groups': 7, 'boundary_calls': 39, 'checks': 50},
    'original_adapters_prices_and_results_modified': False, 'root_sole_execution': True})
trees = {}
for name in names:
    if name.endswith('.py'):
        raw = (ROOT / name).read_bytes()
        tree = ast.parse(raw, filename=name)
        compile(tree, name, 'exec', dont_inherit=True)
        trees[name] = tree
domain_fields = {n.name: {a.target.id for a in n.body if isinstance(a, ast.AnnAssign)}
                 for n in trees['source/domain_profile.py'].body if isinstance(n, ast.ClassDef)}
reader_fields = next(ast.literal_eval(n.value) for n in trees['source/record_readback.py'].body
                     if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'FIELDS' for t in n.targets))
assert domain_fields == reader_fields
assert len(trees) == 6 and len(members) == 10 and not (ROOT / 'actual_v1').exists()
save('STATIC_PREPARATION.json', {'schema': 'ndu.b2.recursive-domain.static.v1',
    'AST_compile_only': [{'path': n, **members[n], 'AST': True, 'compile_without_exec': True} for n in trees],
    'typed_registry_fields_equal_candidate_AST': True, 'registry_fields': {k: sorted(v) for k, v in domain_fields.items()},
    'inheritance': inherit, 'source_manifest': pin(ROOT / 'SOURCE_MANIFEST.json'),
    'source_members': len(members), 'Python_AST_only': len(trees),
    'candidate_imports': 0, 'candidate_functions_numeric_or_qualification_executions': 0,
    'new_model_native_target_H_Git_Rust_calls': 0, 'actual_output_exists': False,
    'prior_actual_cost_result_hashed_not_reexecuted': pin(DOMAIN / 'actual_v1/RESULT.json')})
save('SOURCE_PACKET.json', {'schema': 'ndu.b2.recursive-domain.source-packet.v1',
    'files': {n: (ROOT / n).read_text() for n in names},
    'source_manifest': (ROOT / 'SOURCE_MANIFEST.json').read_text(),
    'static_preparation': (ROOT / 'STATIC_PREPARATION.json').read_text()})
assert all({k: pin(ROOT / n)[k] for k in ('bytes', 'sha256')} == v for n, v in members.items())
save('HANDOFF_SOURCE_ONLY.json', {'schema': 'ndu.b2.recursive-domain.source-handoff.v1',
    'status': 'FROZEN_SOURCE_ONLY_AWAITING_ROOT_REVIEW_AND_ONE_QUALIFICATION', 'root': str(ROOT),
    'source_manifest': pin(ROOT / 'SOURCE_MANIFEST.json'), 'packet': pin(ROOT / 'SOURCE_PACKET.json'),
    'protocol': pin(ROOT / 'PROTOCOL_ZH.md'), 'matrix': pin(ROOT / 'QUALIFICATION_MATRIX.json'),
    'inputs': pin(ROOT / 'INPUT_BINDING.json'), 'request': pin(ROOT / 'PENDING_RUN_REQUEST.json'),
    'static': pin(ROOT / 'STATIC_PREPARATION.json'),
    'API': ['domain_profile.admit_node(NodeContract, interpretation=...)', 'b2_bridge.build_b2_contracts(raw_bytes)'],
    'two_box_interpretations_explicit': True, 'all_four_current_modalities_and_nine_gross_ranges_required': True,
    'raw_and_IEEE_allowances': 'unknown None, both not admitted; never filled as zero',
    'new_normalized_exact_real_predicate_implemented': True,
    'new_native_HIA_or_production_integration_implemented': False,
    'source_members': len(members), 'AST_compile_without_execution': len(trees),
    'new_qualification_or_candidate_executions': 0,
    'old_adapters_profiles_prices_results_untouched': True})
fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
try:
    os.fsync(fd)
finally:
    os.close(fd)
print(json.dumps({'handoff': pin(ROOT / 'HANDOFF_SOURCE_ONLY.json'), 'manifest': pin(ROOT / 'SOURCE_MANIFEST.json'),
                  'packet': pin(ROOT / 'SOURCE_PACKET.json'), 'AST_only': len(trees), 'candidate_calls': 0}))
