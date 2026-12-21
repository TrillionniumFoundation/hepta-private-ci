"""Assemble observed results only; no model, optimizer, DP or native calls."""
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path('/workspace/scratch/4f65de059a71')
HERE = Path(__file__).resolve().parent
SOURCES = []

def read(rel):
    p = ROOT / rel
    raw = p.read_bytes()
    SOURCES.append({'path': rel, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
    return json.loads(raw)

def pin(rel):
    p = ROOT / rel
    raw = p.read_bytes()
    v = {'path': rel, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    SOURCES.append(v)
    return v

old = read('deliverables/Hepta_WSP_Execution_Ledger_20261221_4f65.json')
assert len(old['stages']) == 44
ledger = copy.deepcopy(old)
new = []

def add(stage_id, status, source_paths, **kw):
    assert stage_id not in {v['id'] for v in ledger['stages']+new}
    row = dict(id=stage_id, status=status, sources=[pin(p) for p in source_paths], **kw)
    new.append(row)
    return row

runtime_path = 'pocket4_audit/runtime_final_qualification/received_final/extracted/run/RESULT.json'
runtime = read(runtime_path)
assert runtime['passed'] and runtime['complete_eight_gate_matrix']
stage = ledger['stages'][-1]
stage['prior_observations'] = [copy.deepcopy(stage)]
stage.update(status='COMPLETE_EIGHT_REQUIRED_GATES_PASSED', complete_matrix_passed=True,
             result=pin(runtime_path),
             child_CPU_seconds=runtime['observed_all_child_cpu_seconds'],
             parent_CPU_seconds=runtime['parent_cpu_seconds'],
             disjoint_measured_CPU_seconds=runtime['observed_all_child_cpu_seconds']+runtime['parent_cpu_seconds'],
             wall_seconds=runtime['wall_entry_to_receipt_seconds'],
             all_features_nextest={'passed':2938,'skipped':47},
             no_default_nextest={'passed':2893,'skipped':35},
             production_installation=False,
             commit='9c050d98d7c74ee3416d4a978041f3a335ef48ad')

for ident, folder, status in [
    ('q147_N1_singleton126_real_necessary_feasible','e6_singleton126_solver_preparation','NECESSARY_SUBSYSTEM_FEASIBLE_ONLY'),
    ('q147_N2_stored_complete_safe_failed','e6_n1_storage_preparation','STORED_EXACT_FULL_SAFE_FAILED')]:
    rp=f'neuron_audit/{folder}/execution_v1/RESULT_PUBLIC.json'
    pp=f'neuron_audit/{folder}/execution_v1/PARENT_RECEIPT.json'
    result, parent=read(rp),read(pp)
    add(ident,status,[rp,pp],scientific_key=result['scientific_key'],
        counts=result['counts'],
        child_CPU_seconds=parent['child_user_seconds_observed']+parent['child_system_seconds_observed'],
        parent_CPU_seconds=parent['parent_cpu_seconds'],
        disjoint_measured_CPU_seconds=parent['child_user_seconds_observed']+parent['child_system_seconds_observed']+parent['parent_cpu_seconds'],
        wall_seconds=parent['elapsed_entry_to_receipt_seconds'],
        deployment_admission=False, quality_admission=False,
        new_Actor_calls=result['new_Actor_calls'],new_value_DP_calls=result['new_value_DP_calls'])
new[-2].update(singleton_groups=126,states=179,necessary_comparisons=479,solver_calls=1,solver_internal_iterations=16,whole_domain_infeasibility_proved=False)
new[-1].update(groups=48139,states=76984,unsafe_groups=223,unsafe_states=289,stored_original46686_pass=True,full196_budget_pass=True,F32_clipped_coordinates=0)

for version in [1,2]:
    p=f'neuron_audit/e6_n2_value_preparation/execution_v{version}_retained/PARENT_RESULT.json'
    d=read(p)
    add(f'q147_N3_actual_value_attempt_v{version}',d['status'],[p],
        scientific_key=d['scientific_key'], scientific_completed=False,
        child_CPU_seconds=d['terminal']['child_CPU_seconds'],parent_CPU_seconds=d['parent_CPU_seconds'],
        disjoint_measured_CPU_seconds=d['terminal']['child_CPU_seconds']+d['parent_CPU_seconds'],
        terminal_exit_code=d['terminal']['exit_code'],
        wall_seconds=d['terminal']['wall_seconds'],
        work_accounting=d['work_accounting'],automatic_retry=False,old_unknown_fields_retained=True)
new[-1].update(complete_worlds=154,Actor_blocks=155,Actor_states=67240,completed_value_DP=309,completed_value_updates=133918,missing_Actor_blocks=22,missing_Actor_states=9744,missing_DP=45,missing_value_updates=20050,after_numeric_profile_missing=True)

p='neuron_audit/e6_n3_completion_preparation/execution_v3_retained/PARENT_RESULT.json'
d=read(p)
assert d['scientific_completed']
add('q147_N3_missing_only_complete_v3','COMPLETE_REPORTED_POSTREVIEW_PENDING',[p],
    scientific_key=d['scientific_key'], new_Actor_blocks=22,new_Actor_states=9744,
    new_argmax_blocks=22,new_value_DP=45,new_value_updates=20050,
    merged_states=76984,merged_DP=354,old_prefix_replayed=False,
    child_CPU_seconds=d['terminal']['child_CPU_seconds'],parent_CPU_seconds=d['parent_CPU_seconds'],
    disjoint_measured_CPU_seconds=d['terminal']['child_CPU_seconds']+d['parent_CPU_seconds'],
    wall_seconds=d['parent_wall_seconds'],
    versus_R3={'independent_root_mean':0.0211260479261,'learned_root_mean':0.0212104381710,'negative_roots':[14,15],'negative_states':[495,493]},
    versus_e6={'independent_root_mean':-0.00377971302350,'learned_root_mean':-0.00396963108238,'negative_roots':[22,23]},
    actual_actions_equal_N2=True,unsafe_groups_retained=223,unsafe_states_retained=289,
    prior_v2_after_profile_unknown_not_retroactively_filled=True,
    actual_general_NDU_admission=False,production_admission=False)

add('b49_three_arm_fixed177_actual_value','COMPLETE_BOTH_EDIT_ENDPOINTS_REMAIN_REJECTED',[
    'owner_inputs/b49_fixed177_value_preparation/execution_v1/PARENT_RESULT.json',
    'b49_value_deliverables/REPORT_FACTS.json'],worlds=177,states=76984,
    actual_Actor_states=230952,value_DP=1062,value_updates=461904,
    non_B_word_comparisons=7082528,non_B_differences=0,
    direct_minus_BP4_mean=[-0.00364994205,-0.00315316484],
    Adam_minus_BP4_mean=[0.00108015332,0.00060983903],
    direct_minus_Adam_mean=[-0.00473009537,-0.00376300387],
    disjoint_measured_CPU_seconds=45.258977379,
    commit='13d39acf4f871f8130dd9b0d162225cf57f58a65',
    raw_local_copies_released_only_after_library_retention=True,
    complete_archive_library_file_id='libfile_fde3_f-242df2501f3c8191a316c13947515afd_8da960a3c0b48191a74898256d846263')

add('BP4_belief_Q_privileged_factorial','COMPLETE_DIAGNOSTIC_NOT_SHARED_WEIGHTS',[
    'owner_inputs/bp4_belief_q_factorial_preparation/execution_v1/PARENT_RESULT.json',
    'bp4_factorial_deliverables/FINAL_PUBLICATION_RECEIPT.json'],
    worlds=177,states=76984,privileged_policies=6,value_DP=2124,value_updates=923808,
    same_law_independent_means=[0.017072701036866776,0.0354447997687161,0.06617204890019009],
    same_law_learned_means=[0.01361945230825868,0.036070411541338325,0.06010105549600221],
    same_law_negative_roots_independent=[18,19,0],same_law_negative_roots_learned=[17,19,0],
    cross_law_joint_negative_states=[497,1307],cross_law_joint_negative_roots=[0,2],
    disjoint_measured_CPU_seconds=30.758357456,
    new_shared_weight_candidates=0,new_Actor_calls=0,
    commit='9bebd20dfe04f94fc0a6fc4c60f2fa322eaa53e2',
    complete_archive_library_file_id='libfile_fde3_f-65423eeb74848191b64f12226bed1c00_8da960a3c0b48191a74898256d846263')

add('BP4_shared_representation_necessary_bounds','COMPLETE_NO_MISSING_TICK_ALIAS_ON_SUPPORT',[
    'owner_inputs/bp4_shared_representation_preparation/execution_v1/PARENT_RESULT.json',
    'owner_inputs/bp4_shared_representation_preparation/GITHUB_FINAL_PUBLICATION_RECEIPT.json'],
    H_groups=48139,H_plus_tick_groups=48139,cross_tick_same_H_groups=0,
    single_law_half_range_max=8.326672684688674e-17,small_difference_cause_traced=False,
    joint_law_half_range_by_actions={'1':0.0482049017534093,'2':0.047951938425286444,'3':0.04784375418983722,'4':0.061363725985491446,'5':0.061363725985491446},
    new_Actor_calls=0,new_DP=0,new_weights=0,
    disjoint_measured_CPU_seconds=27.62482849,
    commit='ae7fd7a491b87255e9d9223d2a0730a991e932e9')

pub='owner_inputs/storage_recovery_20261221/public_originals/qualification/wsp_bp4_common_safe_compilation_20261221_4f65/'
add('BP4_common_safe_protected_compilation','COMPLETE_SAVED_ADVANTAGE_COMPILATION',[pub+'RESULT.json',pub+'INDEPENDENT_EXECUTION_REVIEW.json',pub+'COMMON_SAFE_GROUP_SUMMARY.json'],
    worlds=177,states=76984,groups=48139,protected_empty_groups=4,protected_empty_states=9,
    individually_empty_states=9,cross_member_only_empty_groups=0,
    protected_baseline_excluded_groups=124,protected_baseline_excluded_states=236,
    root_actions_legal=885,root_common_strict=119,root_common_strict_and_protected=115,roots_with_protected_strict_action=67,
    new_Actor_calls=0,new_DP=0,new_weights=0,new_solver_calls=0,
    disjoint_measured_CPU_seconds=13.658428799,independent_review_CPU_seconds=11.582444404,
    commit='ab29b35dd4da3052207fc9d11a27ef377a2a9403',
    complete_archive_library_file_id='libfile_fde3_f-cd45f08494108191a20df5d1c0550089_8da960a3c0b48191a74898256d846263')

for stage_id, path, counts, status in [
    ('native_Q147_exact_head_105_qualification','native_exact_q147_head_preparation/native_execution_v1/LAUNCH_RESULT.json',{'native_calls':105,'valid_batches':43,'prevalidation_rejections':62,'valid_rows':361,'intentionally_unsafe_batches':3,'intentionally_unsafe_rows':132},'COMPLETE_NATIVE_AND_POSTREVIEW_PASS'),
    ('native_N2_exact_head_189_actual','native_n2_exact_head_interop_preparation/recovered_exact_bytes/LAUNCH_RESULT.json',{'native_calls':189,'groups':48139,'states':76984,'exact_Q49_forms':144417,'products':7076433,'unsafe_groups_retained':223,'unsafe_states_retained':289},'OBSERVED_PASS_COMPLETE_RAW_RETENTION_GAP')]:
    d=read(path)
    add(stage_id,status,[path],execution_key=d['execution_key'],counts=counts,
        child_wait4_CPU_seconds=d['wait4_usage']['CPU_seconds'],parent_CPU_seconds=d['launcher_own_usage']['CPU_seconds'],
        disjoint_measured_CPU_seconds=d['wait4_usage']['CPU_seconds']+d['launcher_own_usage']['CPU_seconds'],
        wall_seconds=d['launcher_total_wall_seconds'],
        quality_admission=False,production_admission=False,old_key_consumed=True)
new[-2]['commit']='14189152844bc76079a388b9d5e2d9226f03aa48'
post=read('pocket4_audit/native189_recovered_after_tmp_loss/RECOVERED_POSTERIOR_VALUE.json')
new[-1].update(commit='523dcb4127d00f22172cb99e9d60e97056aea321',
    posterior_observed_status=post['review_status'],posterior_CPU_seconds=post['review_CPU_seconds'],
    posterior_files_checked_before_loss=post['actual_files_preserved_and_rehashed'],
    original_raw_outputs_currently_retained=False,worker_original_RESULT_currently_retained=False,
    parent_exact_bytes_recovered=True,old_native_key_will_not_be_replayed=True,
    new_distinct_recovery_validation_not_yet_executed=True,
    retained_evidence_not_full_raw_archive_library_file_id='libfile_fde3_f-f6953948470c8191bf0e8782ceffdd19_8da960a3c0b48191a74898256d846263',
    posterior_recovered_value=pin('pocket4_audit/native189_recovered_after_tmp_loss/RECOVERED_POSTERIOR_VALUE.json'))

add('NDU_current_source_objective_bridge','PURE_MATH_AND_CURRENT_SOURCE_REVIEW_PASS',[
    'owner_inputs/storage_recovery_20261221/library_restored/ndu_original/author/PROOF_AND_SCOPE_ZH.md',
    'owner_inputs/storage_recovery_20261221/library_restored/ndu_original/review/final_delta/INDEPENDENT_FINAL_REVIEW.json'],
    source_main='6007681c4e37a4d99ea03890a670628737e0cb5f',source_files=8,
    new_model_solver_DP_native_training_calls=0,
    fixed_q32_monotone_nonexpansive=True,gamma_contraction_not_claimed=True,
    four_independent_quantization_net_error_units=2,
    unknown_costs_not_zero=True,general_nonlinear_NDU_result_not_claimed=True,
    commit='fb3e706a4086d8b79ca35c250a497c63f621e983',
    complete_archive_library_file_id='libfile_fde3_f-2e067edceccc8191a89c519fa1c2634e_8da960a3c0b48191a74898256d846263')

add('Bellman_potential_shared_parameter_theory_v3','PURE_MATHEMATICAL_DELTA_REVIEW_PASS',[
    'owner_inputs/bellman_potential_v3_20261221/REVISION_IDENTITY.json',
    'owner_inputs/bellman_potential_v3_20261221/BELLMAN_POTENTIAL_SHARED_PARAMETER_PROGRAM_V3_ZH.md',
    'neuron_audit/bellman_potential_math_review/v3_delta/INDEPENDENT_STATIC_DELTA_REVIEW_ZH.md'],
    new_model_solver_DP_native_training_calls=0,new_actual_potential_constructions=0,
    fixed_nonnegative_additive_DAG_only=True,
    old_v2_exact_text_lost=True,new_v3_not_claimed_as_exact_recovery=True,
    same_baseline_advantages_and_potential_required=True)

add('real_offline_NPZ_source_reconciliation','COMPLETE_SOURCE_RECONCILIATION',[
    'pocket4_audit/offline_npz_qualification/SOURCE_RECONCILIATION_RESULT.json',
    'pocket4_audit/offline_npz_qualification/dataset_immutable_transfer_v1/REASSEMBLY_RESULT.json'],
    source_bars=73992,rows=70612,F32_feature_values=1694688,gaps=3367,
    feature_label_anchor_mismatches=0,new_model_training_calls=0,
    new_declared_split={'train':55652,'validation':5731,'test':9216,'boundary_removed':13},
    historical_fold14_checkpoint_recovered=False,new_baseline_identity_required=True,
    split_original_raw_preservation_being_reconciled_after_tmp_loss=True)

capacity_path='pocket4_audit/offline_npz_qualification/recovered_after_tmp_loss/private_cpu_capacity/collected/CAPACITY_RESULT.json'
d=read(capacity_path)
add('Tiny7_private_Colab_CPU_capacity_v1',d['status'],[capacity_path],
    execution_key=d['key'],counts=d['counts'],CPU_seconds=d['CPU_seconds'],wall_seconds=d['wall_seconds'],
    actual_rlimits=d['actual_rlimits'],VmPeak_kB=752508,VmHWM_kB=381056,reserve_bytes=33554432,
    actual_dataset_rows_read=0,real_model_candidates=0,actual_model_training_steps=0,
    full_workload_observed_not_formal_runtime_bound=True,
    original_resource_profile_unchanged=True,
    complete_archive_library_file_id='libfile_fde3_f-c7fbe775c7f081918096db53272ab2c9_8da960a3c0b48191a74898256d846263')

add('pocket4_light_status_1006_EST','READ_ONLY_CURRENT_STATUS_OBSERVATION',[
    'pocket4_audit/status_refresh_20261221_1006_EST/REPORT_ZH.md'],
    observation_time_EST='2026-12-21 10:06',candidate_directories=116,selected_unavailable_inputs=24,
    last_quote_date='2026-11-04',three_original_guards_active=True,
    latest_selected_PSI_avg60=0.00,earlier_admission_rejection_not_same_time=True,
    followup_known_PID_direct_children_empty_at_EST='2026-12-21 10:18',
    new_model_weight_reads=0,new_training=0,live_service_changes=0)

ledger['stages'].extend(new)
for ident, path, cpu, scope in [
    ('native_owner_actual4_R3_e6_cached_quality','native_projection_r4_owner_preparation/actual_received/extracted/execution_v1/LAUNCH_RESULT.json',4.570033184,'actual4_projections_budget_patch_restore_with_cached_negative_quality'),
    ('native_owner_host6_synthetic_controls','native_projection_r4_owner_preparation/host_received/host_execution_v1/LAUNCH_RESULT.json',None,'synthetic_host_descriptor_controls_only')]:
    item={'id':ident,'status':'COMPLETE_FUNCTIONAL_AND_INTEROP_NOT_QUALITY_UPGRADE','source':pin(path),'scope':scope,'new_Actor_calls':0,'new_DP':0,'production_admission':False,'commit':'2ff6fea50a805b452561c8963ee9cc9d1e364313'}
    if cpu is not None:item['disjoint_measured_CPU_seconds']=cpu
    else:item.update(observed_child_CPU_seconds=0.348727,parent_CPU_seconds=None,unknown_parent_cost_not_zero=True)
    assert ident not in {v['id']for v in ledger['stages']}
    ledger['stages'].append(item)
ledger['integration'].update(
    current_runtime_integration_commit='523dcb4127d00f22172cb99e9d60e97056aea321',
    current_runtime_integration_tree='df02475011801610d24befe316d9c1781d6ff080',
    current_runtime_repair_commit='9c050d98d7c74ee3416d4a978041f3a335ef48ad',
    current_neuron_branch_commit='d6fa32cd2bff56369eae1d8077f000a898fc5f9a',
    current_B49_branch_commit='ab29b35dd4da3052207fc9d11a27ef377a2a9403',
    current_summary_parent_commit='fb3e706a4086d8b79ca35c250a497c63f621e983',
    six_file_lint_overlay_already_published=True,
    four_file_lint_overlay_already_published=True,
    final_eight_gate_matrix_passed=True,
    native_189_original_raw_retention_complete=False)
ledger['pending']=[
    'Complete N3 independent posterior and full originals Library/Git publication; original failures remain',
    'Actual frozen Tiny7 historical-data baseline plus matched residual ridge/Adam head comparison',
    'Native189 distinct retention-recovery validation with durable complete raw outputs',
    'Separate seven-class Tiny7 exact native head ABI and actual checkpoint interoperation',
    'Same-baseline Bellman-potential saved-data validation and bounded joint B49/Q147 parameter candidate',
    'Candidate quality through all original protections and actual end-to-end value requirements',
    'General NDU objective/units/cost contract and conditional owner generation rollback integration',
    'Independent future evaluation, still-isolated Fresh6, trustworthy order terminal evidence and original recovery gates'
]
ledger['status']='active_research_actual_results_with_explicit_quality_and_retention_failures'
ledger['accounting'].append('Observed execution/postreview success and present raw artifact retention are separate statuses; new recovery validation must have a distinct identity and cost.')
ledger['assembly']={'schema':'hepta.wsp.existing-results-only-assembly.v5','new_model_solver_training_native_calls':0,'stage_count':len(ledger['stages']),'historical_stage_records_preserved':True,'runtime_previous_running_observation_preserved':True}
HERE.mkdir(exist_ok=True)
(HERE/'LEDGER_DRAFT.json').write_text(json.dumps(ledger,ensure_ascii=False,indent=2)+'\n')
(HERE/'ASSEMBLY_SOURCE_PINS.json').write_text(json.dumps({'sources':SOURCES,'new_scientific_calls':0},ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'old_stages':44,'new_stages':len(ledger['stages'])-44,'total_stages':len(ledger['stages']),'source_files_read_or_pinned':len(SOURCES),'new_scientific_calls':0},indent=2))
