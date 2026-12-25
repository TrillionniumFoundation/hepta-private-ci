"""Create-only metadata preparation. Hashes old bytes; never executes scientific code."""
from pathlib import Path
import ast
import hashlib
import json
import os
import shutil

WORK = Path('/workspace/scratch/4e1fca64878e')
P1 = WORK/'fresh5_q147_quantized_lp_preparation_20261220_r1'
P2 = WORK/'fresh5_q147_fixed_candidate_validation_preparation_20261220_r1'
HOME = Path('/home/agent/wsp_literature_deliveries_20261220')
R1 = HOME/'fresh5_q147_lp_review_preparation_r1'
R2 = HOME/'fresh5_q147_fixed_candidate_validation_review_r1'
E1 = HOME/'fresh5_q147_quantized_lp_execution_r1'
E2 = HOME/'fresh5_q147_fixed_candidate_validation_execution_r1'
OLD = HOME/'inherited_inputs/quantization_event_recovered/event'
R3 = WORK/'ndu_edit_theory/joint196_reference_value_v3_ray_20261220_r3'


def need(ok, why):
    if not ok:
        raise ValueError(why)


def pin(path):
    path = Path(path).resolve()
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    need(before.st_ino == after.st_ino and before.st_dev == after.st_dev
         and before.st_size == after.st_size == len(raw)
         and before.st_mtime_ns == after.st_mtime_ns and before.st_ctime_ns == after.st_ctime_ns,
         'stable complete preparation read')
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)+'\n').encode()
    with path.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    need(path.read_bytes() == raw, 'metadata readback')
    return pin(path)


def main():
    need(not (R2/'PROTOCOL_DRAFT_R1.json').exists(), 'create-only new preparation')
    old = json.loads((R1/'PROTOCOL_DRAFT_R1.json').read_bytes())
    sources = json.loads((R1/'SOURCE_MANIFEST_R1.json').read_bytes())['files']
    sources['original_attempt/execute_once.py'] = sources.pop('execute_once.py')
    sources['execute_once.py'] = pin(P2/'source/validate_fixed.py')
    for name in ('validation_full_gate.py', 'recover_saved_witnesses.py', 'test_saved_adapter.py'):
        sources[name] = pin(P2/'source'/name)
    sources['validation_preparation/freeze_validation.py'] = pin(Path(__file__))
    for name, item in sources.items():
        need(pin(item['path']) == item, 'all original and new source SHA: '+name)
        if item['path'].endswith('.py'):
            ast.parse(Path(item['path']).read_bytes())
    inputs = json.loads(Path(old['input_manifest_pin']['path']).read_bytes())['files']
    unique = {}
    for name, item in inputs.items():
        if item['path'] not in unique:
            need(pin(item['path']) == item, 'original complete input SHA: '+name)
            unique[item['path']] = item
        else:
            need(unique[item['path']] == item, 'same physical input pin')
    original = E1/'run/private'
    extras = {
        'failed_attempt_result': E1/'run/RESULT.json',
        'failed_attempt_owner': P1/'claim/OWNER_RESULT.json',
        'failed_attempt_failure': original/'FAILURE.private.json',
        'failed_attempt_protocol': R1/'PROTOCOL_FROZEN.json',
        'failed_attempt_library_receipt': E1/'ATTEMPT_LIBRARY_RECEIPT.json',
        'failed_attempt_archive_receipt': E1/'ATTEMPT_ARCHIVE_RECEIPT.json',
        'source_pin_interface_diagnosis': E1/'SOURCE_PIN_INTERFACE_DIAGNOSIS.private.json',
        'post_failure_IO_identity_check': E1/'POST_FAILURE_FILE_IDENTITY_CHECK.json',
        'candidate': original/'CANDIDATE_FROZEN.private.json.gz',
        'candidate_freeze': original/'CANDIDATE_FREEZE.private.json',
        'candidate_head_receipt_only': original/'CANDIDATE_HEAD.private.npz',
        'rounding_words_receipt_only': original/'ROUNDING_WORDS.private.json',
        'old_exact_receipt': original/'ORIGINAL_EXACT_CHECK.private.json',
        'new_exact_receipt': original/'NEW_STORED_POINT_EXACT_CHECK.private.json.gz',
        'saved_witnesses': original/'NEW_WITNESSES_BEFORE_LP.private.json.gz',
        'saved_comparisons': original/'NEW_COMPARISONS_BEFORE_LP.private.json.gz',
        'saved_compile_report': original/'COMPILE_REPORT.private.json',
        'old_saved_coefficients': R3/'precheck_recompiled/EXACT_COEFFICIENTS.json.gz',
        'old_selected_target': OLD/'private/inputs/screen/private/UNIQUE_SELECTED_TARGET.private.json'}
    extras = {k: pin(v) for k, v in extras.items()}
    need(extras['candidate']['sha256'] == '939b31f355c84f9ec7ab25ab64572f0f62a2737e6295526b6e59968f9ef00aff',
         'the only fixed prior candidate')
    source_pin = write(R2/'SOURCE_MANIFEST_R1.json', {'schema': 'wsp.fixed-point-validation.sources.v1', 'files': sources})
    extras_pin = write(R2/'VALIDATION_INPUTS.private.json', {'schema': 'wsp.fixed-point-validation.extra-inputs.v1',
        'all_scientific_data_preexist_before_this_validation': True, 'files': extras})
    E2.mkdir(mode=0o700, exist_ok=False)
    need(not any((P2/'claim').iterdir()) and not (E2/'run').exists(), 'new persistent key unlaunched')
    st = os.statvfs(E2)
    protocol = dict(old)
    protocol.update(schema='wsp.fresh5-q147-fixed-point-validation.protocol.v1',
        event_key='wsp4e1f-fresh5-fixed-939b-candidate-acceptance-v1',
        status='PREPARED_NOT_RELEASED', root_release_pin=None,
        source_manifest_pin=source_pin, validation_inputs_pin=extras_pin,
        adapter_qualification_pin=pin(P2/'preparation/ARTIFICIAL_ADAPTER_QUALIFICATION_R1.json'),
        implementation_method_pin=pin(P2/'IMPLEMENTATION_AND_BUDGET_ZH.md'),
        output_root=str(E2/'run'), persistent_claim_root=str(P2/'claim'),
        fixed_candidate_sha256=extras['candidate']['sha256'],
        fixed_candidate_bytes=extras['candidate']['bytes'],
        candidate_origin='Original failed one-LP event; same bytes, no reconstruction or RN in this event.',
        prior_attempt_scientific_acceptance=False,
        prior_attempt_result_pin=extras['failed_attempt_result'],
        prior_attempt_owner_pin=extras['failed_attempt_owner'],
        metadata_rule='Restore pre-LP saved membership/safe/forced witnesses and saved comparison tuples. No choices or numerical compilation.',
        loader_interface_change='Only project each original source pin to bytes/sha256; all original source bytes and Actor/value gates unchanged.',
        preparation_storage_observation={'path': str(E2), 'block_bytes': st.f_frsize,
            'free_bytes': st.f_bavail*st.f_frsize, 'observation_is_not_reservation': True},
        failure_rule='Keep prior false and this independent terminal. No solver, new candidate, target/witness/threshold change, retry or replay.',
        scope='Same939b candidate on already exposed49 simulation worlds and two fixed endpoint laws. No fresh OOS, native F32 forward, continuous-law, current-Trader or production guarantee.')
    protocol.pop('construction', None)
    protocol['resources'] = dict(old['resources'], CPU_soft_seconds=149, CPU_hard_seconds=150, wall_seconds=180)
    protocol['stage_wall_caps_seconds'] = {'preflight': 30, 'Actor_DP': 120, 'closure': 15}
    protocol['scientific_caps'] = {'LP_calls': 0, 'new_parameter_candidates': 0,
        'old_comparison_compilations': 0, 'new_comparison_compilations': 0,
        'Q_word_RN_conversions': 0, 'new_exact_checker_calls': 0, 'reused_exact_receipts': 2,
        'candidate_Actor_instances': 1, 'candidate_Actor_predictions': 20592,
        'candidate_value_DPs': 98, 'candidate_value_updates': 41184,
        'baseline_residual_substitutions': 82368, 'baseline_value_DPs': 0,
        'saved_action_argmax_checks': 41184, 'saved_value_difference_rows': 232824,
        'restored_witness_records': 4448, 'restored_membership_states': 7140,
        'saved_comparison_metadata_records_checked': 10322, 'saved_R3_score_word_equalities': 42840,
        'continuous_law_DPs': 0, 'occupancy_DPs': 0, 'new_scientific_seeds': 0,
        'new_worlds': 0, 'autograd_backward': 0, 'training_steps': 0, 'target_switches': 0}
    protocol['parameter_family'] = {'all_parameters_fixed_to_prior_939b_artifact': True,
        'Q147_already_RN_F32_and_exactly_lifted_in_prior_event': True, 'new_RN_or_lift': False,
        'fixed_R3_Belief': 49, 'fixed_all_non_Q_model_fields': True, 'native_F32_Actor': False}
    protocol['mandatory_acceptance'][0] = 'Same complete939b candidate plus both saved passed exact receipts:36364 old and10322 new; no new checker.'
    draft_pin = write(R2/'PROTOCOL_DRAFT_R1.json', protocol)
    observation = {'status': 'PREPARATION_HASHES_AND_SYNTAX_PASSED_NOT_RELEASED',
        'source_files': len(sources), 'old_logical_inputs': len(inputs),
        'old_unique_inputs': len(unique), 'old_unique_bytes': sum(x['bytes'] for x in unique.values()),
        'extra_input_roles': len(extras), 'extra_input_bytes': sum(x['bytes'] for x in extras.values()),
        'new_Actor_DP_solver_compiler_RN_calls': 0, 'new_scientific_data': 0,
        'owner_markers_absent': not any((P2/'claim').iterdir()), 'output_absent': not (E2/'run').exists(),
        'source_manifest': source_pin, 'extra_inputs': extras_pin, 'draft': draft_pin,
        'artificial_adapter_qualification': protocol['adapter_qualification_pin']}
    write(R2/'PREPARATION_RECEIPT.json', observation)
    print(json.dumps(observation, sort_keys=True))


if __name__ == '__main__':
    main()
