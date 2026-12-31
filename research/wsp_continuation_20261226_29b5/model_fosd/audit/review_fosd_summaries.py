"""Independent summary, binding, native-observation and cost audit of study three.
Uses retained artifacts only. The companion raw-evidence review checks private PMFs.
No training, model execution, new sampling, or statistical retuning.
"""
from pathlib import Path
from fractions import Fraction as F
import json,hashlib,math,time,sys
root=Path(sys.argv[1]);obs=root/'observed';data=obs/'fresh_fosd_holdout_v1';native=root/'native_observed'
cpu,wall=time.process_time(),time.monotonic()
pins={}
def read(folder,name,expected=None):
 b=(folder/name).read_bytes();h=hashlib.sha256(b).hexdigest()
 if expected is not None:assert h==expected,(name,'HASH')
 pins[str((folder/name).relative_to(root))]={'bytes':len(b),'sha256':h}
 return json.loads(b)
run=read(data,'RESULT.private.json','0850c2aee3b792f0003978b2348e5bfa30f16308ab70991ad0057727fda51603')
emp=read(data,'EMPIRICAL_POOLED_ENCLOSURES.json','84a2273506bd205964092c3c8667a6dc0d6a08fce4f2341576555c7701eabc54')
stat=read(data,'PAIRED_STATISTICS.json','972ef799cf0d837b3e16ce5c8de8f4083dfefb1556b6a0e1aece851278f25428')
freeze=read(data,'FROZEN_BINDING.private.json','c58ac7a78bd414916160581c23d7f1d59f8fedabac6181226bbf305724de4535')
request=read(obs,'FOSD_FINAL_REQUEST.private.json','7028224b8c24f67597fd6588e420f15cf8dc514b3d537cfdc81722662920dda7')
cost=read(obs,'FOSD_PROCESS_COST.private.json','5e351ec78288579a4e71dfbf000913cafe8d1e029656fc2ee1801eb07dd5f95d')
raw=read(obs,'RAW_EVIDENCE_REVIEW.public.json','4979ba467bd509fe9aa305c04f59d5f7f7b3f600b0003d0493cd939e133f7a1d')
bound=read(obs,'INDEPENDENT_BOUND_REVIEW.public.json','6294fc0f15648309d394aca779dc39de039c4678f63acb45924e2aafc3ff7e91')
eta=read(obs,'ETA_CALIBRATION.public.json','ed916dc745869638634e151b1a69ebe37c1dec9883755c1545a0f60626cc1bb4')
core=read(native,'LOCAL_FOSD.core.json','bbbbfe839da7b85812c8a2269173f68681d3d766573c63a45c05f9010a20380c')
proof=read(native,'INDEPENDENT_PROOF.private.json','9a1b9cb943217ec6cea82bfa51cbe1f6453ee29b55b4b1066a1b3bfbec99ddf2')
qualification=read(native,'NATIVE_QUALIFICATION.private.json','788399b4681e277c5cc0bdfce41604398981e73ecb86d4cd158d31a52190ecd4')
workload=read(native,'WORKLOAD.json','73b50bc6abadc055cfa708ecf67e62225df460c99f14e6f5460f5f7286a24715')
manifest=read(native,'NATIVE_MANIFEST.private.json','c27de891e49388ae11d572173b0bf70220a9ea2675c4024ad06fc0f45c9d42a3')
labels=('e6','direct','adam','gated_direct','gated_adam','fosd_direct','fosd_adam')
plain=labels[:5];fosd=labels[5:];laws=('learned','independent');cohorts=('iid','ood','pooled')
comparisons={('fosd_direct','e6'),('fosd_adam','e6'),('fosd_direct','fosd_adam'),('fosd_direct','direct'),('fosd_adam','adam'),('fosd_direct','gated_direct'),('fosd_adam','gated_adam')}
expected={(l,c,a,b) for l in laws for c in cohorts for a,b in comparisons}
etas={'iid':F('84757744987112737/72057594037927936'),'ood':F('167173618167992817/144115188075855872'),'pooled':F('2648679530847273/2251799813685248')}
assert run['pairs']==emp['pairs']==stat['pairs']==512 and run['worlds']==1024
assert stat['interval_coordinates']==stat['binding']['family_size']==21210
assert F(stat['binding']['confidence_failure_alpha'])==F(1,40) and F(stat['binding']['log_upper'])==15
assert F(stat['binding']['CVaR_tail_mass'])==F(1,20) and stat['binding']['actual_pair_square_includes_cross_term']
assert stat['counts']==dict.fromkeys(cohorts,512) and stat['input_records']==1024
assert all(F(e['eta'])==etas[e['cohort']] for e in stat['binding']['etas']) and len(stat['binding']['etas'])==36
assert stat['binding']['prefresh_eta_calibration']==request['eta_calibration']['identity']
assert run['candidate_frozen_unix_ns']==freeze['candidate_frozen_unix_ns']<run['holdout_started_unix_ns']
assert freeze['entropy_acquisitions']==freeze['new_world_or_Actor_calls']==freeze['truth_numeric_file_reads']==0
assert run['entropy_acquisitions']==1 and run['sampling_entropy']['bytes']==16384
assert run['model_updates']==run['checkpoint_writes']==run['old_TRAIN_observation_reads']==run['old_holdout_reads_during_new_execution']==0
assert run['design_uses_previous_baseline_holdout_for_eta'] and run['all_bound_input_bytes_and_models_unchanged'] and run['passed']
assert freeze['request']==request
assert freeze['evaluator']['sha256']=='d4f46d7a92046914b75450297499fff0b0358e089d489959cbcadc2c67e5ac2a'
assert request['fosd_guard_module']['identity']['sha256']=='8407021b6d309f10382894a167be1946144c96687e1632203a68c49619302e07'
for label in labels:
 assert run['policies'][label]==freeze['policy_pins'][label]
 if label!='e6':assert run['policies'][label]==stat['binding']['candidate_bindings'][label]
for label in fosd:
 g=read(obs,label.upper()+'.json',run['policies'][label]['sha256']);child=label.removeprefix('fosd_')
 assert g['parent_checkpoint']==run['models']['e6'] and g['candidate_checkpoint']==run['models'][child]
 assert not g['independent_evaluation_law_input'] and not g['hidden_labels_input']
 assert g['new_weight_updates']==0 and g['tick_restriction'] is None
 assert g['model_edit_kind']=='conditional_computation_graph_not_new_weight_edit'
 assert g['guard_module']==request['fosd_guard_module']['identity']
 assert g['native_kernel']==request['fosd_kernel']['identity'] and g['native_object']==request['fosd_object']['identity']
 assert g['native_core']==request['fosd_core']['identity']
canonical=json.dumps(core,sort_keys=True,separators=(',',':')).encode()
assert hashlib.sha256(canonical).hexdigest()==proof['validation']['core_sha256']==manifest['canonical_core_sha256']
assert proof['outcome']=='proved' and proof['validation']['complete']
assert proof['artifact_binding']['final_image_sha256']==request['fosd_kernel']['identity']['sha256']
assert proof['artifact_binding']['object_sha256']==request['fosd_object']['identity']['sha256']
assert len(proof['validation']['obligations'])==5
assert all(o['result']==o['expected'] for o in proof['validation']['obligations'])
assert qualification['passed'] and qualification['native_execution']
assert qualification['native_artifact_sha256']==request['fosd_kernel']['identity']['sha256']
assert len(qualification['observations'])==len(workload['cases'])==qualification['native_calls']==309
selected=0
for o,w in zip(qualification['observations'],workload['cases']):
 pa,ca,cdf,mean,scope=[int(h,16) for h in o['argument_hex']]
 assert [pa,ca,cdf,mean,scope]==w['arguments']
 use=pa in (1,2,3) and ca in (0,4,5) and scope==1 and (cdf&0x7fffffffffffffff)<0x7ff0000000000000 and cdf<=0x8000000000000000 and 0<mean<0x7ff0000000000000
 want=ca if use else pa
 assert want==int(o['expected_action_decimal'])==int(o['native_action_decimal'])==w['expected']['values'][0]
 assert bool(o['uses_candidate'])==use;selected+=use
assert selected==qualification['native_candidate_selections']==34
assert not qualification['model_pmf_proof_constructed_here'] and not qualification['independent_world_law_verified']
assert raw['passed'] and raw['counts']['complete_joint_and_marginal_PMF_checks']==14336
assert raw['counts']['root_FOSD_checks']==2048 and raw['counts']['local_exact_conditional_PMF_pairs']==203
assert bound['passed'] and bound['coordinates_recomputed']==21210 and bound['summary_bounds_verified']==168
counts=run['counts']
assert counts['original_single_proposal_returns']==counts['PCG64_constructor_attempts']==1024
assert counts['original_rng_choice_calls']==6144 and counts['paired_statistics_updates']==512
assert counts['complete_conditional_PMFs']==run['complete_conditional_PMFs']==14336
assert sum(counts[l+'_full_Actor_predict_returns'] for l in plain)==38340
assert sum(counts[l+'_full_Actor_predict_CPU_ns'] for l in plain)==counts['full_Actor_predict_CPU_ns']
assert counts['policy_callback_returns']==38340+sum(counts[l+'_policy_decisions'] for l in fosd)==53798
assert counts['gated_parent_full_word_checks']+counts['gated_candidate_full_word_checks']==counts['native_clock_gate_returns']==15522
assert run['gated_full_prediction_word_mismatches']==0
guard_timings=[]
for label in fosd:
 assert counts[label+'_native_FOSD_attempts']==counts[label+'_native_FOSD_returns']==counts[label+'_policy_decisions']
 assert counts[label+'_selected_child_full_word_checks']==counts[label+'_accepted_stops']==raw['counts'][label+'_accepted']
 assert counts[label+'_selected_parent_full_word_checks']==counts[label+'_parent_fallbacks']==raw['counts'][label+'_fallback']
 assert counts[label+'_parent_Actor_returns']==sum(counts.get(label+'_'+p+'_Actor_returns',0) for p in ('online_parent','conditional_baseline','verification_baseline'))
 assert counts[label+'_candidate_Actor_returns']==counts[label+'_online_candidate_Actor_returns']
 assert counts[label+'_local_proof_attempts']==counts[label+'_local_proof_completions']==raw['counts'][label+'_complete_local_proofs']
 assert counts.get(label+'_local_proof_unavailable',0)==0
 a={'label':label,'policy_decisions':counts[label+'_policy_decisions'],'accepted_stops':counts[label+'_accepted_stops'],'fallbacks':counts[label+'_parent_fallbacks'],'eligible_local_certificates':counts[label+'_local_proof_completions']}
 for role in ('parent','candidate'):
  a[role+'_Actor_calls']=counts[label+'_'+role+'_Actor_returns'];a[role+'_Actor_CPU_seconds']=counts[label+'_'+role+'_Actor_CPU_ns']/1e9
 for purpose in ('online_parent','online_candidate','conditional_baseline','verification_baseline'):
  a[purpose+'_Actor_calls']=counts.get(label+'_'+purpose+'_Actor_returns',0);a[purpose+'_Actor_CPU_seconds']=counts.get(label+'_'+purpose+'_Actor_CPU_ns',0)/1e9
 for k in ('total_guard','local_PMF','CDF','native_FOSD','postevaluation_root_verification'):
  a[k+'_CPU_seconds']=counts[label+'_'+k+'_CPU_ns']/1e9;a[k+'_wall_seconds']=counts[label+'_'+k+'_wall_ns']/1e9
 a['PMF_CPU_seconds_by_law']={law:counts[law+'_'+label+'_PMF_CPU_ns']/1e9 for law in laws}
 a['PMF_wall_seconds_by_law']={law:counts[law+'_'+label+'_PMF_wall_ns']/1e9 for law in laws}
 guard_timings.append(a)
actual_Actor=38340+sum(counts[l+'_'+r+'_Actor_returns'] for l in fosd for r in ('parent','candidate'))+counts['gated_reference_full_Actor_returns']+counts['fosd_reference_full_Actor_returns']
assert actual_Actor==63400
assert abs(cost['child_user_CPU_seconds']+cost['child_system_CPU_seconds']-cost['child_total_CPU_seconds'])<1e-12
assert cost['child_exit_code']==0 and cost['imports_included'] and not cost['HIA_compilation_included']
rows={(r['law'],r['cohort'],r['label']):r for r in emp['rows']}
assert len(rows)==42 and set(rows)=={(l,c,a) for l in laws for c in cohorts for a in labels}
checks=0
for r in rows.values():
 assert not r['population_confidence_interval'] and r['worlds']==(1024 if r['cohort']=='pooled' else 512)
 for k in ('mean','risk','calls','J'):
  lo,hi=map(F,r[k]);assert lo<=hi;checks+=1
 m0,m1=map(F,r['mean']);r0,r1=map(F,r['risk']);c0,c1=map(F,r['calls'])
 assert list(map(F,r['J']))==[m0-r1/4-c1/100,m1-r0/4-c0/100]
diffs=[]
for d in emp['differences']:
 a=rows[d['law'],d['cohort'],d['candidate']];b=rows[d['law'],d['cohort'],d['parent']];calc={}
 for k in ('mean','risk','calls'):
  a0,a1=map(F,a[k]);b0,b1=map(F,b[k]);v=[b0-a1,b1-a0] if k in ('risk','calls') else [a0-b1,a1-b0]
  if d['identity']['calls' if k=='calls' else 'payoff']:v=[F(),F()]
  calc[k]=v
 calc['J']=[calc['mean'][i]+calc['risk'][i]/4+calc['calls'][i]/100 for i in (0,1)]
 for k,v in calc.items():
  assert list(map(F,d['improvement_intervals'][k]))==v,(d['law'],d['cohort'],d['candidate'],d['parent'],k)
  assert v[0]<=v[1];checks+=1
 gate=calc['J'][0]>0 and all(calc[k][0]>=0 for k in ('mean','risk','calls'))
 assert gate==d['empirical_joint_pass']
 delta={k:[float(x) for x in ([-v[1],-v[0]] if k in ('risk','calls') else v)] for k,v in calc.items()}
 diffs.append({k:d[k] for k in ('law','cohort','candidate','parent')}|{'candidate_minus_parent':delta,'empirical_joint_pass':gate})
assert {(x['law'],x['cohort'],x['candidate'],x['parent']) for x in diffs}==expected
statistics=[]
for s in stat['summaries']:
 assert s['independent_observations']==512 and F(s['candidate_fixed_eta'])==etas[s['cohort']]
 q={k:F(v) for k,v in s['lower_bounds'].items()};gate=q['J']>0 and all(q[k]>=0 for k in ('mean','risk','calls'))
 assert gate==s['finite_sample_inequalities_pass']
 statistics.append({k:s[k] for k in ('law','cohort','candidate','parent')}|{'joint_gate':gate,'lower_bound_improvement_display':{k:float(v) for k,v in q.items()}})
assert {(x['law'],x['cohort'],x['candidate'],x['parent']) for x in statistics}==expected
assert not any(x['joint_gate'] for x in statistics)
alpha=[]
for family,logu in ((9090,14),(15150,15),(21210,15)):
 partial=sum((F(logu)**k/F(math.factorial(k)) for k in range(25)),F());required=F(2*family)/F(1,60);assert partial>required
 alpha.append({'family_size':family,'fixed_log_upper':logu,'positive_exp_partial_sum_25_terms':str(partial),'required_argument_for_alpha_1_60':str(required),'passed':True})
qualifiers=[]
for i in range(2):
 q=read(obs,'MECHANICS_QUALIFICATION_'+str(i)+'.private.json',request['mechanics_qualifications'][i]['identity']['sha256'])
 assert q['passed'] and q['qualification_only'] and not q['model_or_hyperparameter_selection'] and q['new_entropy']==q['new_worlds']==0
 qualifiers.append({k:q[k] for k in ('CPU_seconds','wall_seconds','old_seen_worlds','root_PMFS','qualification_only','model_or_hyperparameter_selection','new_entropy','new_worlds','passed')}|
 {'FOSD_accepted_stops':sum(q['counts'].get(l+'_accepted_stops',0) for l in fosd),'source_file_sha256':request['mechanics_qualifications'][i]['identity']['sha256']})
failure=read(obs,'FOSD_QUALIFICATION_FAILURE_v2.private.json','8a56404f10a43cace281e7d91ddfb20b36205421985e1c42a89c02a34711031b')
assert failure['exit_code']==1 and failure['new_entropy']==failure['new_worlds']==failure['old_worlds_executed']==0
out={'schema':'hepta.wsp.independent-fosd-summary-cost-audit.v1','passed':True,'source_pins':pins,
'arithmetic_interval_checks':checks,'row_J_identities':42,'difference_rows':42,'finite_sample_joint_gate_rows':42,
'empirical_joint_passes':sum(d['empirical_joint_pass'] for d in diffs),'finite_sample_joint_passes':0,
'new_weights':0,'graph_augmentation':True,'model_graph_bindings':run['policies'],'fixed_eta_by_cohort':{k:str(v) for k,v in etas.items()},
'old_baseline_holdout_used_for_eta':True,'fresh_pairs':512,'fresh_worlds':1024,'independent_paired_units_for_pooled_statistics':512,
'native_qualification_observations_recomputed':309,'native_qualification_child_selections':34,'producer_reported_codec_checks_not_independently_reexecuted':265,
'native_proof_model_counts':proof['validation']['model_counts'],'native_proof_scope':'Exact Core-to-ELF scalar routing refinement under explicit caller/loader/checker/solver assumptions. PMF correctness and law fidelity are separate.',
'complete_joint_and_marginal_PMF_checks':14336,'own_law_root_FOSD_checks':2048,'local_exact_CDF_certificates':203,
'local_conservative_bound_word_checks':raw['counts']['conservative_bound_word_checks'],'selected_complete_prediction_checks':raw['counts']['full_prediction_provenance_checks'],
'local_proof_unavailable_in_fresh_run':0,'full_original_Actor_calls_including_auxiliary_and_reference':actual_Actor,
'plain_five_arm_Actor_calls':38340,'FOSD_parent_and_candidate_Actor_calls':24972,'clock_reference_Actor_calls':84,'FOSD_reference_Actor_calls':4,
'native_clock_calls':15522,'native_FOSD_calls':15458,'task_N_includes_terminal_decisions':True,'auxiliary_compute_in_original_J':False,
'guard_timings':guard_timings,'guard_constructor_CPU_seconds':counts['FOSD_world_constructor_CPU_ns']/1e9,
'whole_child_process_cost':cost,'evaluator_internal_CPU_seconds':run['CPU_seconds'],'evaluator_internal_wall_seconds':run['wall_seconds'],
'timing_scope':'One shared evaluation; per-law costs reflect shared caches and fixed order. Role and purpose counters overlap; local-PMF and native timers are included in total_guard, post-evaluation root checks are separate. No cross-scope speed ratio.',
'qualification_costs':qualifiers,'qualification_failure_retained':failure,'alpha_reinterpretation_checks':alpha,
'combined_three_family_failure_budget':'At most 1/20 conditional on valid fresh sampling and concentration assumptions. No old numerical bound or nominal alpha changed; not a project-wide guarantee.',
'differences':diffs,'statistics':statistics,'new_model_calls_by_review':0,'new_native_calls_by_review':0,'new_worlds_by_review':0,
'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall,'review_script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
'production_eligible':False}
path=root/'INDEPENDENT_FOSD_AUDIT.public.json';path.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:out[k] for k in ('passed','arithmetic_interval_checks','empirical_joint_passes','finite_sample_joint_passes','full_original_Actor_calls_including_auxiliary_and_reference','CPU_seconds')}))
print(json.dumps({'path':str(path),'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}))
