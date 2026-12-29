"""Adopt the reviewed v57 candidate while preserving all original requirements."""
from pathlib import Path
import hashlib
import json

ROOT = Path('/workspace/scratch/29c21622cfa1')
OUT = ROOT / 'root_v22_publication'
base_path = ROOT / 'hepta-private-ci/experiments/multimodal_output_portfolio/RESEARCH_BLOCKERS_20261225.json'
candidate_path = ROOT / 'repo_audit_research_blockers_v57_candidate_v2/RESEARCH_BLOCKERS_20261225.v57.candidate.json'
base_raw = base_path.read_bytes()
candidate_raw = candidate_path.read_bytes()
assert hashlib.sha256(base_raw).hexdigest() == '269c9f751364b9a78a7b53a6e144785cdfbaf607aa8b0df00cf11da29cf76f49'
assert hashlib.sha256(candidate_raw).hexdigest() == '3e168c41b66ec830f1c9352ed8304e8eab5025430b8f624c06411c79c53c8ed4'
base = json.loads(base_raw)
result = json.loads(candidate_raw)
assert len(base['items']) == len(result['items']) == 44
assert [x['id'] for x in base['items']] == [x['id'] for x in result['items']]
for old, new in zip(base['items'], result['items']):
    assert old['exit'] == new['exit']
    assert new['observed'].startswith(old['observed'])
    assert new['evidence'][:len(old['evidence'])] == old['evidence']
    for key in set(old) - {'status', 'observed', 'evidence'}:
        assert old[key] == new[key], (old['id'], key)

strict = json.loads((ROOT / 'root_portable_strict_values_v1_actual/ROOT_SAVED_REVIEW.json').read_bytes())
inspection_path = ROOT / 'root_joint_gain_v1r1_actual/INSTALL_INSPECTION.original.json'
inspection = json.loads(inspection_path.read_bytes())
h2_process_path = ROOT / 'root_h2_sharded_reader_v1_actual/PLAN_PROCESS.original.json'
h2_process = json.loads(h2_process_path.read_bytes())
assert strict['integer_sign_checks'] == {'J_strictly_increased': True, 'H_strictly_decreased': True, 'both_value_gates': False}
assert inspection['all_expected_source_bytes_present'] and len(inspection['installed']) == 241
assert h2_process['passed_before_archive'] is False and h2_process['new_scientific_calls'] == 0

def pin(path):
    b = path.read_bytes()
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

followup = {
    'schema': 'ndu.root-followup.observed-before-v22-publication.v1',
    'observation_scope': 'Root actual outcomes after the independent v57 candidate was frozen; previous root_scope remains its historical snapshot.',
    'prepublication_head': '02d03d5ab2fb3a1cfb7fcb9382ff2dc5b0f8b258',
    'strict_values': {
        'normal_job': '1a2bb1048d1-49c7-40cb',
        'saved_reader_job': '1a2bb1d6d21-49c7-4230',
        'saved_reader_passed': True, 'members': 812, 'calls': 151, 'records': 302,
        'source_manifest_sha256': strict['source_manifest_sha256'],
        'fixed_training_contexts': 48, 'owners': 2,
        'integer_sign_checks': strict['integer_sign_checks'],
        'value_scope': strict['value_scope'],
        'root_review': pin(ROOT / 'root_portable_strict_values_v1_actual/ROOT_SAVED_REVIEW.json'),
        'automatic_adoption': False, 'new_model_gradient_or_training_calls': 0,
    },
    'joint_R1': {
        'source_manifest_sha256': 'a293a7dc5233ed8d21eb196d7de9b07366ed5496bf2db4ea1b9c602701f055e4',
        'install_job': '1a2bb1a8e24-49c7-41f0', 'install_exit_code': 124,
        'original_install_passed': False, 'install_result_missing': True,
        'inventory_job': '1a2bb1ef37d-49c7-424e', 'inventory_exit_code': 0,
        'initial_inventory_launch_unknown_reconciled_by_authoritative_status': True,
        'all_241_source_members_same_bytes': True, 'missing': 0, 'mismatched': 0, 'extra': 0,
        'modes_at_observation': {'0444': 44, '0600': 197},
        'inventory': pin(inspection_path),
        'independent_source_qualification_at_observation': 'pending',
        'R1_scientific_matrix_executed_at_observation': False,
        'finite_dense_format_qualification': {'passed_checks': 11, 'scope': 'bounded local representation examples, not full producer or whole-matrix success'},
    },
    'H2_sharded_V1': {
        'source_installation_passed': True, 'plan_job': '1a2bb1c6cfc-49c7-4216',
        'plan_exit_code': 1, 'plan_passed': False, 'plan_error': 'fixed work deadline during snapshot_tree; inventory.close still used expired work callback',
        'work_wall_limit': 300, 'closing_wall_limit': 60,
        'actual_wall_seconds_before_archive': h2_process['wall_seconds'],
        'old_INDEX_unchanged': True, 'preservation_errors': h2_process['preservation_errors'],
        'new_scientific_calls': 0, 'workers_started': 0, 'old_math_nine_checks_unchanged': True,
        'process': pin(h2_process_path),
    },
    'hard_floor': {'global_prior_scientific_execution_absence': None, 'scientific_launch_performed': False,
                   'registry_API_source_review': 'No available public exact-key observation can establish the required global absence; original gate retained.'},
    'joint_training_document': {'corrected_version': 2,
        'corrections': ['direct Q_a da chain', 'explicit duration h bar', 'disjoint argmax condition for alias optimality conflict'],
        'all_37_formula_full_read_completed': True, 'new_scientific_calls_in_document_preparation': 0},
    'all_original_blockers_closed': False, 'twenty_hours_continuous_research_claimed': False,
    'scheduled_continuation_tasks_created': 0,
}
result['root_followup_actual_v22'] = followup
prefix = 'experiments/multimodal_output_portfolio/'
appended = {
    'repository_scope': ('Root V22 adopts the independently reviewed v57 candidate without removing any of the44 original exit requirements; current semantic coverage remains scoped, not whole-repository approval.', ['research_ledger_v57_root_29c216/ROOT_FOLLOWUP_ACTUAL.json']),
    'finite_parameter_step_improvement': ('The actual strict192-bit interval evaluation completed the fixed96 rows for two owners over48 original training contexts. Independent saved reader checked812 archive members and151 calls/302 records. Exact integer interval comparisons prove J increases and H decreases in the declared word-real problem, so the joint acceptance rule is false; no automatic adoption.', ['portable_strict_word_values_29c216_v1r1/actual_first_v1/ROOT_SAVED_REVIEW.json']),
    'retained_failure_evidence': ('Joint R1 source installer exited124 without RESULT; a separate actual read-only inventory found all241 members byte-identical, with44 files0444 and197 files0600. H2 sharded V1 PLAN exited1 at its fixed work deadline; full failure receipt and originalINDEX identity are retained. Neither source installation nor planning failure is reported as a scientific success.', ['joint_raw_gain_retention_29c216_v1r1/actual_first_v1/INSTALL_INSPECTION.original.json', 'h2_sharded_saved_reader_29c216_v1/actual_first_v1/PLAN_PROCESS.original.json']),
    'recursive_utility_full_qvi_graph': ('The reviewed joint-training derivation now includes the direct continuous-control Q_a edge and the explicit duration h cotangent; fixed-support CE, implicit fee placement and conditional HJB/QVI scope remain explicit. This is a mathematical interface correction, not an unrun full joint-training qualification.', ['joint_training_interface_29c216_v2/README_ZH.md']),
    'ndu_control_sufficient_quotient': ('The general reverse alias witness is corrected to require disjoint optimal-action sets, or exactly two actions with strict reversal. A reversal between two actions alone does not exclude a third shared optimum. Existing separately verified Portable witnesses retain their original scope.', ['joint_training_interface_29c216_v2/DERIVATIONS_ZH.md']),
    'true_four_modality_control_hamiltonian_and_allocation': ('Current gain0 still computes all four candidates and pays their actual costs. The H2 sharded planner has not produced a complete PLAN; no worker or join is claimed. Actual skip/allocation semantics, full generator/encoder joint training and the hard quality vector remain open.', ['h2_sharded_saved_reader_29c216_v1/actual_first_v1/PLAN_plan.RECEIPT.original.json', 'joint_training_interface_29c216_v2/03_Events_Constraints_Implementation_ZH.md']),
}
for item in result['items']:
    if item['id'] in appended:
        text, paths = appended[item['id']]
        item['observed'] += '\nRoot V22 actual follow-up: ' + text
        for path in paths:
            value = prefix + path
            if value not in item['evidence']:
                item['evidence'].append(value)

result['candidate_provenance']['root_reviewed_candidate_sha256'] = hashlib.sha256(candidate_raw).hexdigest()
result['candidate_provenance']['root_followup_scope'] = 'Actual source, interval-result and saved-readback outcomes appended before V22 publication; no old evidence or exit requirement removed.'
result['all_original_blockers_closed'] = False
result['twenty_hours_continuous_research_claimed'] = False
result['scheduled_continuation_tasks_created'] = 0
for old, new in zip(base['items'], result['items']):
    assert old['exit'] == new['exit'] and new['observed'].startswith(old['observed'])
    assert new['evidence'][:len(old['evidence'])] == old['evidence']
assert base_path.read_bytes() == base_raw
for name, obj in [('RESEARCH_BLOCKERS_20261225.json', result), ('ROOT_FOLLOWUP_ACTUAL.json', followup)]:
    data = (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    path = OUT / name
    assert not path.exists()
    path.write_bytes(data)
    print(json.dumps({'path': str(path), **pin(path)}))
print(json.dumps({'preserved_items': 44, 'all_exit_requirements_and_history_prefixes_preserved': True, 'central_ledger_unchanged': True}))
