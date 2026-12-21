"""One already stored N2 checkpoint, one original-profile fixed177 evaluation."""
from value_io import need

KEY='wsp4f65-n2-original-profile-actual-value177-20261221-v1'
CANDIDATE_SHA='b34630c5a9aada30226d6f23d2389e2e5a680feaa3389022e2e7ae2c80c8dc6b'
N2_KEY='wsp4f65-n1-terminal-native-storage-fullsafe-20261221-v1'
E6_KEY='wsp601614-support1-actual-value-fixed177-20261220-v1'
THREAD_ENV=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS',
            'VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')
PROFILE_FIELDS=('python','python_executable','numpy','byteorder','pointer_bits','machine','uname',
                'FE_TONEAREST','numpy_core','numerical_libraries','thread_environment')
EXPECTED={
 'restored_old_membership_states':13452,'restored_new_membership_states':7140,
 'restored_old_group_records':8202,'restored_new_witness_records':4448,
 'Actor_started':76984,'Actor_returned':76984,'Actor_completed':76984,'actual_Actor_instances':1,
 'actual_argmax_started':177,'actual_argmax_completed':177,'actual_argmax_rows':76984,
 'observed_H48_rows':76984,'observed_H48_bytes':29561856,
 'same_call_H48_artifact_identity_checks':177,'fixed_terminal_projection_identity_checks':177,
 'fixed_nonQ_output_word_comparisons':3618248,'fixed_nonQ_output_word_mismatches':0,
 'old_forward_files_read':531,'old_forward_bytes_bound':92380800,'old_action_rows_read':230952,
 'old_exact_value_fraction_parses':461904,'e6_exact_value_fraction_parses':153968,
 'historical49_value_fraction_parses':109272,'paired_exact_value_difference_rows':725144,
 'e6_saved_action_rows_read':76984,'e6_value_files_read':354,'group_join_rows':76984,
 'actual_group_first_actions':48139,'actual_group_repeat_consistency_checks':28845,
 'actual_row_safe_membership_checks':76984,'actual_group_safe_membership_checks':48139,
 'N2_exact_action_row_comparisons':76984,'N2_exact_group_action_comparisons':48139,
 'retained_path_edge_identity_checks':11,'DP_started':354,'DP_completed':354,
 'fresh_value_passes':354,'fresh_value_updates':153968,'law_graphs_validated':354,
 'all_action_edges_validated':166956,'actual_model_F64_word_bindings':4324,
 'candidate_complete_nonQ_literal_bindings':1,'candidate_original_F32_word_lift_checks':147,
 'candidate_Q147_json_lift_word_checks':147,'candidate_model_JSON_parses':1,'reference_model_JSON_parses':1,
 'original_Actor_AST_loads':1,'original_exact_value_core_loads':1,
 'transient_Z48_snapshots_from_completed_rows':76984,'prior_argmin_started':153968,'prior_argmin_completed':153968,
 'prior_linspace_started':76984,'prior_linspace_completed':76984,'clip_started':76984,'clip_completed':76984,
 'exp_started':76984,'exp_completed':76984,'hidden_tanh_started':76984,'hidden_tanh_completed':76984,
 **{k:0 for k in ('old_Actor_calls','old_DP_calls','old_argmax_calls','new_RN','new_checkpoints','solver_calls',
                  'training_steps','native_calls','candidate_selection','new_worlds','new_labels','new_advantage_rows')}
}

def validate_protocol(p):
    need(type(p) is dict and p.get('scientific_key')==KEY and p.get('review_complete') is True,
         'exact reviewed N3 scientific identity')
    need(p.get('automatic_retry') is False and p.get('candidate_selection') is False,
         'no retry or second candidate')
    need(p['candidate_inputs']['checkpoint']['sha256']==CANDIDATE_SHA,'the sole existing stored checkpoint')
    need(p['support']=={'worlds':177,'states':76984,'law_names':['independent','learned'],
         'all_exposed':True,'Fresh6_read':False,'blind_data_read':False,'law_is_candidate_own_claimed':False},
         'unchanged exposed fixed support')
    need(p['expected_counts']==EXPECTED,'complete frozen accounting contract')
    l=p['limits']
    need(l['CPU_soft_hard_seconds']==[45,46] and l['CPU_affinity']==[0]
         and l['address_space_bytes']==1073741824 and l['file_bytes']==4194304,
         'original scientific resource ABI')
    need(l['worker_process_cpu_stop_seconds']==42 and l['worker_wall_stop_seconds']==450
         and l['parent_wall_timeout_seconds']==480 and l['TERM_grace_seconds']==2 and l['KILL_reap_seconds']==5,
         'bounded CPU and separately accounted wall escalation')
    need(l['child_output_bytes']==201326592 and l['prelaunch_free_bytes']==268435456,
         'retention and space admission fixed')
    need(p['quality']['scientific_completion_is_deployment_admission'] is False
         and p['quality']['N2_exact_fullsafe_failure_retained'] is True,'diagnostic-only completion')
    need(p['profile_fields_before_model_or_world']==list(PROFILE_FIELDS),'original numeric profile fields')

def counts_valid(counts):
    need(type(counts) is dict and all(type(x) is int and x>=0 for x in counts.values()),'integer count schema')
    need(set(counts)==set(EXPECTED),'exact frozen counter namespace')
    need(all(type(counts.get(k)) is int and counts[k]==v for k,v in EXPECTED.items()),'all exact workload counts')
    for key,val in counts.items():
        if key.endswith('_started'):
            need(counts.get(key[:-8]+'_completed')==val,'unmatched operation '+key)
    return True
