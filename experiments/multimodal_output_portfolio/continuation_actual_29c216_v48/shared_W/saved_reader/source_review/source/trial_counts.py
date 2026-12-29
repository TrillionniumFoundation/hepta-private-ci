"""Independent aggregation of existing capture labels and native phases."""
from collections import Counter
from reader_io import require, same

EXPECTED={'complete_N2_forwards':1,'actual_rows':2,'actual_root_initializations':2,
 'initial_forwards':2,'common_original_actuator_calls':8,'actual_active_children':16,
 'active_candidate_calls':16,'actual_physical_ticks':256,'actual_readout_head_pairs':18,
 'actual_actor_feature_calls':16,'actual_event_law_calls':16,'critic_forwards':2,
 'policy_forwards':2,'terminal_provider_calls':18,'CE_cells':47,'raw_CE_calls':94,
 'event_log_rows':8,'active_candidate_raw_pullbacks':0,'root_readout_pullbacks':0,
 'physical_trace_pullbacks':0,'native_command_HELLO':1,'native_command_LINEARIZE':8,
 'native_command_VJP':0,'native_command_QUIT':1,'native_callbacks':39,'hard_bundles':18,
 'hard_rewards':18,'codec_serialize':72,'codec_decode':152,'codec_visible':144,
 'surrogate_terminal_calls':0,'endpoint_target_releases':1}

DIRECT={'gc.complete_row_index':'actual_rows','active.forward.return':'actual_active_children',
 'modal.input:return':'actual_root_initializations','modal.initial:return':'initial_forwards',
 'modal.actuator:return':'common_original_actuator_calls','modal.composed:return':'actual_readout_head_pairs',
 'gc.kernel_features:return':'actual_actor_feature_calls','gc.event_law:return':'actual_event_law_calls',
 'gc.visible_critic:return':'critic_forwards','gc.visible_policy:return':'policy_forwards',
 'gc.complete_case':'complete_N2_forwards','gh.generated_endpoint':'complete_N2_forwards',
 'gh.actual_emit:return':'hard_bundles','gh.actual_hard_reward:return':'hard_rewards',
 'codec.serialize:return':'codec_serialize','codec.decode:return':'codec_decode',
 'codec.visible:return':'codec_visible','gh.surrogate_terminal.return':'surrogate_terminal_calls',
 'gh.proposal.return':'candidate_proposals','gh.target_cache.return':'endpoint_target_releases'}


def keys(label,value):
    found=[]
    if label in DIRECT: found.append(DIRECT[label])
    conditions=(
      (label.startswith('active.candidate.') and label.endswith('.return'),'active_candidate_calls'),
      (label.startswith('gc.q_step.') and label.endswith(':return'),'actual_physical_ticks'),
      (label.startswith('gc.terminal.') and label.endswith('.return'),'terminal_provider_calls'),
      (label.startswith('gc.') and label.endswith(('.raw.return','.zero.return')),'raw_CE_calls'),
      (label.startswith('gc.') and label.endswith('.cell.return'),'CE_cells'),
      (label.startswith('gc.event_log_words.') and label.endswith('.return'),'event_log_rows'),
      (label=='gc.active_batch.complete','center_active_contexts'),
      (label.startswith('gc.active_batch.') and label.endswith('.candidate_raw.return'),'active_candidate_raw_pullbacks'),
      (label.startswith('gc.active_batch.') and label.endswith('.once_child_readout.return'),'active_readout_pullbacks'),
      ('.common_raw_candidate.' in label and label.endswith('.return'),'common_candidate_raw_pullbacks'),
      (label.startswith('gc.') and '.kernel_vjp.' in label and label.endswith('.return'),'event_law_pullbacks'),
      (label.startswith('gc.fixed_fd.') and label.endswith('.return'),'fixed_FD_comparisons'))
    for condition,key in conditions:
        if condition: found.append(key)
    for suffix,key in (('.once_root_readout.return','root_readout_pullbacks'),
        ('.actual_trace.return','physical_trace_pullbacks'),('.once_initial.return','initial_pullbacks'),
        ('.once_input.return','input_pullbacks'),('.critic_vjp.return','critic_pullbacks')):
        if label.startswith('gc.') and label.endswith(suffix): found.append(key)
    if label=='gc.native_callback':
        found.append('native_callbacks')
        if value['operation']=='native_numeric' and value['phase']=='returned':
            found.append('native_command_'+value['command'])
    return found


def verify(ret,result):
    snap_seq=ret.series('sw.trial.complete_counts_before_check',1)[0]
    counts=Counter(); labels=Counter(); prefix_counts=None; prefix_labels=None
    for seq,e in ret.entries.items():
        if seq==snap_seq: prefix_counts=dict(counts); prefix_labels=dict(labels)
        label=e['label']; value=ret.value(seq) if label=='gc.native_callback' else None
        counts.update(keys(label,value)); labels.update((label,))
    snapshot=ret.value(snap_seq)
    require(snapshot=={'operator_returns_observed_before_ACK':prefix_counts,
        'complete_durable_returns':prefix_counts,'label_occurrences':prefix_labels,
        'a_failed_ACK_is_not_a_successful_durable_return':True},
        'Independently counted exact completed prefix, before its own snapshot')
    actual={k:counts.get(k,0) for k in EXPECTED}
    require(actual==EXPECTED and result['actual_counts']=={
        'passed':True,'expected':EXPECTED,'actual':actual,
        'scope':'declared function returns and native command originals, not machine instructions'},
        'All fixed actual capture/codec/native counts, independently aggregated')
    require(not any(k not in EXPECTED and v for k,v in counts.items()),
            'No extra proposal/gradient/FD/native command beyond the declared TRIAL')
    require(result['native_commands']==10 and result['native_contexts']==8
            and result['native_terminal_complete'] is True and result['optimizer_calls_here']==0,
            'Actual terminal command and optimizer scope')
    return {'actual':actual,'logical_capture_count':len(ret.entries),
            'declared_function_returns_not_machine_instructions':True,
            'new_operations_performed_by_reader':0}
