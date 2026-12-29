"""Independent aggregation of existing capture labels and native phases."""
from collections import Counter
from reader_io import require, same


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


CURRENT={'complete_N2_forwards': 1, 'actual_rows': 2, 'actual_root_initializations': 2, 'initial_forwards': 2, 'common_original_actuator_calls': 8, 'actual_active_children': 16, 'active_candidate_calls': 16, 'actual_physical_ticks': 256, 'actual_readout_head_pairs': 18, 'actual_actor_feature_calls': 16, 'actual_event_law_calls': 16, 'critic_forwards': 2, 'policy_forwards': 2, 'terminal_provider_calls': 18, 'CE_cells': 47, 'raw_CE_calls': 94, 'event_log_rows': 8, 'center_active_contexts': 16, 'active_candidate_raw_pullbacks': 80, 'active_readout_pullbacks': 80, 'common_candidate_raw_pullbacks': 40, 'root_readout_pullbacks': 10, 'physical_trace_pullbacks': 80, 'initial_pullbacks': 10, 'input_pullbacks': 10, 'critic_pullbacks': 10, 'event_law_pullbacks': 40, 'fixed_FD_comparisons': 0, 'native_command_HELLO': 1, 'native_command_LINEARIZE': 8, 'native_command_VJP': 8, 'native_command_QUIT': 1, 'native_callbacks': 71, 'hard_bundles': 18, 'hard_rewards': 18, 'codec_serialize': 72, 'codec_decode': 144, 'codec_visible': 144, 'surrogate_terminal_calls': 0, 'candidate_proposals': 0, 'endpoint_target_releases': 1}
TRIAL={'complete_N2_forwards': 1, 'actual_rows': 2, 'actual_root_initializations': 2, 'initial_forwards': 2, 'common_original_actuator_calls': 8, 'actual_active_children': 16, 'active_candidate_calls': 16, 'actual_physical_ticks': 256, 'actual_readout_head_pairs': 18, 'actual_actor_feature_calls': 16, 'actual_event_law_calls': 16, 'critic_forwards': 2, 'policy_forwards': 2, 'terminal_provider_calls': 18, 'CE_cells': 47, 'raw_CE_calls': 94, 'event_log_rows': 8, 'active_candidate_raw_pullbacks': 0, 'root_readout_pullbacks': 0, 'physical_trace_pullbacks': 0, 'native_command_HELLO': 1, 'native_command_LINEARIZE': 8, 'native_command_VJP': 0, 'native_command_QUIT': 1, 'native_callbacks': 39, 'hard_bundles': 18, 'hard_rewards': 18, 'codec_serialize': 72, 'codec_decode': 144, 'codec_visible': 144, 'surrogate_terminal_calls': 0, 'endpoint_target_releases': 1}

def verify(ret,result,live):
    counts=Counter()
    for seq,e in ret.entries.items():
        counts.update(keys(e['label'],ret.value(seq) if e['label']=='gc.native_callback' else None))
    expected=CURRENT if live else TRIAL
    actual={k:counts.get(k,0) for k in expected}
    require(actual==expected and not any(k not in expected and v for k,v in counts.items()),
            'Independent complete endpoint label/native count and no extra scientific work')
    require(same(result['actual_counts'],{'passed':True,'expected':expected,'actual':actual,
        'scope':'declared function returns and native command originals, not machine instructions'})
        and result['native_commands']==(18 if live else 10) and result['native_complete'] is True,
        'Original endpoint count gate and actual terminal native lifecycle')
    require(len(ret.series('iw.projection.linear.return'))==8 and len(ret.series('iw.projection.pool.return'))==8
        and len(ret.series('iw.projection.shared_J_vjp.return'))==int(live),
        'Eight fresh shared-W Linear/pools; only current scopes have one shared VJP')
    return {'actual':actual,'logical_captures':len(ret.entries), 'projection_Linear':8,'projection_pool':8,
            'shared_J_VJP':int(live),'reader_new_scientific_calls':0}
