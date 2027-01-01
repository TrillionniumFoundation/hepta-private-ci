#!/usr/bin/env python3
# Saved-byte and JSON inventory only; no import/call of scientific source.
import os,signal,resource,time
START=time.monotonic()
signal.signal(signal.SIGALRM,lambda *_:os._exit(124))
signal.signal(signal.SIGXCPU,lambda *_:os._exit(152))
resource.setrlimit(resource.RLIMIT_CPU,(10,11))
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
signal.setitimer(signal.ITIMER_REAL,20)
import io,json,hashlib,zipfile,stat
from pathlib import Path
from collections import Counter
ROOT=Path('/dev/shm/bd719729_wsp/ndu83_actual_v2')
OUT=Path('/dev/shm/bd719729_wsp/ndu83_independent_saved_review_v1')
ZSHA='28b5042f5dd235ba8f41fa1b8fc04bad4f7f264b313ba9c4b87a4d1b6de20407'
FSHA='37728332b663af6f854fbbc62ff80c67af92128f77c75208e9b67404f15a2614'
IO={'local_bytes':0,'member_bytes':0}
def need(ok,why):
 if not ok:raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):
 need(stat.S_ISREG(p.lstat().st_mode) and p.stat().st_size<=2<<20,'FILE_BOUND')
 b=p.read_bytes();IO['local_bytes']+=len(b);return b
def unique(pairs):
 d={}
 for k,v in pairs:
  need(k not in d,'DUPLICATE_JSON_KEY');d[k]=v
 return d
def js(b):return json.loads(b,object_pairs_hook=unique)
def desc(p,b):return {'path':p,'bytes':len(b),'sha256':sha(b)}
def match(d,b):need(len(b)==d['bytes'] and sha(b)==d['sha256'],'DESCRIPTOR')
def members(b,n):
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  a=z.infolist();need(len(a)==n and len(set(z.namelist()))==n and sum(i.file_size for i in a)<4<<20,'ZIP_BOUND')
  need(z.testzip() is None,'CRC')
  out={}
  for i in a:
   need(not i.filename.startswith('/') and '..' not in i.filename.split('/') and not i.is_dir() and not stat.S_ISLNK(i.external_attr>>16),'MEMBER_TYPE_PATH')
   out[i.filename]=z.read(i);IO['member_bytes']+=len(out[i.filename])
  return out
def write(name,obj):
 b=(json.dumps(obj,ensure_ascii=False,indent=2)+'\n').encode();need(len(b)<256<<10,'OUTPUT_BOUND')
 fd=os.open(OUT/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  with os.fdopen(fd,'wb',closefd=False) as f:f.write(b);f.flush();os.fsync(f.fileno())
 finally:os.close(fd)
 need((OUT/name).read_bytes()==b,'READBACK');return desc(name,b)
def main():
 archive=read(ROOT/'NDU83_RAW_CUSTODY.zip');need(len(archive)==1403110 and sha(archive)==ZSHA,'ZIP_IDENTITY')
 raw=members(archive,43);index=js(raw['RAW_CUSTODY_INDEX.json'])
 listed=index['all_case_files'];need(len(listed)==42 and set(raw)=={x['path'] for x in listed}|{'RAW_CUSTODY_INDEX.json'},'INDEX_CLOSURE')
 for d in listed:match(d,raw[d['path']])
 need(index['original_missing_names']==['FAILURE.json'] and index['all_present_actual_files_included'] is True,'MISSING_DECLARATION')
 freeze=js(raw['finite_v2/SOURCE_FREEZE.json']);need(sha(raw['finite_v2/SOURCE_FREEZE.json'])==FSHA and len(freeze['bindings'])==12,'FREEZE')
 for d in freeze['bindings']:match(d,raw['finite_v2/'+d['path']])
 preservation=js(raw['finite_v2/PRESERVATION_MANIFEST.json'])
 need(len(preservation['files'])==22,'PRESERVATION_COUNT')
 for d in preservation['files']:match(d,raw['finite_v2/'+d['path']])
 prior=read(OUT/'prior_review.remote.json')
 need(prior==raw['finite_v2/INDEPENDENT_SOURCE_REVIEW.json'] and sha(prior)=='0e1126134e98db84388109c99f13080b7a89d642d74cbef4b8e1077f9e0668a4','PRIOR_REVIEW')
 need(js(prior)['review_pass'] is True and js(prior)['source_freeze_sha256']==FSHA,'PRIOR_SOURCE')
 inner=members(raw['finite_v2/NDU_MOMENT_CONTROL_EVIDENCE.zip'],22);im=js(inner['ZIP_MEMBER_MANIFEST.json'])
 need(len(im['members'])==21 and set(inner)=={d['path'] for d in im['members']}|{'ZIP_MEMBER_MANIFEST.json'},'INNER_CLOSURE')
 for d in im['members']:
  match(d,inner[d['path']]);p=d['path']
  need(p.startswith(('actual/','input/')),'INNER_PATH')
  q='finite_v2/actual_once/'+p[7:] if p.startswith('actual/') else 'finite_v2/'+p[6:]
  need(inner[p]==raw[q],'INNER_OUTER_EQUALITY')
 result=js(raw['finite_v2/actual_once/RESULT.json']);terminal=js(raw['finite_v2/actual_once/TERMINAL.json']);packing=js(raw['finite_v2/PACKING_TERMINAL.json'])
 fixed=js(raw['finite_v2/FIXED_CASES.json']);admission=js(raw['finite_v2/ROOT_ADMISSION.json'])
 need(sha(raw['finite_v2/actual_once/RESULT.json'])=='266415714e9bcb1f0dbfdd09bba8f9205d99845b9127962de40900a6bb38f72e','RESULT_IDENTITY')
 need(result['status']=='COMPLETED_FIXED_SYNTHETIC_COMPONENT' and result['source_freeze_sha256']==FSHA,'RESULT_STATUS')
 need(result['root_admission_sha256']==sha(raw['finite_v2/ROOT_ADMISSION.json']) and admission['scientific_execution_admitted'] is True and admission['production_adoption_admitted'] is False,'ADMISSION')
 for d in js(raw['finite_v2/actual_once/ARTIFACT_MANIFEST.json'])['members']:match(d,raw['finite_v2/actual_once/'+d['path']])
 match(result['records'],raw['finite_v2/actual_once/RECORDS.jsonl']);match(result['runtime_observation'],raw['finite_v2/actual_once/RUNTIME_OBSERVATION.json'])
 match(packing['archive'],raw['finite_v2/NDU_MOMENT_CONTROL_EVIDENCE.zip'])
 expected={'binomial_comb_returned':65,'binomial_recurrence_checks':65,'cases_attempted':83,'cases_completed':83,'control_Bellman_action_values':4096,'control_F_identity_checks':4096,'control_centers_completed':1024,'independent_exp_attempted':16,'independent_exp_completed':16,'independent_exp_terms_completed':2048,'independent_integer_sqrt_calls':114,'original_api_attempted':73,'original_api_raised':12,'original_api_returned':61,'original_method_interval_attempted':29,'original_method_interval_raised':1,'original_method_interval_returned':28,'records_completed':1180,'run_calls_completed':1,'run_calls_started':1}
 need(result['counts']==terminal['counts']==packing['counts']==expected,'COUNTER_CONSISTENCY')
 rb=raw['finite_v2/actual_once/RECORDS.jsonl'];need(rb.endswith(b'\n'),'TRAILING_LF')
 rows=[js(x) for x in rb.splitlines()];need(len(rows)==1180,'ROWS')
 kinds=Counter(x['kind'] for x in rows)
 ek={'moment':19,'expected_rejection':7,'constant_range':2,'sqrt':24,'log':8,'radical':9,'expected_type_rejection':3,'transport':6,'antithetic_negative_control':1,'unequal_cluster_negative_control':1,'control_center':1024,'control_full_law':8,'control_summary':2,'binomial_mass':65,'cluster_coverage_diagnostic':1}
 need(dict(kinds)==ek and all(x['passed'] is True for x in rows if 'passed' in x),'ROW_KINDS_PASS')
 for group,key in [('moment','moment_cases'),('expected_rejection','reject_cases')]:
  a=[x for x in rows if x['kind']==group];need([x['id'] for x in a]==[x['id'] for x in fixed[key]],'FIXED_IDS')
  for x,f in zip(a,fixed[key]):
   need(x['inputs']==f['input'],'FIXED_INPUTS')
   if group=='moment':
    need(x['expected_lower']==f['lower'] and x['expected_upper']==f['upper'] and x['interval']['lower_branch']==f['lower_branch'] and x['interval']['upper_branch']==f['upper_branch'],'FIXED_EXPECTATION')
    need(x['interval']['actual_task_or_policy_acceptance_admitted'] is False,'MOMENT_SCOPE')
   else:need(x['error']==f['error'],'REJECTION')
 for f in fixed['control']['models']:
  a=[x for x in rows if x['kind']=='control_center' and x['model']==f['id']]
  need(len(a)==512 and {tuple(x['cell']) for x in a}=={(i,j) for i in range(16) for j in range(32)},'GRID_INVENTORY')
  need(all(len(x['four_F_values'])==4 and x['selected_policy'] in fixed['control']['policies'] for x in a),'GRID_SCHEMA')
  laws=[x for x in rows if x['kind']=='control_full_law' and x['model']==f['id']]
  need({tuple(x['policy']) for x in laws}=={tuple(x) for x in fixed['control']['policies']} and len(laws)==4,'LAWS')
 summaries=[x for x in rows if x['kind']=='control_summary']
 need([{k:v for k,v in x.items() if k!='kind'} for x in summaries]==result['control'] and all(x['close_to_optimal_gap_claimed'] is False for x in summaries),'SUMMARIES')
 need([x['k'] for x in rows if x['kind']=='binomial_mass']==list(range(65)),'BINOMIAL_INVENTORY')
 coverage=rows[-1];need(coverage['kind']=='cluster_coverage_diagnostic' and coverage['no_samples_drawn'] is True and coverage['actual_population_claim'] is False,'COVERAGE_SCOPE')
 need(result['cluster_exact_tail']=={'correct':coverage['exact_correct_failure_probability'],'wrong_2n':coverage['exact_wrong_failure_probability']},'TAIL_IDENTITY')
 for k in ['HIA_VM','HIA_native_calls','H_requests','RNG','SDK','forward','gradient','neural_models','sampling']:need(result[k]==0,'ACTIVITY')
 need(result['source_bytes_unchanged'] is True and result['observed_runtime_keys_unchanged'] is True and result['real_payoff_or_policy_admission'] is False,'POSTCHECK_SCOPE')
 child=js(raw['CHILD_EXTERNAL_TERMINAL.json'])
 need(child['child']['exit_code']==0 and child['child']['reaped'] is True and child['error'] is None,'CHILD_EXIT')
 need(child['counts']['target_popen_attempted']==child['counts']['target_popen_created']==child['counts']['target_reaped']==1,'ONE_CHILD')
 names=['host_control/RESULT.private.json','host_control/collect.stdout','host_control/TERMINAL.json','EXTERNAL_OBSERVATION.json']
 hb={n:read(ROOT/n) for n in names}
 host,collect,ht,ex=[js(hb[n]) for n in names]
 need(host['planned_process_exit_code']==0 and host['normal_release_confirmed'] is True and host['all_route_and_source_postchecks'] is True,'HOST_RESULT')
 need(host['counts']=={'automatic_retries':0,'cli_popen_attempts':4,'cli_popen_created':4,'cli_reaped':4,'cli_terminal_observed':4,'collect_attempts':1,'execute_attempts':1,'group_cleanup_attempts':4,'group_cleanup_completed':4,'inspect_attempts':1,'local_83_imports':0,'local_RNG_calls':0,'local_math_cases':0,'plan_attempts':1},'HOST_COUNTS')
 need(host['automatic_retry'] is False and host['automatic_account_rotation'] is False and host['manual_release_or_foreign_runtime_mutation'] is False,'HOST_SCOPE')
 match(ht['result'],hb[names[0]]);need(ht['all_four_cli_reaped'] is True and ht['planned_process_exit_code']==0,'HOST_TERMINAL')
 need(len(host['process_receipts'])==4 and all(x['exit_code']==0 and x['reaped'] is True and x['terminal_observed'] is True for x in host['process_receipts']),'CLI_TERMINALS')
 cp=next(x for x in host['process_receipts'] if x['step']=='collect');match(cp['stdout'],hb[names[1]])
 need(collect['ok'] is True,'COLLECT_OK');c=collect['result'];rel=c['receipts']['release']
 need(c['state']=='COLLECTED' and c['provider']=='colab' and c['outcome']['compute_succeeded'] is True and c['outcome']['provider_terminal_state']=='succeeded','COLLECT_STATUS')
 need(c['intent']['timeout']==90 and c['intent']['colab_resource_profile']=='public-ml-600s-work1g-art32m-v1','PROFILE')
 need(rel['phase']=='released' and rel['owned_runtime'] is True and rel['owned_kernel'] is True and c['effects']['release']['status']=='confirmed','RELEASE')
 need(rel['key']==c['receipts']['allocate']['key']==c['receipts']['bind']['key'] and c['receipts']['run']['cloud_execution_stopped'] is True,'RELEASE_IDENTITY')
 need(c['outputs']['missing_expected_artifacts']==[] and c['artifact_manifest']['NDU83_RAW_CUSTODY.zip']=={'sha256':ZSHA,'size':1403110},'COLLECT_ARTIFACT')
 need(host['retained_custody']['full_raw_archive_verified'] is True and host['retained_custody']['raw_archive']=={'bytes':1403110,'sha256':ZSHA},'HOST_ARCHIVE')
 need(ex['job_id']=='1a2d3624ddf-5600-27f7' and ex['state']=='succeeded' and ex['exit_code']==0 and ex['output_complete'] is True and ex['output_durable'] is True and ex['terminal_publication_confirmed'] is True,'EXTERNAL_STATUS')
 runtime=js(raw['finite_v2/actual_once/RUNTIME_OBSERVATION.json'])
 audit={'schema':'hepta.ndu83.saved-byte-inventory-audit.v1','review_pass':True,'scope':'SAVED_BYTES_AND_JSON_INVENTORY_NO_NUMERICAL_RECOMPUTATION',
 'raw_zip':desc('NDU83_RAW_CUSTODY.zip',archive),'raw_members':43,'original_members':42,'outer_CRC_and_index_SHA_pass':True,
 'nested_original_zip':desc('finite_v2/NDU_MOMENT_CONTROL_EVIDENCE.zip',raw['finite_v2/NDU_MOMENT_CONTROL_EVIDENCE.zip']),
 'nested_members':22,'nested_original_members':21,'nested_CRC_SHA_and_outer_bytes_equal':True,
 'source_bindings_verified':12,'preservation_bindings_verified':22,'prior_review_git_blob':'eaf38492fb4664992f7a950520e22e11fb829f0f','prior_review_remote_bytes_equal':True,
 'records':1180,'record_kind_counts':dict(kinds),'fixed_case_inventory':83,'saved_passed_fields_true':sum('passed' in x for x in rows),'source_and_stored_counter_consistency':expected,
 'moment_inputs_expectations_branches_match':True,'control_grids_and_policies_complete':True,'binomial_record_inventory_complete':True,
 'child_exit0_reaped':True,'four_CLI_exit0_reaped':True,'normal_release_confirmed':True,'external_saved_projection_exit0_complete_durable':True,
 'raw_member_inventory':[desc(n,b) for n,b in raw.items()],'host_originals':[desc(n,b) for n,b in hb.items()],
 'runtime_observation':{'python_version':runtime['python_version'],'machine':runtime['machine'],'affinity':runtime['affinity'],'RLIMIT_CPU':runtime['RLIMIT_CPU'],'RLIMIT_AS':runtime['RLIMIT_AS'],'key_count':len(runtime['runtime_key_files']),'complete_stdlib_closure_claimed':runtime['complete_stdlib_closure_claimed']},
 'runtime_postcheck_scope':'Original producer report; no live cloud runtime reread','external_scope':'Root saved H status projection, not a new H query or raw capability-bearing status fetch',
 'audit_math_Fraction_RNG_model_H_SDK_VM_native_calls':0,'original_sha_after':sha(read(ROOT/'NDU83_RAW_CUSTODY.zip')),'io_bytes_scope':'Explicit reads only; zip CRC internal reads not double-counted','io':dict(IO)}
 need(audit['original_sha_after']==ZSHA,'ORIGINAL_CHANGED')
 aggregate={'schema':'hepta.ndu83.actual-public-aggregate.v1','projection_kind':'EXPLICIT_WHITELIST_FROM_SAVED_EVIDENCE','source_freeze_sha256':FSHA,'original_result_sha256':sha(raw['finite_v2/actual_once/RESULT.json']),'raw_archive_sha256':ZSHA,
 'status':result['status'],'cases':83,'records':1180,'counts':expected,'record_kinds':dict(kinds),'control':result['control'],'cluster_exact_tail':result['cluster_exact_tail'],'cluster_diagnostic':coverage,
 'negative_controls':[x for x in rows if x['kind'] in ['antithetic_negative_control','unequal_cluster_negative_control']],
 'normal_route':{'provider':'colab','resource_profile':c['intent']['colab_resource_profile'],'requested_provider_wall_s':90,'COLLECTED':True,'compute_succeeded':True,'release_phase':'released','release_effect':'confirmed','owned_release_key_matched':True,'cloud_execution_stopped':True,'four_CLI_exit0_and_reaped':True,'automatic_retry':False},
 'outer_H':{k:ex[k] for k in ['job_id','state','exit_code','output_complete','output_durable','terminal_publication_confirmed']},
 'cost_prefixes':{'component_result_wall_s':result['wall_prefix_s'],'component_result_CPU_since_process_start_s':result['CPU_from_process_start_s'],'packing_wall_s':packing['wall_prefix_s'],'packing_CPU_since_process_start_s':packing['CPU_from_process_start_s'],'cloud_wrapper_elapsed_before_fsync_s':child['elapsed_before_fsync'],'reaped_science_child_CPU_user_system_s':child['child']['CPU_user_system_s'],'reaped_science_child_maxrss_KiB':child['child']['maxrss_KiB'],'host_chain_elapsed_before_result_fsync_s':host['elapsed_before_result_fsync'],'host_chain_elapsed_before_terminal_fsync_s':ht['elapsed_before_terminal_fsync'],'plan_to_execute_dispatch_gap_s':host['plan_to_execute_dispatch_gap_seconds'],'overlapping_prefixes_do_not_add':True},
 'scope':{'synthetic_only':True,'real_payoff_or_policy_admission':False,'actual_population_claim':False,'original_u512_sixteen_inputs_modified':False,'review_math_recomputation':False,'review_new_H_or_cloud_call':False,'private_capabilities_and_runtime_handles_omitted':True}}
 reports=[write('SAVED_BYTE_AUDIT.public.json',audit),write('RESULT.public.json',aggregate)]
 terminal={'schema':'hepta.ndu83.saved-audit-terminal.v1','completed':True,'reports':reports,'audit_source_sha256':sha(Path(__file__).read_bytes()),'wall_prefix_s':time.monotonic()-START,'CPU_since_process_start_s':resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime,'math_recomputation':False,'external_exit_required':True}
 td=write('AUDIT_TERMINAL.public.json',terminal)
 fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 print(json.dumps({'saved_audit_pass':True,'reports':reports,'terminal':td,'target_math_calls':0}),flush=True)
if __name__=='__main__':main()
