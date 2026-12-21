"""One metadata/synthetic-schema qualification; no PrefixCache construction, Actor or DP."""
from pathlib import Path
import copy,hashlib,json,sys,time,traceback
R=Path(__file__).resolve().parent;S=R/'source';OUT=R/'qualification_v1'
def pin(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(p,v):
 with p.open('x') as f:json.dump(v,f,sort_keys=True,indent=2);f.write('\n')
def need(ok,msg):
 if not ok:raise ValueError(msg)
proto=json.loads((R/'PROTOCOL_FOR_QUALIFICATION.json').read_text());plan=json.loads((R/'CONTINUATION_PLAN.json').read_text())
raw=Path('/tmp/hepta_n3_retention_20261221/metadata_retained/execution_v2')
inputs={'protocol':R/'PROTOCOL_FOR_QUALIFICATION.json','plan':R/'CONTINUATION_PLAN.json','parent':raw/'PARENT_RESULT.json',
 'entry':raw/'ENTRY_RESULT.json','worker':raw/'worker/RESULT.json','old_protocol':R.parent/'e6_n2_value_preparation/revision_v2/PROTOCOL_FROZEN.json'}
OUT.mkdir();save(OUT/'PROTOCOL.json',{'key':'wsp4f65-n3-completion-prefix-schema-20261221-v1',
 'input_pins':{k:pin(v) for k,v in inputs.items()},'source_pins':{f.name:pin(f) for f in S.glob('*.py')},'qualification_source':pin(Path(__file__)),
 'actual_metadata_admission_calls_only':True,'PrefixCache_constructor_calls':0,'Actor_DP_solver_model_calls':0})
c=time.process_time();w=time.monotonic();sys.path.insert(0,str(S))
from prefix_cache import metadata_admission,planned_laws,summarize_saved_deltas
from terminal_contract import validate_terminals
from contract import KEY,EXPECTED,counts_valid
args=[proto,[{'case_id':x} for x in plan['original_case_ids']]]+[json.loads(inputs[k].read_text()) for k in ('parent','entry','worker','old_protocol')]
cases=[]
def run(name,expected,fn):
 try:answer=fn();ok=answer is not False;error=None
 except Exception as e:ok=False;error=type(e).__name__+':'+str(e)
 cases.append({'name':name,'expected_accept':expected,'accepted':ok,'error':error})
 need(ok is expected,'qualification failed '+name)
run('original_saved_metadata_positive',True,lambda:metadata_admission(*copy.deepcopy(args)))
def mutated(label,fn):
 def call():
  a=copy.deepcopy(args);fn(a);return metadata_admission(*a)
 run(label,False,call)
mutated('old_failure_must_stay_failed',lambda a:a[4].update(scientific_completed=True))
mutated('old_unknown_must_stay_unknown',lambda a:a[2].update(work_accounting='complete'))
mutated('bool_counter_is_not_integer',lambda a:a[4]['counts'].__setitem__('new_RN',False))
mutated('float_counter_is_not_integer',lambda a:a[3]['worker_counts'].__setitem__('new_RN',0.0))
mutated('no_unknown_counter',lambda a:a[4]['counts'].__setitem__('extra_counter',0))
mutated('no_second_parameter_point',lambda a:a[0]['candidate_inputs']['checkpoint'].__setitem__('sha256','0'*64))
mutated('same_full_protocol_pin',lambda a:a[2]['protocol'].__setitem__('sha256','0'*64))
mutated('parent_duplicate_file_rejected',lambda a:a[2]['files_before_parent_result'].append(copy.deepcopy(a[2]['files_before_parent_result'][0])))
mutated('worker_duplicate_file_rejected',lambda a:a[4]['fully_completed_artifacts'].append(copy.deepcopy(a[4]['fully_completed_artifacts'][0])))
mutated('parent_wrong_completed_file_sha',lambda a:a[2]['files_before_parent_result'][6].__setitem__('sha256','0'*64))
mutated('learned_DP_not_observed',lambda a:a[2]['durable_prefix']['last_durable_operation_prefix'].__setitem__('law','learned'))
mutated('complete_case_list_not_truncated',lambda a:a[4]['completed_cases'].pop())
mutated('partial_stream_not_accepted',lambda a:a[4]['partial_streams'].__setitem__('x',{'complete_record_claimed':False}))
mutated('no_unreaped_original_child',lambda a:a[2]['terminal'].__setitem__('reaped',False))
for x,expected in [(154,('learned',)),(155,('independent','learned')),(176,('independent','learned'))]:
 run('planned_laws_'+str(x),True,lambda x=x,expected=expected:planned_laws(x)==expected)
for x in (153,177,True,'154'):run('planned_laws_reject_'+repr(x),False,lambda x=x:planned_laws(x))
cost={'cached_partial_delta_fraction_parses':0};names=('reference_r3','native_final','adam_final','shared_e6')
data={n:['1/3','-1/6','0'] for n in names}
summary=summarize_saved_deltas(data,3,1,cost)
expected={'states':3,'positive':1,'zero':1,'negative':1,'minimum_exact':'-1/6','maximum_exact':'1/3','root_delta_exact':'-1/6','negative_state_indices':[1]}
run('saved_delta_summary_no_resubtraction',True,lambda:all(summary[n]==expected for n in names) and cost['cached_partial_delta_fraction_parses']==12)
run('saved_delta_root_bool_rejected',False,lambda:summarize_saved_deltas(data,3,True,{'cached_partial_delta_fraction_parses':0}))
run('saved_delta_missing_arm_rejected',False,lambda:summarize_saved_deltas({n:data[n] for n in names[:-1]},3,1,{'cached_partial_delta_fraction_parses':0}))
pin0=pin(R/'PROTOCOL_FOR_QUALIFICATION.json')
worker={'schema':'wsp.n2-existing-stored.fixed177.partial-completion.v3','scientific_key':KEY,'protocol':pin0,
 'status':'COMPLETE_N2_FIXED177_PRESERVED_PREFIX_PLUS_SUFFIX_DIAGNOSTIC','scientific_completed':True,'finalization_complete':True,
 'completed_worlds':177,'completed_cases':plan['original_case_ids'],'errors':[],'denied_events':[],'partial_streams':{},'counts':dict(EXPECTED),
 'new_deployment_admission':False,'N2_exact_fullsafe_failure_retained':True,'all_cases_already_exposed':True,'Fresh6_read':False,
 'evaluation_law_claimed_candidate_own':False,'automatic_retry':False,'actual_full_safe_and_numeric_bridge':{'complete':True,'groups':48139,'states':76984,'required_allowed_filter_retained':True},
 'old_v2_scientific_completed':False,'old_v2_unknown_partial_unchanged':True,'cached_v2_post_profile_available':False,
 'new_run_before_after_profile_required':True,'cache_byte_verification':{'verified_files_before':2489,'verified_files_after':2489}}
entry={'schema':'wsp.n2-fixed177.worker-entry.v1','scientific_key':KEY,'protocol':pin0,'status':'WORKER_RETURNED','worker_invoked':True,'scientific_completed':True,'worker_counts':dict(EXPECTED)}
run('synthetic_terminal_schema_valid',True,lambda:validate_terminals(entry,worker,pin0)['passed'])
def term_bad(name,fn):
 def call():
  a,b=copy.deepcopy(entry),copy.deepcopy(worker);fn(a,b);return validate_terminals(a,b,pin0)['passed']
 run(name,False,call)
term_bad('terminal_old_run_not_upgraded',lambda a,b:b.update(old_v2_scientific_completed=True))
term_bad('terminal_missing_after_not_invented',lambda a,b:b.update(cached_v2_post_profile_available=True))
term_bad('terminal_prefix_after_hash_count_bool',lambda a,b:b['cache_byte_verification'].update(verified_files_after=True))
term_bad('terminal_counter_bool',lambda a,b:b['counts'].update(new_RN=False))
term_bad('terminal_entry_counter_float',lambda a,b:a['worker_counts'].update(new_RN=0.0))
term_bad('terminal_unknown_counter',lambda a,b:b['counts'].update(extra=0))
term_bad('terminal_bridge_groups_float',lambda a,b:b['actual_full_safe_and_numeric_bridge'].update(groups=48139.0))
term_bad('terminal_wrong_case_count',lambda a,b:b.update(completed_worlds=176))
term_bad('terminal_partial_stream',lambda a,b:b['partial_streams'].update(unfinished={}))
term_bad('terminal_new_after_gate_required',lambda a,b:b.update(new_run_before_after_profile_required=False))
save(OUT/'CASES.json',cases)
receipt={'schema':'wsp.n3-completion.metadata-synthetic-qualification.v1','complete':True,'passed':len(cases),'failed':0,
 'cases':pin(OUT/'CASES.json'),'synthetic_fraction_parses':12,'actual_saved_prefix_metadata_only':True,
 'actual_H_Q_values_actions_decoded':0,'actual_cached_values_fraction_parses':0,'actual_models_Actor_DP_solver_native_calls':0,
 'CPU_seconds':time.process_time()-c,'wall_seconds':time.monotonic()-w}
save(OUT/'RESULT.json',receipt);print(json.dumps(receipt))
