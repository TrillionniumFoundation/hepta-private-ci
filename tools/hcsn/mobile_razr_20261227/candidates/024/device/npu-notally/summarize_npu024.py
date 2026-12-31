#!/usr/bin/env python3
"""Summarize exact saved NPU024 task evidence; no phone commands or raw observations exported."""
from pathlib import Path
import hashlib,json,statistics
R=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
D=Path(__file__).resolve().parent
TASK='e0038616d2fe494f88dbb869c61fe230'
GEN='e017e4f6670f4f689cf391352e466e4f'
PREFIX='files/general-app-v1/'+TASK+'/'
MP='files/hcsn-model-runs-v1/'+GEN+'/'
CHECKPOINT='cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced'
def ref(p):
 p=Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read(p,digest):
 p=Path(p);r=ref(p);assert r['sha256']==digest,(str(p),r)
 return json.loads(p.read_text()),r
def save(p,v):
 with p.open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2,sort_keys=True);f.write('\n')
cap,capref=read(R/'notes024-npu-capture-a2.stdout.json','346689b7df4e2fd6d101baca5f1858f801a0b44ca739e3ddb3981746adc0f370')
rel,relref=read(R/'notes024-npu-terminal-release.stdout.json','ccc5ada8ace6d4861435170fe80e09f9f356498ebe26e3d88ccb723bbbf7f27d')
assert cap['passed'] and rel['passed'] and rel['owned_release_verified']
g=cap['app_observation']['general'];fs=g['files']
assert g['task_id']==TASK and not g['active_present'] and g['active_absence_bracketed']
for k,row in fs.items():
 source=row['source'];p=Path(source['path']);raw=p.read_bytes()
 assert p.is_file() and not p.is_symlink() and p.is_relative_to(R)
 assert len(raw)==source['bytes']==row['bytes']
 assert hashlib.sha256(raw).hexdigest()==source['sha256']==row['sha256']
 assert json.loads(raw)==row['value'],k
 if 'original_utf8' in row: assert raw.decode('utf-8')==row['original_utf8'],k
def doc(k):return fs[k]['value']
def docref(k):
 row=fs[k];return {'logical_record':k,'bytes':row['bytes'],'sha256':row['sha256']}
b=cap['business'];t=doc(PREFIX+'RESULT.json');resource=doc(PREFIX+'RESOURCE-RESULT.json');journal=doc(PREFIX+'final-journal.json')
wk=next(k for k in fs if k.startswith(PREFIX+'notally-workflow-'));w=doc(wk)
ready=doc(MP+'READY.json');nc=doc(MP+'NPU-BUSINESS-CLEANUP.json')
for x in [b,t,resource,journal,ready,nc]:assert x['task_id']==TASK
for x in [b,t]:assert x['goal_verified'] and x['cleanup_known'] and x['tool_workflow_complete'] and not x['model_reported_complete']
assert b['phase']=='terminal' and not b['active'] and b['runtime_verified'] and b['target_verified'] and b['error'] is None
assert not b['legacy_control_synthesized'] and b['target']['package']=='com.philkes.notallyx' and b['target']['user']==10
assert w['binding']['task_id']==TASK and w['binding']['display_id']==1029
assert w['child_dispatch_calls']==w['accepted_child_inputs']==len(w['children'])==5
children=[]
for index,row in enumerate(w['children'],1):
 c=row['child'];a=row['returned_receipt']
 assert c['child_index']==index and c['replay_allowed'] is False
 assert a['task_id']==TASK and a['display_id']==1029 and a['accepted'] and a['dispatch_attempted'] and not a['physical_input']
 children.append({'index':index,'role':c['semantic_role'],'action':c['action'],'attempt_id':a['attempt_id'],'accepted':a['accepted'],'display_id':a['display_id'],'physical_input':a['physical_input'],'receipt_sha256':row['returned_receipt_sha256']})
p=w['hcsn_policy'];ledger=p['npu_state_ledger'];events=ledger['events']
assert p['actual_npu_forward_calls']==ledger['forward_count']==nc['forward_count']==12
assert p['actual_gpu_forward_calls']==nc['gpu_forward_count']==0
assert p['phase_decisions']==ledger['decision_count']==6 and p['independently_verified_inputs']==5
assert not p['old_llm_used'] and not p['external_model_used']
assert ledger['task_id']==TASK and ledger['checkpoint_sha256']==CHECKPOINT
assert ledger['state_commit_count']==5 and ledger['terminal_goal_committed'] and not ledger['probe_state_committed'] and not ledger['gpu_state_used']
commits=[e for e in events if e['kind'] in ('typed_effect_committed','terminal_goal_committed')]
assert len(commits)==5 and sum(e['kind']=='typed_effect_committed' for e in commits)==4
last=ledger['initial_state_sha256'];public_commits=[]
for e in commits:
 assert e['parent_state_sha256']==last and e['state_source']=='actual_npu_return' and not e['grants_action_authority']
 gate='original_effect_gate_precedes_ledger' if e['kind']=='typed_effect_committed' else 'original_complete_workflow_gate_precedes_ledger'
 assert e[gate] is True
 last=e['committed_state_sha256']
 public_commits.append({k:e[k] for k in ['kind','decision','forward_sequence','parent_state_sha256','committed_state_sha256','state_source',gate]})
assert last==ledger['committed_state_sha256']==p['state_sha256']
native=[]
for i in range(1,13):
 k=MP+'npu-business/FORWARD-%06d.native.json'%i;n=doc(k);ep=n['execute_profile']
 assert n['passed'] and n['npu_graph_executed'] and n['graph_execute_rc']==0 and n['deadline_satisfied']
 assert not n['cpu_fallback'] and not n['cancelled_result']
 assert n['weights_sha256']==CHECKPOINT and n['compute']=='npu' and n['parameter_count']==4092
 assert ep['complete'] and ep['positive_3004_count']==1 and not ep['nested_times_summed']
 vals=ep['accelerator_us'];assert len(vals)==1 and vals[0]>0
 native.append({'sequence':i,'native_record':docref(k),'host_execute_ms':n['host_execute_ms'],'accelerator_event_3004_us':vals[0]})
probe=doc(MP+'npu-business/PROBE.native.json')
assert probe['passed'] and probe['npu_graph_executed'] and not probe['cpu_fallback']
nclose=doc(MP+'npu-business/CLEANUP.native.json')
assert nclose['passed'] and all(nclose['cleanup'][k] for k in ['all_released','active_call_returned','cancel_drained'])
assert nc['native_cleanup_known'] and nc['model_slot_release_permitted_by_cleanup'] and not nc['process_started'] and not nc['process_exit_observed']
hia=nc['native_hia_tensor_guard']
assert hia['guard_present'] and hia['attempted_npu_forwards']==13 and hia['input_guard_calls']==hia['output_guard_calls']==26
assert not hia['model_rewritten_in_hia'] and not hia['numeric_state_committed'] and not hia['grants_action_authority']
assert ready['model_sha256']==CHECKPOINT and ready['state_values']==64 and ready['output_heads']==28 and ready['input_features']==32
assert ready['compute']=='npu' and ready['npu_execution_observed'] and not ready['cpu_fallback'] and not ready['gpu_used']
assert ready['npu_business']['installed_apk_sha256']=='56b40c184cb397961fa8bc7400fd8ab257d6a973786dec3ab44b1a657d8cf14b'
goal=t['result_proof'];obs=w['final_observation'];plan=w['plan']
assert goal['verified'] and not goal['model_report_is_proof'] and not goal['database_byte_equality_claimed']
assert goal['body_normalization']=='none; exact title and body' and goal['raw_body_sha256']==goal['readback_body_sha256']
assert obs['title_sha256']==plan['title_sha256'] and obs['content_sha256']==plan['content_sha256']
assert resource['cleanup_known'] and resource['display_cleanup_known'] and resource['broker_exit_observed'] and resource['broker_exit_code']==0
assert resource['broker_output_eof'] and not resource['broker_output_overflow']
cleanup=resource['cleanup']
assert cleanup['cleanup_known'] and cleanup['live_tasks_absent'] and cleanup['recents_tasks_absent']
assert not cleanup['foreign_tasks_present'] and not cleanup['identity_unknown']
assert journal['state']=='RELEASED' and journal['display_id']==1029
state,sref=read(cap['state']['path'],cap['state']['sha256'])
rs,rsref=read(rel['state']['path'],rel['state']['sha256'])
assert rs['status']=='OWN_HELPER_DISPLAY_TASK_ABSENCE_VERIFIED' and rs['released']
assert state['display_id']==rs['display_id']==1028 and not state['physical_change_latched'] and not rs['physical_change_latched']
for x in [cap,rel]:
 assert x['main_screen_inputs']==x['cover_screen_inputs']==x['host_external_model_requests']==x['direct_private_mutations']==0
def walk(x):
 if isinstance(x,dict):
  yield x
  for v in x.values():yield from walk(v)
 elif isinstance(x,list):
  for v in x:yield from walk(v)
edits={x['attempt_id']:x for x in walk(b) if 'actual_virtual_key_events_accepted' in x and 'attempt_id' in x}
assert len(edits)==2 and sum(x['actual_virtual_key_events_accepted'] for x in edits.values())==4
assert all(x['physical_input_count']==0 and x['logical_type_actions']==1 for x in edits.values())
def stats(values):
 return {'count':len(values),'minimum':min(values),'median':statistics.median(values),'mean':statistics.mean(values),'maximum':max(values)}
summary={'schema':'hepta024.actual-npu-notally-task-public-summary.v1','passed':True,'qualification_scope':'One actual current NotallyX task on owned virtual displays; not a general foundation-model or all-app qualification.',
 'task_id':TASK,'version_code':568766024,'signed_apk_sha256':ready['npu_business']['installed_apk_sha256'],
 'evidence':{'capture':capref,'capture_state':sref,'outer_release':relref,'outer_release_state':rsref,'task_terminal':docref(PREFIX+'RESULT.json'),'resource_terminal':docref(PREFIX+'RESOURCE-RESULT.json'),'workflow':docref(wk),'model_ready':docref(MP+'READY.json'),'model_cleanup':docref(MP+'NPU-BUSINESS-CLEANUP.json'),'summarizer':ref(__file__)},
 'target':{'package':b['target']['package'],'user':b['target']['user'],'version_code':b['target']['version_code'],'helper_display':1028,'business_display':1029},
 'model':{k:ready[k] for k in ['model_profile','model_sha256','checkpoint_provenance','architecture','input_features','state_values','output_heads','compute','backend','cpu_fallback','gpu_used','cancellation_mode','deadline_guarantees_call_return']},
 'numeric_provider':{'provider':probe['provider'],'build_id':probe['build_id'],'parameter_count':probe['parameter_count'],'quantization':probe['quantization'],'native_library_sha256':ready['npu_business']['native_library_sha256'],'artifact_manifest_sha256':ready['npu_business']['artifact_manifest_sha256'],'native_component_standalone_production_qualified':probe['production_provider_qualified'],'actual_application_evidence_joined':True},
 'counts':{'high_level_model_rounds':t['model_rounds'],'hcsn_phase_decisions':p['phase_decisions'],'business_npu_forwards':12,'additional_readiness_probe_forwards':1,'total_native_npu_executions':13,'gpu_forwards':0,'typed_children_dispatched_accepted':5,'independently_verified_effect_inputs':p['independently_verified_inputs'],'logical_text_edits':2,'accepted_virtual_key_events_for_text_edits':4,'typed_effect_state_commits':4,'terminal_goal_state_commits':1},
 'children':children,'commits':public_commits,'final_state_sha256':last,'probe_state_committed':False,'external_model_used':False,'old_llm_used':False,
 'goal':{'verified':True,'model_reported_complete':False,'tool_workflow_complete':True,'verification_scope':goal['verification_scope'],'title_sha256':plan['title_sha256'],'content_sha256':plan['content_sha256'],'title_utf8_bytes':plan['title_utf8_bytes'],'content_utf8_bytes':plan['content_utf8_bytes'],'save_leave_reopen_verified':True,'raw_body_equals_readback_sha256':True,'body_normalization':goal['body_normalization'],'database_byte_equality_claimed':False},
 'timings':{'workflow_begin_to_fresh_reopen_read_ms':obs['completed_elapsed_ms']-w['began_elapsed_ms'],'model_begin_to_native_cleanup_ms':nc['ended_elapsed_ms']-ready['began_elapsed_ms'],'business_npu_host_execute_ms':stats([x['host_execute_ms'] for x in native]),'business_npu_accelerator_3004_us':stats([x['accelerator_event_3004_us'] for x in native]),'nested_profile_times_summed':False,'readiness_probe_in_latency_summary':False,'peak_or_sustained_npu_throughput_claimed':False},
 'native_forwards':native,'native_hia_tensor_guard':hia,
 'cleanup':{'business_resource_cleanup_known':True,'business_display_released':True,'owned_live_tasks_absent':True,'owned_recent_tasks_absent':True,'broker_exit_code':0,'broker_output_eof':True,'model_native_all_released':True,'active_call_returned':True,'cancel_drained':True,'model_slot_release_permitted':True,'model_was_in_process':True,'spawned_model_process_exit_claimed':False,'outer_helper_release_verified':True,'outer_release_status':rs['status'],'workflow_does_not_own_resource_cleanup':not w['cleanup_claimed']},
 'boundaries':{'main_screen_inputs':0,'cover_screen_inputs':0,'all_accepted_business_inputs_display':1029,'host_external_model_requests':0,'direct_private_mutations':0,'physical_change_latched':False,'historical_control_results_excluded':True,'automatic_task_replay':False},
 'raw_private_observations_included':False,'phone_operations_by_summarizer':0,'general_foundation_completion_claimed':False}
save(D/'PUBLIC-SUMMARY.json',summary)
print(json.dumps({'passed':True,'summary':ref(D/'PUBLIC-SUMMARY.json'),'source':ref(__file__),'counts':summary['counts'],'timings':summary['timings']},ensure_ascii=False),flush=True)
