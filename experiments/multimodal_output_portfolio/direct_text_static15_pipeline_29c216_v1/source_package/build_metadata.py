"""Author-only stdlib metadata assembly: no candidate import or execution."""
from pathlib import Path
import ast
import difflib
import hashlib
import json

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'source'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def put(path, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, indent=2, sort_keys=True) + '\n').encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError('Author metadata already differs: ' + str(path))
    else:
        with path.open('xb') as f:
            f.write(raw)
    return pin(raw)


PHASES = {
    'admission': 2, 'public_restore': 65, 'owner_restore_and_replace': 23,
    'fees': 3, 'fixed_endpoint': 78, 'exposed_exports': 6,
    'saved_reference_comparison': 21, 'original_smooth_forward': 3,
}
SNAPSHOTS = {
    'original_complete_public_return': 1,
    'wrapper_complete_public_base_kernel': 1,
    'checkpoint_frozen_words_and_complete_replacement': 2,
    'original_fee_policy_and_rows': 1,
    'two_complete_root_frames': 2,
    'two_text_and_twelve_numeric_internal_complete_returns': 14,
    'eight_direct_frames': 8,
    'two_common_static_returns': 2,
    'two_complete_hard_output_returns': 2,
    'two_row_seals': 2,
    'complete_generation_graph_and_cohort_seal': 2,
    'export_gate_plus_three_request_raw_parse_triplets_plus_admissions': 12,
    'target_cache_request_and_complete_return': 2,
    'complete_hard_evaluation': 1,
    'original_smooth_summary_plus_complete_tape': 2,
    'wrapper_complete_pipeline_and_final_ledgers': 2,
}
assert sum(PHASES.values()) == 201 and sum(SNAPSHOTS.values()) == 56
counts = {
    'schema': 'ndu.direct-text.fixed-static15.count-contract.v1',
    'source_only': True, 'actual_execution_performed': False,
    'success_named_call_boundaries': PHASES,
    'success_named_requested_entered_returned_ACK_each': 201,
    'success_named_request_return_captures': 402,
    'success_extra_snapshot_counts': SNAPSHOTS,
    'success_extra_snapshots': 56, 'success_logical_captures': 458,
    'failure_named_request_upper': 202, 'hard_logical_capture_cap': 4096,
    'CAS_blob_cap': 7000, 'archive_member_cap': 12000,
    'generation_58': {'original_prepare_root': 12, 'four_actuator_forward_validate_per_row': 16,
        'new_fixed_frame_binding': 2, 'compose_with_serializers_decoders_visible': 26,
        'original_text_emission_verification': 2},
    'scoring_20': {'cache_release': 1, 'two_rewards_and_inner_codec': 18, 'hard_context_CE': 1},
    'public_restore_65': {'public_load': 34, 'base23_restore': 26, 'kernel_restore': 5},
    'owner_restore_23': {'after_NPZ_read_members_arrays': 13, 'old_owners': 3,
        'new_T_raw_reads_arrays': 4, 'new_owners': 3},
    'actual_generating_operators': {'input': 2, 'initial': 2, 'readout': 2, 'head4': 2,
        'text_actuator': 2, 'numeric_actuator': 6, 'compose': 2, 'serialize': 8,
        'decode_public': 8, 'decode_emit': 8, 'decode_reward': 8, 'decode_total': 24,
        'visible_check': 16, 'hard_reward': 2, 'hard_context_CE': 1,
        'fixed_smooth_provider': 2, 'fixed_smooth_context_CE': 1},
    'original_actuator_internal_work_only': {'F64_multiply': 579440, 'F64_add': 609264,
        'F64_tanh': 29824, 'T_multiply_subset': 12784, 'T_add_subset': 12784,
        'T_firstmax_comparisons': 744, 'T_logit_words_compared': 752},
    'payloads': {'rows': 2, 'mask': 15, 'bundles': 2, 'hard_payloads': 8,
        'required_identical_I_A_V_after_payloads': 6, 'T_changed_allowed': 2,
        'old_Direct_endpoint_bundles': 32, 'old_Direct_endpoint_payloads': 128,
        'old_gate_mutated_or_relabelled': False},
    'zero_new_operations': ['encoder', 'training', 'LP', 'analytic_parameter_construction',
        'reference_affine_evaluation', 'FD', 'parameter_reverse', 'actor', 'kernel_evaluate',
        'q_step', 'critic_forward', 'routing_policy', 'native_C0', 'other_static_masks',
        'N7_access', 'original_private_target_source_file_read'],
    'new_original_target_export_reads': 3,
    'new_original_target_export_JSON_parses': 3,
    'not_individually_named': {
        'original_restore_inside_one_boundary_owner_constructors': 5,
        'validators_identity_SHA_copy_graph_readback_metadata_IO':
            'Source-defined bounded support work, not named numerical-forward claims',
        'smooth_terminal_return_contains_output_gradients': 2,
        'scalar_work_scope': 'Residuals only, not complete network/IEEE instruction count'},
    'fragments_not_equal_to_logical_captures': True,
    'no_automatic_retry': True,
}
put(SOURCE / 'COUNT_CONTRACT.json', counts)
data = json.loads((SOURCE / 'DATA_BINDINGS.json').read_bytes())
public = json.loads((SOURCE / data['files']['public_binding']['file']).read_bytes())
deps = json.loads((SOURCE / 'vendor_direct/DEPENDENCIES.json').read_bytes())
required = []
for kind, key in [('observed', 'observed_files'), ('embedding', 'embedding_files')]:
    for row, items in enumerate(public[key]):
        for mode, item in enumerate(items):
            required.append({'role': kind, 'row': row, 'mode': mode, 'pin': item,
                             'first_runtime_read': 'public_restore', 'new_private_target': False})
for key in ('owner_npz', 'kernel_npz'):
    required.append({'role': key, 'pin': public[key], 'first_runtime_read': 'public_restore',
                     'new_private_target': False})
required.append({'role': 'public_preparation_receipt', 'pin': public['public_preparation']['record'],
                 'first_runtime_read': 'admission', 'new_private_target': False})
for key, value in deps.items():
    required.append({'role': key, 'pin': value, 'first_runtime_read': 'after_actual_eight_payload_readback',
                     'new_private_target': False, 'already_exposed_export': True})
assert len(required) == 22
put(SOURCE / 'RUNTIME_INPUT_CONTRACT.json', {
    'schema': 'ndu.direct-text.fixed-static15.runtime-inputs.v1',
    'new_source_owned_inputs': data['files'], 'unchanged_external_files': required,
    'external_files_total': 22, 'external_files_checked_by_author_now': 0,
    'target_exports': 3, 'original_private_descriptor_or_payload_sources': 0,
    'author_copied_saved_sources_and_inputs_only': True,
    'root_must_verify_runtime_availability_before_unique_science': True,
    'input_selection': ['P18_08', 'P31_06'], 'N7_access': False,
    'old128_archive': data['original_direct_archive'],
    'old128_archive_is_historical_not_new8_seal': True,
})
old = (SOURCE / 'vendor_direct/direct_target_cache.py').read_text()
new = (SOURCE / 'fixed_targets.py').read_text()
patch = ''.join(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
    fromfile='unchanged/vendor_direct/direct_target_cache.py', tofile='new/fixed_targets.py'))
# This pre-freeze draft patch is author-derived and is deliberately regenerated
# to reflect the actual six metered export calls, not a stale earlier seam.
(SOURCE / 'fixed_targets.patch').write_text(patch)
read_list = []
for file in sorted(SOURCE.rglob('*.py')):
    raw = file.read_bytes()
    tree = ast.parse(raw, filename=str(file))
    compile(tree, str(file), 'exec', dont_inherit=True)
    read_list.append({'name': file.relative_to(SOURCE).as_posix(), **pin(raw)})
inheritance = []
for name, expected in data['source_inheritance'].items():
    got = pin((SOURCE / name).read_bytes())
    assert got == {k: expected[k] for k in ('bytes', 'sha256')}, name
    inheritance.append({'name': name, **got})
for name, expected in data['files'].items():
    assert pin((SOURCE / expected['file']).read_bytes()) == {k: expected[k] for k in ('bytes', 'sha256')}, name
put(ROOT / 'metadata' / 'AUTHOR_STATIC.json', {
    'schema': 'ndu.direct-text.fixed-static15.author-static.v1',
    'passed_AST_and_identity_only': True, 'Python_AST_compile_only': len(read_list),
    'Python_files': read_list, 'unchanged_inherited_files': inheritance,
    'same_input_files': len(data['files']), 'named_count_arithmetic': sum(PHASES.values()),
    'logical_capture_count_arithmetic': 2 * sum(PHASES.values()) + sum(SNAPSHOTS.values()),
    'candidate_imports': 0, 'scientific_function_calls': 0,
    'H_Git_model_target_native_calls': 0,
    'runtime_pass': None,
    'prior_draft_syntax_error_preserved': 'prefreeze_static_failure_v1',
})
print(json.dumps({'AST_only': len(read_list), 'inheritance_exact': len(inheritance),
                  'input_files_exact': len(data['files']), 'calls': 201,
                  'logical_captures': 458, 'external_read_only_by_author': 0}))
