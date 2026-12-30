from pathlib import Path
from collections import Counter
from fractions import Fraction
import gzip,hashlib,json,re
R=Path(__file__).resolve().parent
S=R/'sources'
sha=lambda b:hashlib.sha256(b).hexdigest()
read=lambda p:json.loads((S/p).read_text())
checks={'new_native_calls':0,'new_scientific_module_imports':0,'new_oracle_evaluations':0,'new_model_or_solver_calls':0,'source_mutations':0,'kind':'read-only source identities, retained-event aggregation, and existing-public-integer consistency'}
inv=json.loads((R/'INCREMENT_INVENTORY.json').read_text());assert inv['total_commits']==len(inv['commits'])==14;assert len(inv['files'])==64;assert not inv['production_changes'];checks['increment']={'commits':14,'paths':64,'production_paths':0,'base':inv['base'],'head':inv['head']}
for prefix,name in [('controlled_fresh_process_recovery','SOURCE_MANIFEST.public.json'),('ndu_box_monotonicity_native','SOURCE_MANIFEST.json')]:
 manifest=read(prefix+'/'+name)
 for row in manifest['files']:
  data=(S/prefix/row['filename']).read_bytes();assert len(data)==row['bytes'] and sha(data)==row['sha256']
  if 'lines' in row:assert len(data.splitlines())==row['lines']
 assert sum(row['bytes'] for row in manifest['files'])==manifest['total_bytes']
 checks[prefix+'_source_manifest']={'entries':len(manifest['files']),'all_exact':True,'manifest_sha256':sha((S/prefix/name).read_bytes())}
N='ndu_box_monotonicity_native'
protocol=read(N+'/PROTOCOL.json');qual=read(N+'/qualification/qualification.json');build=read(N+'/qualification/build_receipt.json')
assert sha((S/N/'PROTOCOL.json').read_bytes())==qual['protocol_sha256']
assert sha((S/N/'qualification/build_receipt.json').read_bytes())==qual['build_receipt_sha256']
assert qual['artifact_sha256']==build['artifact_sha256'] and qual['object_sha256']==build['object_sha256']
assert qual['backend_implementation_sha256']==protocol['backend_implementation_sha256']==build['implementation_sha256']
for name,digest in protocol['source_files_sha256'].items():assert sha((S/N/name).read_bytes())==digest
z=(S/N/'qualification/observations.jsonl.gz').read_bytes();assert len(z)==107670 and sha(z)=='87ee926c8ab514ff62982da370462e6ed4dc9d988ad1f243f1454ace0099a562'
raw=gzip.decompress(z);assert len(raw)==2833251 and sha(raw)==qual['observations_sha256'];lines=raw.splitlines();assert len(lines)==18760
categories=Counter();statuses=Counter();digest=hashlib.sha256();named={};equal=[]
for index in range(9380):
 a,b=map(json.loads,lines[2*index:2*index+2]);assert a['event']=='dispatch' and b['event']=='return' and a['index']==b['index']==index+1
 assert len(a['arguments_hex'])==5 and all(re.fullmatch('[0-9a-f]{16}',x) for x in a['arguments_hex'])
 args=[int(x,16) for x in a['arguments_hex']];assert type(a['expected_status']) is int and type(b['observed_status']) is int
 assert a['expected_status']==b['expected_status']==b['observed_status'] and b['matches'] is True and b['accepted'] is (b['observed_status']==1)
 categories[a['category']]+=1;statuses[str(b['observed_status'])]+=1;digest.update((json.dumps([a['category'],args],separators=(',',':'))+'\n').encode())
 if a['category'].startswith('named_'):named[a['category'][6:]]={'inputs':args,'status':b['observed_status'],'accepted':b['accepted']}
 if a['category']=='exact_equality_rational_rescaling':equal.append((args,b['observed_status']))
assert dict(categories)==protocol['case_commitments']['case_counts']==qual['case_commitments']['case_counts']
assert dict(statuses)==qual['observed_status_counts']=={'0':3343,'1':6022,'2':15}
assert digest.hexdigest()==protocol['case_commitments']['case_stream_sha256']==qual['case_commitments']['case_stream_sha256']
assert named=={x['name']:{k:v for k,v in x.items() if k!='name'} for x in qual['named_cases']}
assert equal==[([2,5*k,6*k,3,4],1) for k in range(1,52)]
assert qual['native_abi_dispatched']==qual['native_abi_completed']==9380
assert all(qual[k] is False for k in ['machine_refinement_proof','model_domain_authenticated','uniform_probability_authenticated','runtime_beta_upper_bound_authenticated','actual_NDU_return_evaluated','MCP_route_implemented'])
checks['native_log']={'raw_events':len(lines),'native_dispatch_return_pairs':9380,'statuses':dict(statuses),'named':len(named),'equality_profiles':len(equal),'input_stream_sha256':digest.hexdigest(),'observations_sha256':sha(raw),'gzip_sha256':sha(z),'qualification_sha256':sha((S/N/'qualification/qualification.json').read_bytes()),'host_rejections_reported_by_original_driver':qual['host_rejections_without_native_call'],'host_rejections_have_individual_raw_events':False,'no_corpus_or_oracle_rerun':True}
C='controlled_fresh_process_recovery';rec=read(C+'/RESULT.public.json');handoff=read(C+'/PROCESS_HANDOFF.public.json')
assert rec['status']=='PASS_CONTROLLED_FRESH_PROCESS_NATIVE_RESTORE';assert rec['native_tool_call_counts']=={'weight_artifact_patch':1,'weight_artifact_restore':1};assert rec['HIA_calls']==rec['model_calls']==rec['new_parameter_proposals']==0
assert rec['quality_status'] is None and rec['before']==rec['after'];assert len(rec['before'])==13
assert all(rec[k] is False for k in ['MCP_recovery_route_implemented','active_pointer_created','production_activation','production_crash_recovery_qualified','trusted_external_receipt'])
assert rec['phase1']['python_process']==handoff['phase1_actual_wait']['process'];assert rec['phase2']['python_process']==handoff['phase2_actual_wait']['process']
assert handoff['phase1_actual_wait']['exit_code']==76 and handoff['phase2_actual_wait']['exit_code']==0
assert handoff['phase1_actual_wait']['wait_and_reap_completed'] is True and handoff['phase2_actual_wait']['wait_and_reap_completed'] is True
assert rec['phase1']['python_process']['pid']!=rec['phase2']['python_process']['pid'];assert rec['phase1']['native_process']['pid']!=rec['phase2']['native_process']['pid']
for phase in ['phase1','phase2']:
 assert rec[phase]['native_exit']['normal_eof'] is True and rec[phase]['native_exit']['exit_code']==0 and rec[phase]['native_exit']['cleanup_signals']==[]
assert rec['phase2']['fresh_recovery_from_disk'] is True and rec['phase2']['all_9988_bytes_equal_original_child'] is True
assert rec['phase1']['native_patch_receipt']['reused'] is False and rec['phase2']['native_restore_receipt']['reused'] is False
assert rec['phase2']['native_restore_receipt']['sha256']=='94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
checks['controlled_recovery']={'result_sha256':sha((S/C/'RESULT.public.json').read_bytes()),'execution_sha256':sha((S/C/'EXECUTION.public.json').read_bytes()),'frozen_source_entries':7,'input_identities_unchanged':13,'patch_calls':1,'restore_calls':1,'restored_bytes':9988,'distinct_python_processes':True,'distinct_native_processes':True,'python_actual_exit_codes':[76,0],'quality_status':None,'model_and_HIA_calls':0,'coordinator_survived':True,'production_crash_recovery_qualified':False,'raw_private_RPC_or_artifacts_reread':False}
W=read('weighted_full_layer_interval/RESULT.public.json');assert sha((S/'weighted_full_layer_interval/RESULT.public.json').read_bytes())=='2b1e1fa11b678c6045dff5a7d5ac3e416e82e1e98a91b9c20db20896bfe8624b';rows=W['per_wrong_row'];assert len(rows)==31
ratios=[]
for row in rows:
 assert row['reference_margin']['denominator_power_of_two']==row['change_upper_enclosure']['denominator_power_of_two']==128
 m=int(row['reference_margin']['lower_numerator']);b=int(row['change_upper_enclosure']['upper_numerator']);assert m>b>0
 assert b==sum(int(row[k]['upper_numerator']) for k in ['W1_term','head_term','cross_term'])
 ratios.append((Fraction(m,b),row['row_index']))
minimum=min(ratios);assert minimum==(Fraction(545823199401293393883704198921184427749,292837400673105670280308247949370703108),0)
f=lambda x:Fraction(int(x['numerator']),int(x['denominator']))
budget=W['exact_budget'];T=f(budget['global_limit_squared']);a=f(budget['fixed_ACT_spend']);E=f(budget['remaining_global_squared']);assert a>=0 and E==T-a>0
assert E/T==Fraction(246745353815803630504988262606819318606073284259363682230741,246940225431766489918252188268414340404088112907857619296725)
checks['public_budget_constants']={'bound_rows':31,'all_total_upper_bounds_equal_three_component_sum':True,'all_margin_lower_greater_than_positive_bound_upper':True,'rho_min_row':0,'quoted_rho_min_fraction_matches':True,'quoted_E_over_T_fraction_matches':True,'E_equals_T_minus_fixed_ACT_spend':True,'new_decimal_threshold_computed':False,'new_model_or_GELU_executions':0}
(R/'READONLY_EVIDENCE_CHECKS.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n');print(json.dumps(checks,ensure_ascii=False,indent=2))
