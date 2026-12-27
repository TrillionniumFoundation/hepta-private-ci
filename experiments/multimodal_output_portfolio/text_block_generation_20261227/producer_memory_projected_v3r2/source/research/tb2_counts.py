"""Frozen successful named matrix. Failure counts are preserved, never padded."""
EXPECTED={
 'cohort_binding_admission':1,'public_file_read':16,'input_packet_admit':2,'embedding_word_conversion':8,
 'original_owner_file':1,'original_owner_members':1,'original_owner_array':23,'original_owner_restore':1,
 'original_kernel_file':1,'original_kernel_members':1,'original_kernel_array':2,'original_kernel_restore':1,
 'new_zero_T_owner':1,'original_static_compose':2,
 'training_text_release':1,'complete_scoring_release':1,'target_descriptor_read':2,
 'target_payload_read':8,'target_decode_entry':8,'finite_text_alignment':12,'text_distance_reference':24,
 'bounded_T_LP_matrix':2,'bounded_T_LP':2,'exact_T_margin_check':2,'new_T_candidate_owner':2,
 'candidate_T_forward':12,'candidate_T_validate':12,'candidate_T_compose':12,'candidate_T_hard_check':12,
 'actual_joint_hard_score':24,'fresh_T_native_C0':8,'T_action_CE':12,'fresh_hard_moment_exp':28,
 'T_moment_log':12,'T_path_CE':12,'T_path_exp':12,'T_context_CE':12,'finite_full_objective_menu':1,
 'codec_memory_admit':8,'codec_serialize':96,'codec_decode':208,'codec_assert_visible':192,
 'codec_corruption_check':24,'codec_quality':96,'codec_joint_quality':24}
for _mode,_n in (('direct_T',2),('paid_state_T',8)):
    for _label in ('missing','input','initial','terminal_state','terminal_composed','block_forward','block_validate','compose','hard_check'):
        EXPECTED['T_'+_mode+'_'+_label]=_n
for _label in ('routing_state','routing_readout','kernel_actor_features','innovation','event_cdf','driven'):
    EXPECTED['T_paid_state_T_'+_label]=8
EXPECTED['T_paid_state_T_physical_tick']=128
NAMED_CALLS=1208
SNAPSHOTS=647
CAPTURES=3063
EVENTS=2
FRAMES=3065
SNAPSHOT_BREAKDOWN={'actual_bindings':1,'local_budget_before_after':532,
 'primitive_complete_generation':10,'explicit_complete_generation':10,
 'initial_seal_payload_graphs_and_certificate':13,'training_text_gate':2,
 'actual_CSR_and_complete_training':4,'candidate_endpoint_complete':12,
 'final_seal_payload_graphs_and_certificate':13,'full_reachable_realization':1,
 'scoring_target_gate':2,'complete_hard_scores':1,'native_original':39,
 'complete_objectives':6,'complete_study':1}

def assert_actual(record):
    if sum(EXPECTED.values())!=NAMED_CALLS or sum(SNAPSHOT_BREAKDOWN.values())!=SNAPSHOTS:
        raise ValueError('Frozen source arithmetic count discrepancy')
    calls=record['calls']
    if set(calls)!={'T_v2:'+key for key in EXPECTED}:raise ValueError('Only the complete fixed named inventory')
    for name,n in EXPECTED.items():
        r=calls['T_v2:'+name]
        if r!={'requested':n,'attempted':n,'returned':n,'failed':0,'refused_before_call':0}:
            raise ValueError('Actual successful count differs: '+name)
    if (record['logging_errors'] or record['open_call_ids'] or record['pending_return_ids']
        or record['actual_returned_without_complete_capture_ids']
        or any(record[k]!=NAMED_CALLS for k in ('actual_returned_calls','recorded_return_calls','durable_return_calls'))):
        raise ValueError('Every actual return must be recorded and durably read back')
    return {'named_calls':NAMED_CALLS,'captures':CAPTURES,'events':EVENTS,'frames':FRAMES,
        'snapshot_breakdown':dict(SNAPSHOT_BREAKDOWN),'actual_record':record}
