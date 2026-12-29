"""Read saved controls and scalar words only. No model/NumPy/FD/large-frame execution."""
from pathlib import Path
from fractions import Fraction
from collections import Counter
import hashlib
import json
import math

ROOT=Path(__file__).resolve().parent
O=ROOT/'originals'
S=ROOT.parent/'dense_profile_v4'
checks=[]
def need(ok,name):
    checks.append({'name':name,'passed':bool(ok)})
    if not ok: raise AssertionError(name)
def read(name):
    def pairs(rows):
        result={}
        for k,v in rows:
            if k in result: raise ValueError('Duplicate key '+k)
            result[k]=v
        return result
    return json.loads((O/name).read_bytes(),object_pairs_hook=pairs,
                      parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def record(path):
    raw=path.read_bytes()
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def rational(x):
    q=Fraction(x)
    return {'numerator_decimal':str(q.numerator),'denominator_decimal':str(q.denominator)}
def write(name,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with (ROOT/name).open('xb') as f:f.write(raw)
    return {'name':name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

r=read('science/RESULT.json');p=read('science/PROCESS.json')
counts=read('science/ACTUAL_COUNTS.json')['counts']
idx=read('science/FINAL_CALL_INDEX.original.json')
close=read('science/records/GROUP_CLOSE.json')
checkpoint=read('science/records/READBACK_CHECKPOINT.json')
t=read('science/STORAGE_TIMING.original.json')
outer=read('OUTER_RECEIPT.original.json');receipt=read('science.RECEIPT.json')
child=read('CHILD_PROCESS.original.json');status=read('NORMAL_STATUS.original.json')
logs=read('NORMAL_LOGS.original.json')
protocol=json.loads((S/'frozen_source/PROTOCOL.json').read_bytes())
manifest=read('source/SOURCE_MANIFEST.json');exec_manifest=read('executor/EXECUTOR_MANIFEST.json')
need(status['job_id']==logs['job_id']=='1a2b4bf8c35-d253-364fe','normal_same_job')
need(status['state']=='succeeded' and status['exit_code']==0 and not status['timed_out']
     and status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed'],'normal_terminal')
for stream in ('stdout','stderr'):
    q=logs[stream];b=bytes.fromhex(q['bytes_hex'])
    need(q['offset']==0 and q['eof'] and q['next_offset']==q['size']==len(b)
         and b.decode()==q['text'] and status['log_bytes'][stream]=={'seen':len(b),'stored':len(b)}
         and status['log_synced'][stream] and not status['log_truncated'][stream]
         and status['log_errors'][stream] is None,'normal_full_'+stream)
need(len(bytes.fromhex(logs['stdout']['bytes_hex']))==740 and logs['stderr']['size']==0,'normal_stream_sizes')
need(json.loads(logs['stdout']['text'])==outer,'normal_stdout_matches_receipt')
need(child['exit_code']==0 and not child['timed_out'],'child_exit0')
for stream in ('stdout','stderr'):
    need(record(O/(stream+'.original'))==child[stream],'child_stream_'+stream)
need(p['status']=='PASSED' and p['science_returned_passed'] and p['error'] is None
     and p['finalization_errors']==[],'science_process_success')
for name,v in [('outer',outer),('science',receipt)]:
    a=v['archive']
    need(v['passed'] and not v['finalization_errors'] and a['preservation_passed']
         and a['within_fixed_cap'] and a['full_member_sha_and_eof_crc_checked']
         and not a['errors'],name+'_archive_producer_gate')
need(r['published_commit']=='70d061b24a41567eb1bb2c2b94b40e8885810463'
     and r['source_manifest_sha256']==record(O/'source/SOURCE_MANIFEST.json')['sha256']
     and r['input_binding']==record(O/'INPUT_BINDING.original.json'),'result_source_input_binding')
need(r['schema']=='hepta.initial-law.fulltree-linear-qualification.v4' and r['passed'],'result_schema_success')
expected={'dynamic_complete_trees':9,'static_complete_trees':1,'complete_tree_VJPs':2,
          'finite_difference_comparisons':4,'parameter_blocks':22,'parameter_words':2056135,
          'forward_batched_ticks':2880,'forward_row_ticks':5760,
          'reverse_batched_ticks_from_complete_trace_sweeps':320,'unique_root_reverses':2,
          'complete_edge_reverse_sweeps':20,'negative_exact_input_type_guards':2,
          'uncalibrated_tariff_rejections':4,'new_C0_or_hard_score_calls':0,
          'new_bank_or_private_target_reads':0,'new_foundation_or_codec_calls':0,'training_updates':0}
need(all(r[k]==v for k,v in expected.items()),'fixed_matrix_and_scope')
need(r['actual_call_totals']==protocol['expected_actual_call_totals'],'all_operation_totals')
need(counts==p['actual_counts']==idx['counts'],'final_count_three_controls_equal')
need(counts['actual_returned_calls']==counts['recorded_return_calls']==counts['durable_return_calls']==3868,'returned_recorded_durable_counts')
need(all(not counts[k] for k in ('pending_return_ids','actual_returned_without_complete_capture_ids','open_call_ids','logging_errors')),'no_unknown_or_pending_returns')
ids=idx['actual_returned_ids']
need(ids==idx['recorded_ids']==idx['durable_ids'] and len(ids)==len(set(ids))==3868
     and ids==sorted(ids) and all(type(x) is int and x>0 for x in ids),'full_exact_ID_sequence_convergence')
need(sorted(map(int,idx['calls']))==ids and all(str(int(k))==k for k in idx['calls']),'canonical_call_index_keys')
roles=Counter();sequences=[];parents=Counter()
for sid,row in idx['calls'].items():
    need(row['recorded'] is True and row['durable'] is True
         and row['capture']=='call_%06d_return'%int(sid),'call_'+sid+'_durable_identity')
    roles[row['phase']+':'+row['operation']]+=1;sequences.append(row['frame_sequence'])
    if row['parent'] is not None:
        need(row['parent'] in ids and row['parent']<int(sid),'call_'+sid+'_parent')
        parents[row['parent']]+=1
need(dict(roles)==counts['recorded_by_role']==counts['retained_by_role'],'all_role_histograms')
need(len(sequences)==len(set(sequences)) and min(sequences)>0 and max(sequences)<=7818,'unique_return_frame_sequences')
need(sum(x['requested'] for x in counts['calls'].values())==3872
     and sum(x['attempted'] for x in counts['calls'].values())==3872
     and sum(x['failed'] for x in counts['calls'].values())==4
     and sum(x['refused_before_call'] for x in counts['calls'].values())==0,'actual_failures_are_four_tariff_refusals')

def group_gate(marker,last_frames,last_bytes):
    need(marker['storage_failed'] is False and marker['error'] is None,'marker_no_storage_failure_'+str(last_frames))
    offset=8;frame=1;oversized=0;reasons=Counter()
    for n,g in enumerate(marker['groups'],1):
        need(g['group_sequence']==n and g['offset']==offset and g['first_frame']==frame
             and g['last_frame']==frame+g['frame_count']-1 and 0<g['frame_count']<=32,'group_continuity_%s_%s'%(last_frames,n))
        if g['oversized_singleton']:
            oversized+=1;need(g['frame_count']==1 and (8<<20)<g['bytes']<=(64<<20),'oversized_singleton_%s_%s'%(last_frames,n))
        else:need(g['bytes']<=8<<20,'bounded_group_%s_%s'%(last_frames,n))
        offset+=g['bytes'];frame+=g['frame_count'];reasons[g['reason']]+=1
    f=marker['frontier']
    need(offset==last_bytes==f['durable_bytes']==f['append_bytes']
         and frame-1==last_frames==f['durable_frames']==f['completed_frames']
         and not f['poisoned'] and f['open_frame'] is None and not f['pending_complete_frames'],'group_complete_frontier_'+str(last_frames))
    return {'groups':len(marker['groups']),'oversized_singletons':oversized,'reasons':dict(reasons)}
group_summary=group_gate(close,7818,678588331)
checkpoint_summary=group_gate(checkpoint,7815,677739993)
need(close['status']=='ACKNOWLEDGED_COMPLETE' and close['frontier']['closed']
     and close['captures_recorded']==close['captures_durable']==4907
     and close['events_recorded']==close['events_durable']==2911
     and close['pending_array_cache_entries']==0 and close['pending_content_records']==0
     and close['pending_capture_names']==[],'final_close_complete')
need(close['groups'][:len(checkpoint['groups'])]==checkpoint['groups'],'checkpoint_is_exact_closed_group_prefix')
need(t['group_frontier']==close['frontier'] and t['frames_acknowledged']==7818
     and not t['store_failed'] and not t['writer_poisoned'],'timing_final_frontier')

need(read('SOURCE_AFTER.json')=={'science':manifest['files'],'executor':exec_manifest['files'],'unchanged':True},'outer_source_after_matches_manifest')
need(read('science/SOURCE_AFTER.json')=={'files':manifest['files'],'unchanged':True},'science_source_after_matches_manifest')
for folder,mf in [('frozen_source',manifest),('executor',exec_manifest)]:
    for name,pin in mf['files'].items():need(record(S/folder/name)==pin,'local_frozen_'+folder+'/'+name)
manifest_subset_counts={}
for name in ('FILE_MANIFEST.json','science/FILE_MANIFEST.json'):
    mf=read(name);need(mf['inventory_errors']==[],name+'_inventory_clean');parent=(O/name).parent;checked=0
    for rel,pin in mf['files'].items():
        file=parent/rel
        if file.is_file():need(record(file)==pin,'original_manifest_'+name+'/'+rel);checked+=1
    manifest_subset_counts[name]=checked
need(read('science/FILE_MANIFEST.json')['files']['records/RETURNS.frames']=={k:close['file'][k] for k in ('bytes','sha256')},'close_frame_identity_in_manifest')
need(read('science/STORAGE_COUNTS_RETURN_BEFORE_ASSERT.json')['actual']==protocol['recording_success_counts'],'storage_contract')
need(read('science/ENVIRONMENT_AFTER.json')['all_bound_to_original_or_explicit_three'] is True,'final_environment_identity')
fd=[];critic_summaries=[];critics=[('base',r['base_critic']),('static',r['static_critic'])]
for row,planned in zip(r['fd_rows'],protocol['FD_cases']):
    a=row['analytic'];h=row['h'];plus=row['plus']['value'];minus=row['minus']['value']
    observed=(plus-minus)/(2*h);err=abs(observed-a);tol=r['atol']+r['rtol']*max(abs(observed),abs(a))
    need(row['direction']==planned['direction'] and h==planned['h'] and row['passed']
         and observed==row['central_difference'] and err==row['absolute_error']
         and tol==row['tolerance'] and err/tol==row['scaled_error'] and err<=tol,'saved_FD_'+row['case'])
    exact=(Fraction(plus)-Fraction(minus))/(2*Fraction(h));exact_error=abs(exact-Fraction(a))
    fd.append({'case':row['case'],'direction':row['direction'],'h':h,'h_hex':h.hex(),
        'analytic':a,'analytic_hex':a.hex(),'plus':plus,'plus_hex':plus.hex(),'minus':minus,'minus_hex':minus.hex(),
        'F64_central_difference':observed,'F64_absolute_error':err,'tolerance':tol,'scaled_error':err/tol,
        'exact_saved_word_central_difference':rational(exact),'exact_saved_word_error_against_saved_AD':rational(exact_error),
        'exact_error_display':float(exact_error),'passed':True})
    critics.extend([(row['case']+'_plus',row['plus']),(row['case']+'_minus',row['minus'])])
need([x['case'] for x in fd]==protocol['FD_names'],'fixed_ordered_FD_names')
for name,c in critics:
    rows=c['components'];expected_components=9 if name=='static' else 199
    need(len(rows)==c['dot_blocks']==expected_components and c['fixed_linear_critic']
         and c['new_NDU_CE_or_codec_evaluation'] is False,'critic_count_'+name)
    vals=[z['value'] for z in rows];exact=sum(map(Fraction,vals),Fraction())
    need(all(math.isfinite(x) for x in vals) and math.fsum(vals)==c['value'] and float(exact)==c['value'],'saved_component_sum_'+name)
    byblock=Counter(z['block'] for z in rows)
    expected_blocks={**{'head_'+str(k):1 if name=='static' else 21 for k in range(4)},
        **{k:1 if name=='static' else 21 for k in ('actor_logits','boundary','active','age','escape')}}
    if name!='static':expected_blocks.update(innovation_1=5,innovation_2=5)
    need(dict(byblock)==expected_blocks,'all_node_blocks_'+name)
    need(all(z['value']==0 for z in rows if z['block']=='actor_logits' and (name=='static' or len(z['path'])==2)),'forced_actor_zero_'+name)
    critic_summaries.append({'case':name,'components':len(rows),'block_counts':dict(byblock),'saved_sum':c['value'],'exact_sum':rational(exact)})
notes=r['fd_rows'][0]['direction_note'];contrib=r['fd_rows'][0]['joint_analytic_block_contributions']
parameter_notes={k:v for k,v in notes.items() if k!='embedding_tangent'}
need(len(parameter_notes)==22 and sum(x['word_count'] for x in parameter_notes.values())==2056135,'all_22_words')
need(all(x['nonzero_coordinates']>0 and x['word_count']==x['nonzero_coordinates']+x['box_face_coordinates_held'] for x in parameter_notes.values()),'each_block_exercised')
need(set(contrib)==set(notes) and len(contrib)==23 and math.fsum(contrib.values())==fd[0]['analytic']
     and r['fd_rows'][1]['joint_analytic_block_contributions']==contrib,'23_saved_contributions')
need(contrib['embedding_tangent']==fd[2]['analytic']==fd[3]['analytic'],'same_embedding_direction')
need(r['dynamic_reverse']['complete_edge_reverse_sweeps']==20 and r['static_reverse']['complete_edge_reverse_sweeps']==0
     and all(r[k]['initial_reverse_sweeps']==1 and r[k]['full_state_carry'] for k in ('dynamic_reverse','static_reverse')),'full_carry_unique_root')
need(all(r['static_zero_checks'].values()),'static_zeros_for_fixed_seeds')
need(r['type_refusals']['negative_guard_calls']==2 and r['type_refusals']['new_forward_calls']==0
     and r['type_refusals']['new_pullback_calls']==0 and not r['type_refusals']['seals_recomputed'],'zero_forward_type_refusals')
need(len(r['tariff_refusals'])==4 and all(x['passed'] and x['returned'] is None
     and x['error']=={'type':'ValueError','message':'Initial-field tariff is uncalibrated; numerical research only'} for x in r['tariff_refusals']),'four_exact_tariff_refusals')
readback_rows=[]
for row in r['readbacks']:
    m=row['manifest'];call=m['computation_returned'];sid=str(call['id']);ir=idx['calls'][sid]
    need(row['capture']==m['name']==ir['capture'] and m['frame_sequence']==ir['frame_sequence']
         and m['durability_checkpoint']=={'name':'READBACK_CHECKPOINT.json',**record(O/'science/records/READBACK_CHECKPOINT.json'),
             'schema':'hepta.pure-group-readback-checkpoint.v4'},'typed_binding_'+sid)
    need(m['frame']['offset']+m['frame']['bytes']<=checkpoint['file']['bytes'],'typed_extent_'+sid)
    readback_rows.append({'capture':row['capture'],'operation':call['operation'],'phase':call['phase'],
        'case':call['case'],'id':call['id'],'parent':call['parent'],'frame_sequence':m['frame_sequence'],
        'arrays':row['arrays'],'array_objects':m['array_objects'],'byte_objects':row['byte_objects'],
        'call_inclusive_wall_seconds':call['elapsed_seconds'],
        'capture_precommit_wall_seconds':m['capture_before_commit_wall_seconds'],
        'capture_precommit_CPU_seconds':m['capture_before_commit_process_cpu_seconds']})
need(len(readback_rows)==16 and Counter(x['operation'] for x in readback_rows)=={'fixture_load':1,'directions':1,'critic_build':2,'tree_pullback':2,'tree_forward':10},'sixteen_typed_return_controls')
need(all(x['arrays']==24 for x in readback_rows if x['operation']=='tree_pullback'),'VJP_22_blocks_and_two_input_arrays')
v3=json.loads((ROOT.parent/'diagnostic_contract_v1/V3_SAVED_SCALARS.json').read_bytes())
cpu=p['self_user_cpu']+p['self_system_cpu'];sync=t['frame_operations']['group_fsync']['wall_seconds'];back=t['frame_operations']['group_readback_and_hash']['wall_seconds']
perf={'work_until_return_seconds':r['work_wall_seconds'],'science_before_archive_wall_seconds':p['wall_before_archive'],
    'science_before_archive_CPU_seconds':cpu,'max_rss_kib':p['max_rss_kib'],
    'science_receipt_wall_seconds':receipt['total_wall_seconds'],'child_wait_wall_seconds':child['wall_seconds'],
    'outer_total_wall_seconds':outer['total_wall_seconds'],
    'science_archive_interval_including_control_writes_seconds':receipt['total_wall_seconds']-p['wall_before_archive'],
    'outer_excluding_child_interval_not_pure_ZIP_time_seconds':outer['total_wall_seconds']-child['wall_seconds'],
    'group_sync_plus_readback_seconds':sync+back,'group_sync_plus_readback_share_prearchive':(sync+back)/p['wall_before_archive'],
    'groups':group_summary,'CPU_share_prearchive':cpu/p['wall_before_archive'],
    'fresh_array_hash_seconds':t['array_operations']['fresh_F64_words_and_hash']['wall_seconds'],
    'fresh_array_hash_CPU_seconds':t['array_operations']['fresh_F64_words_and_hash']['cpu_seconds'],
    'NPY_cache_hits':t['array_operations']['npy_cache_hit']['returned'],
    'raw_independent_array_snapshots':t['array_operations']['fresh_F64_words_and_hash']['returned'],
    'top_level_retained_call_timings':readback_rows,
    'timing_scope':'Calls include nested instrumentation. Capture precommit can include earlier group flush. Never add overlapping layers.',
    'cohost_overlap':'Root reports Encoder admission-only failure at about 12 seconds, not entire Dense run. Dense unpinned; Encoder first allowed CPU. CPU quotas do not imply disjoint CPUs.',
    'V3_saved_scalar_reference':v3,
    'remaining_not_identified':['pure kernel time without instrumentation','scheduler versus device wait','outer archive versus validation/control writes','paired no-interference speedup']}
summary={'schema':'runtime-hia.dense-v4.independent-controls-audit.v1','passed':True,'job_id':status['job_id'],
    'source_commit':r['published_commit'],'checks':len(checks),'matrix':expected,
    'counts':{'requested':3872,'attempted':3872,'returned':3868,'failed_expected_tariff':4,'refused':0,
        'recorded':3868,'durable':3868,'captures':4907,'events':2911,'frames':7818,'groups':279},
    'full_ID_comparison':{'all_ids_compared':3868,'actual_recorded_durable_sequences_identical':True,
        'first':ids[0],'last':ids[-1],'all_index_rows_checked':3868,'role_histogram':dict(roles)},
    'FD':fd,'parameter_notes':parameter_notes,'embedding_note':notes['embedding_tangent'],
    'saved_analytic_contributions':contrib,'critic_coverage':critic_summaries,'checkpoint':checkpoint_summary,
    'performance':perf,'evidence_scope':{'control_originals_fully_read_and_hashed':True,'full_final_call_index_read':True,
        'locally_read_original_members_verified_by_manifest':manifest_subset_counts,
        'frame_body_scan_or_array_redecode_in_this_audit':False,'new_model_calls':0,'new_FD_or_tensor_dot_calls':0,
        'new_archive_CRC_scan':False,'archive_SHA_CRC_EOF_inherited_from_successful_frozen_producer':True,
        'direct_encoded_array_word_merge_recomputed_here':False,
        'direct_encoded_merge_evidence':'Successful source-bound qualifier asserts direct and bridge nonzero, same-order merged bars and retained snapshots. This audit does not decode those arrays.',
        'not_claimed':['full Jacobian/Hessian','hard output or C0/NDU quality','calibrated tariff','timing causality or interference-free speedup']}}
summary['max_absolute_FD_error']=max(x['F64_absolute_error'] for x in fd)
summary['max_scaled_FD_error']=max(x['scaled_error'] for x in fd)
write('CHECKS.json',checks);pin=write('AUDIT_RESULT.json',summary)
print(json.dumps({'passed':True,'checks':len(checks),'result':pin,'max_abs':summary['max_absolute_FD_error'],
                  'group_sync_share':perf['group_sync_plus_readback_share_prearchive']},sort_keys=True))
