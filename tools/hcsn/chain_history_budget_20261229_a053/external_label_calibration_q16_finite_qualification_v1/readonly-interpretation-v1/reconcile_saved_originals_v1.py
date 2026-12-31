"""Read original JSON and file hashes only; no numerical module imports or calls."""
from pathlib import Path
import collections
import hashlib
import json

Q=Path('/workspace/scratch/a05362eb1284/labeled_calibration_persistent_v1')
checks=[]
def read(name): return json.loads((Q/name).read_bytes())
def pin(name):
    b=(Q/name).read_bytes()
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check(name,value): checks.append({'name':name,'pass':value is True})
plan=read('RUN_PLAN_V1.json'); inputs=read('QUALIFICATION_INPUTS_V1.json')
p=read('first_run_v1/RESULT.json'); c=read('first_run_v1/child/RESULT.json')
f=read('first_run_v1/FINAL_EVENT.json'); cf=read('first_run_v1/child/FINAL_EVENT.json')
seal=read('first_run_v1/child/CANDIDATE_SEAL.json'); ins=read('first_run_v1/child/INPUT_SEAL.json')
rs=read('first_run_v1/child/REFERENCE_SUMMARY.json')
launch=read('execution-transport-v1/LAUNCH_TOOL.original.json')
terminal=read('execution-transport-v1/TERMINAL_TOOL.original.json'); tf=json.loads(terminal['output'])
cr=[json.loads(x) for x in (Q/'first_run_v1/child/CANDIDATE_RECORDS.original.jsonl').read_text().splitlines()]
rr=[json.loads(x) for x in (Q/'first_run_v1/child/REFERENCE_RECORDS.original.jsonl').read_text().splitlines()]
check('original_tool_session',launch['session_id']==6870)
check('original_tool_terminal',terminal['chunk_id']=='b06040' and terminal['exit_code']==0)
check('one_launch_no_retry',p['launches']==1 and p['retry']==c['retry']==0)
check('actual_child_exit',p['child_exit_code']==0)
check('actual_success',f['success'] is True and cf['success'] is True and tf['success'] is True)
check('tool_final_pin',tf['result_pin']==pin('first_run_v1/RESULT.json'))
check('parent_final_pin',f['result_pin']==pin('first_run_v1/RESULT.json'))
check('child_final_pin',cf['result_pin']==pin('first_run_v1/child/RESULT.json'))
check('embedded_child',p['child_result']==c)
check('embedded_reference_summary',c['reference_summary']==rs)
for name,wanted in plan['inputs'].items():
    check('current_input:'+name,pin(name)==wanted)
    for who,result in [('parent',p),('child',c)]:
        for phase in ['before','after']:
            check(who+':input_'+phase+':'+name,result['input_pins_'+phase][name]==wanted)
for name,wanted in p['child_original_outputs'].items(): check('parent_output:'+name,pin('first_run_v1/'+name)==wanted)
for name,wanted in c['original_output_pins'].items(): check('child_output:'+name,pin('first_run_v1/child/'+name)==wanted)
check('input_before_import',ins['candidate_imports']==ins['reference_imports']==0)
check('input_seal_binding',ins['inputs_pin']==pin('QUALIFICATION_INPUTS_V1.json') and ins['plan_pin']==pin('RUN_PLAN_V1.json'))
check('candidate_before_reference',seal['reference_calls']==seal['reference_imports']==seal['counts']['reference_records']==0)
check('candidate_seal_binding',seal['records_pin']==pin('first_run_v1/child/CANDIDATE_RECORDS.original.jsonl') and seal['counts']['public_calls']==56)
check('child_time_order',0<=seal['elapsed_seconds']<=c['elapsed_seconds']<=cf['after_result_seconds']<plan['limits']['child_wall_seconds'])
check('parent_time_order',0<=p['elapsed_seconds']<=f['after_result_seconds']<plan['limits']['supervisor_wall_seconds'])
check('child_work_deadline',c['elapsed_seconds']<plan['limits']['child_work_seconds'])
check('original_limits',p['limits']==plan['limits'])
check('shared_cpu',c['resources']['affinity']==[p['chosen_cpu']])
check('child_limits',c['resources']['as']==[536870912,536870912] and c['resources']['cpu']==[30,35] and c['resources']['fsize']==[1048576,1048576])
cl=p['owned_cleanup']
for key in ['cleanup_complete','direct_child_reaped','group_empty','normal_stage_may_succeed','within_original_work_deadline']: check('cleanup:'+key,cl[key] is True)
for key in ['errors','signals','remaining_child_witness']: check('cleanup_empty:'+key,cl[key]==[])
check('cleanup_returncode',cl['returncode']==cl['leader_returncode_before_cleanup']==0)
check('cleanup_no_residual',cl['unexpected_residual_after_leader_exit'] is False)
check('parent_no_error',p['failure'] is None and p['recovery_errors']==[] and p['remaining_child_witness']==[] and p['timed_out'] is False)
check('child_no_error',c['failure'] is None and c['recovery_errors']==[])
check('record_count',len(inputs['cases'])==len(cr)==len(rr)==56)
check('record_order',[x['id'] for x in cr]==[x['id'] for x in rr]==plan['case_ids'])
hulls=[]; direct=[]; joint=[]; rejected=[]; intersections=[]; assertion_count=0; evaluation_count=0
for source,result,ref in zip(inputs['cases'],cr,rr):
    i=source['id']; value=result['result']
    check(i+':input',result['id']==i and result['method']==source['method'] and result['input_wire']==source['args'])
    check(i+':expected',result['ok'] is source['expect']['ok'])
    check(i+':reference',ref['id']==i and ref['passed'] is True and ref['failure'] is None)
    check(i+':saved_assertions',all(x['pass'] is True for x in ref['checks']))
    check(i+':scope',ref['frequency_coverage_experiment'] is False and ref['owner_connected'] is False and ref['sampling_or_label_authentication'] is False)
    assertion_count+=len(ref['checks'])
    for cert in ref['certificates'].values():
        if 'evaluations' in cert:
            check(i+':five_positions',set(cert['evaluations'])=={'lower','next_lower','previous_upper','upper','mode'})
            evaluation_count+=len(cert['evaluations'])
    if not result['ok']:
        check(i+':exact_rejection',value is None and result['error']=={'type':source['expect']['type'],'message':source['expect']['message']})
        rejected.append({'id':i,'method':result['method'],**result['error']})
    elif result['method']=='bernoulli_uniform_mixture_q16_hull':
        hulls.append({'id':i,**value});direct.append({'id':i,**value})
    elif result['method']=='joint_declared_parameter_hulls':
        for label in ['p','h']: hulls.append({'id':i+'/'+label,**value[label+'_hull']})
        joint.append({'id':i,'p_q16_outer':value['p_hull']['q16_outer'],'h_q16_outer':value['h_hull']['q16_outer'],'domain_suitable_only':value['mib1_domain_suitable_only'],'action':value['mib1_action']})
        check(i+':no_clipping_or_connection',value['p_endpoint_clipping_performed'] is False and value['ordinary_owner_connected'] is False and value['parameter_rebinding_api'] is None and value['coverage_verified_from_data'] is False)
    else: intersections.append({'id':i,'input_wire':source['args'],**value})
check('saved_assertion_count',assertion_count==rs['metrics']['assertions']==883)
check('saved_polynomial_count',evaluation_count==rs['metrics']['polynomial_evaluations']==125)
check('reference_no_candidate_calls',rs['metrics']['candidate_calls_by_reference']==0)
check('hull_count',len(hulls)==rs['metrics']['hull_results']==28)
check('zero_hulls',sum(x['counts']['total']==0 for x in hulls)==rs['metrics']['zero_count_hulls']==3)
check('nonzero_hulls',sum(x['counts']['total']>0 for x in hulls)==rs['metrics']['nonzero_hulls']==25)
check('max_count',max(x['counts']['total'] for x in hulls)==rs['metrics']['maximum_count']==4096)
check('author_constructed',inputs['data_acquisition'] is None and inputs['label_authentication'] is None and c['author_constructed_counts_only'] is True)
for who,result in [('parent',p),('child',c)]:
    for key in ['H_calls','model_calls','owner_calls']:check(who+':'+key,result[key]==0)
    check(who+':no_data_claim',result['frequency_coverage_experiment'] is False and result['coverage_verified_from_data'] is False and result['actual_labeled_samples'] is None)
check('no_MIB1_state',c['MIB1_state_constructions']==0)
expected=set(plan['controller_outputs'])|{'child/'+x for x in plan['child_outputs']}
actual={x.relative_to(Q/'first_run_v1').as_posix() for x in (Q/'first_run_v1').rglob('*') if x.is_file()}
check('exact_output_set',actual==expected)
total=sum((Q/'first_run_v1'/x).stat().st_size for x in actual)
check('actual_output_bytes',total==tf['post_store_output_bytes']==249145)
check('per_file_limit',all((Q/'first_run_v1'/x).stat().st_size<=plan['limits']['file_bytes'] for x in actual))
check('directory_post_gate',total<=plan['limits']['total_output_bytes'])
check('candidate_size_gate',pin('first_run_v1/child/CANDIDATE_RECORDS.original.jsonl')['bytes']<=plan['limits']['candidate_records_bytes'])
check('reference_size_gate',pin('first_run_v1/child/REFERENCE_RECORDS.original.jsonl')['bytes']<=plan['limits']['reference_records_bytes'])
failures=[x for x in checks if not x['pass']]
result={'schema':'a053.labeled-mixture.saved-original-reconciliation.v1','attempt':plan['attempt'],'passed':not failures,'check_count':len(checks),'failures':failures,'checks':checks,'candidate_or_reference_imports':0,'candidate_or_reference_calls':0,'polynomial_reevaluations':0,'scope':'read-only identity/count/resource/sealed-value reconciliation; no new scientific data','observed':{'public_calls':len(cr),'positive_records':sum(x['ok'] for x in cr),'expected_rejections':len(rejected),'assertions_saved':assertion_count,'polynomial_evaluations_saved':evaluation_count,'reference_maximum_integer_bits_saved':rs['metrics']['maximum_integer_bits'],'candidate_maximum_integer_bits_saved':max(x['maximum_integer_bits'] for x in hulls),'candidate_grid_evaluations_saved':sum(x['grid_evaluations'] for x in hulls),'child_after_result_seconds':cf['after_result_seconds'],'supervisor_after_result_seconds':f['after_result_seconds'],'original_output_bytes':total},'direct_positive_hulls':direct,'joint_format_only_results':joint,'intersections':intersections,'rejections':rejected,'branch_counts':dict(collections.Counter(x[k] for x in hulls for k in ['lower_branch','upper_branch'])),'limits':['Author-constructed counts only; no acquired external labels or empirical parameter coverage.','125 labeled polynomial calls are not 125 unique points or calibration samples.','The conditional proof premises were not validated by this run.','RLIMIT_AS applies per process; directory bytes are a post-write gate, not a filesystem quota.','One original timing is not a throughput or model-quality comparison.','No MIB1 state, Owner, model, H or B05 execution.']}
destination=Q/'readonly-interpretation-v1/ACTUAL_READONLY_RECONCILIATION_V1.json'
with destination.open('x',encoding='utf-8') as stream:
    json.dump(result,stream,ensure_ascii=False,indent=2,sort_keys=True);stream.write('\n')
print(json.dumps({'passed':not failures,'checks':len(checks),'failures':failures,'observed':result['observed'],'output':str(destination)},ensure_ascii=False))
raise SystemExit(0 if not failures else 1)
