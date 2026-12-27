"""Audit frozen five-arm clock-gate summaries without new model execution.
Uses exact Fraction arithmetic for published enclosures and native qualification.
Does not reexecute private full PMFs or certify external sampling provenance.
"""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,math,sys
root=Path(sys.argv[1]);obs=root/'observed';src=root/'reviewed_source'
PINS={
'RESULT.private.json':'f9493f2e127566af1bc8609ba8e43cf7cc50fb04ecbc256b5ca31d7fc2c60527',
'EMPIRICAL_POOLED_ENCLOSURES.json':'29af9643ffb7593b42af75d0c7d7afb1f2a6745ff87dc50188667bf4b77780fd',
'PAIRED_STATISTICS.json':'182e7f430c4d023eae134a5be1d536700d61f6c3409bf75dbb76aa3fac675f60',
'CLOCK_PROCESS_COST.private.json':'6418662e31c5d29e9870ebaf0a22fed16ec662de04d53f570415bf863c96261e',
'CLOCK_GATE.core.json':'20df0e44d4331a748d0a5a5e134bf42d447ff2ec4675188a7f9f6720c7fddf42',
'GATED_DIRECT.json':'07c38ab5696d0237c5e483453c78f396d911f7ffd79cfa337b0617a249870548',
'GATED_ADAM.json':'1a895404c1c3b025e8820cd584cab0dad9eb0a81c87c3367795eb9d0adbf85d3',
'INDEPENDENT_PROOF.private.json':'87cbb92e7604c1882a931d9683435fdd443911751859c6009e7b6ae68ed8b6f8',
'NATIVE_QUALIFICATION.private.json':'5086a0af453e8223070cf1d9a3a6338a6e5e1039d3d58d48a54bbd716230c626'}
def read(d,n,h):
 b=(d/n).read_bytes();assert hashlib.sha256(b).hexdigest()==h,(n,'HASH')
 return json.loads(b)
documents={n:read(obs,n,h) for n,h in PINS.items()}
emp=documents['EMPIRICAL_POOLED_ENCLOSURES.json'];stat=documents['PAIRED_STATISTICS.json'];run=documents['RESULT.private.json']
cost=documents['CLOCK_PROCESS_COST.private.json'];core=documents['CLOCK_GATE.core.json']
proof=documents['INDEPENDENT_PROOF.private.json'];qualification=documents['NATIVE_QUALIFICATION.private.json']
request=read(src,'CLOCK_REQUEST.private.json','d4437d389b0f74d4ca6fab629400aa42095a13824622ac7a84e2b18507309df7')
freeze=read(src,'CLOCK_FREEZE.private.json','4e8ac37963d0cb1f27e96051a590ab3ec000a7671f5559cf2cd60d7491dc7dfc')
assert hashlib.sha256((src/'fresh_five_clock_v4.py').read_bytes()).hexdigest()=='dcfa38830c896c92c5f2969e572c9debb6726fb70646d11c3b41de0cf0df3040'
labels=('e6','direct','adam','gated_direct','gated_adam')
laws=('learned','independent');cohorts=('iid','ood','pooled')
comparisons={('gated_direct','e6'),('gated_adam','e6'),('gated_direct','gated_adam'),('gated_direct','direct'),('gated_adam','adam')}
expected={(law,cohort,a,b) for law in laws for cohort in cohorts for a,b in comparisons}
assert emp['pairs']==stat['pairs']==run['pairs']==512 and run['worlds']==1024
assert stat['counts']==dict.fromkeys(cohorts,512)
assert stat['interval_coordinates']==stat['binding']['family_size']==15150
assert F(stat['binding']['confidence_failure_alpha'])==F(1,40)
assert F(stat['binding']['CVaR_tail_mass'])==F(1,20) and F(stat['binding']['log_upper'])==15
assert stat['binding']['actual_pair_square_includes_cross_term'] is True
assert all(F(x['eta'])==1 for x in stat['binding']['etas'])
assert stat['binding']['expected_pairs']==512 and stat['input_records']==1024
assert {(law,a,b) for law,a,b in stat['binding']['groups']}=={(l,a,b) for l in laws for a,b in comparisons}
for label in labels:
 assert run['policies'][label]==freeze['policy_pins'][label]
 if label!='e6':assert stat['binding']['candidate_bindings'][label]==run['policies'][label]
 if not label.startswith('gated_'):assert run['models'][label]==request['models'][label]['identity']
for label in ('gated_direct','gated_adam'):
 d=documents['GATED_'+label.removeprefix('gated_').upper()+'.json'];child=label.removeprefix('gated_')
 assert d['policy']==label and d['target_tick']==4 and d['role_map']=={'0':'e6','1':child}
 assert d['parent_checkpoint']==run['models']['e6'] and d['candidate_checkpoint']==run['models'][child]
 assert d['abi']=={'arguments':['parent_word:u64','candidate_word:u64','actual_tick:u64','target_tick:u64'],'returns':'u64','platform':'x86_64-sysv'}
 assert d['entrypoint']=='wsp_clock_select'
 assert d['model_edit_kind']=='conditional_computation_graph_not_new_weight_edit'
 for k in ('clock_kernel','clock_core','clock_object'):assert d[k]==request[k]['identity']
# The proof hashes canonical Core bytes; the retained JSON file also has a newline.
canonical=json.dumps(core,sort_keys=True,separators=(',',':')).encode()
assert hashlib.sha256(canonical).hexdigest()==proof['validation']['core_sha256']
assert proof['outcome']=='proved' and proof['validation']['complete']
assert proof['artifact_binding']['final_image_sha256']==request['clock_kernel']['identity']['sha256']
assert proof['artifact_binding']['object_sha256']==request['clock_object']['identity']['sha256']
assert qualification['passed'] and qualification['native_execution'] and not qualification['native_condition_fallback_to_python']
assert qualification['native_artifact_sha256']==request['clock_kernel']['identity']['sha256']
assert qualification['core_file_sha256']==request['clock_core']['identity']['sha256']
assert len(qualification['observations'])==qualification['native_calls']==255
for o in qualification['observations']:
 p,c,t,k=(int(x,16) for x in o['argument_hex'])
 correct=c if t<=6 and k<=6 and t==k else p
 assert int(o['native_hex'],16)==int(o['expected_hex'],16)==correct
# The evidence checks native semantics, not neural quality or whole-language soundness.
assert not qualification['model_quality_claim'] and not qualification['production_adoption']
assert run['candidate_frozen_unix_ns']==freeze['candidate_frozen_unix_ns']<run['holdout_started_unix_ns']
assert freeze['entropy_acquisitions']==freeze['new_world_or_Actor_calls']==freeze['truth_numeric_file_reads']==0
assert run['entropy_acquisitions']==1 and run['sampling_entropy']['bytes']==16384
assert run['model_updates']==run['checkpoint_writes']==run['old_TRAIN_observation_reads']==run['old_holdout_reads']==0
assert run['all_bound_input_bytes_and_models_unchanged'] and run['passed']
counts=run['counts']
assert counts['original_single_proposal_returns']==counts['PCG64_constructor_attempts']==1024
assert counts['original_rng_choice_calls']==6144 and counts['paired_statistics_updates']==512
assert counts['complete_conditional_PMFs']==run['complete_conditional_PMFs']==10240
for l in labels:assert counts[l+'_full_Actor_predict_attempts']==counts[l+'_full_Actor_predict_returns']
assert sum(counts[l+'_full_Actor_predict_returns'] for l in labels)==counts['policy_callback_returns']==38118
assert sum(counts[l+'_full_Actor_predict_CPU_ns'] for l in labels)==counts['full_Actor_predict_CPU_ns']
assert sum(counts[l+'_full_Actor_predict_wall_ns'] for l in labels)==counts['full_Actor_predict_wall_ns']
gated=15390
assert counts['native_clock_gate_attempts']==counts['native_clock_gate_returns']==gated
assert sum(counts[l+'_native_clock_gate_attempts'] for l in labels if l.startswith('gated_'))==gated
assert sum(counts[l+'_native_clock_CPU_ns'] for l in labels if l.startswith('gated_'))==counts['native_clock_call_CPU_ns']
assert counts['gated_parent_full_word_checks']==13342 and counts['gated_candidate_full_word_checks']==2048
assert counts['gated_parent_full_word_checks']+counts['gated_candidate_full_word_checks']==gated
assert counts['gated_reference_full_Actor_returns']==66
assert counts['repeated_role_state_word_identities']+counts['gated_reference_full_Actor_returns']==gated
assert run['gated_full_prediction_word_mismatches']==0
assert abs(cost['child_user_CPU_seconds']+cost['child_system_CPU_seconds']-cost['child_total_CPU_seconds'])<1e-12
assert cost['returncode']==0 and cost['includes_child_interpreter_imports'] and cost['external_HIA_compilation_excluded']
rows={(r['law'],r['cohort'],r['label']):r for r in emp['rows']}
assert set(rows)=={(l,c,a) for l in laws for c in cohorts for a in labels}
checks=0
for r in rows.values():
 assert not r['population_confidence_interval'] and r['worlds']==(1024 if r['cohort']=='pooled' else 512)
 for k in ('mean','risk','calls','J'):
  lo,hi=map(F,r[k]);assert lo<=hi;checks+=1
 m0,m1=map(F,r['mean']);r0,r1=map(F,r['risk']);c0,c1=map(F,r['calls'])
 assert list(map(F,r['J']))==[m0-r1/4-c1/100,m1-r0/4-c0/100]
diffs=[]
for d in emp['differences']:
 a=rows[(d['law'],d['cohort'],d['candidate'])];b=rows[(d['law'],d['cohort'],d['parent'])]
 calculated={}
 for k in ('mean','risk','calls','J'):
  a0,a1=map(F,a[k]);b0,b1=map(F,b[k])
  expected_i=[b0-a1,b1-a0] if k in ('risk','calls') else [a0-b1,a1-b0]
  identity=d['identity']['calls'] if k=='calls' else d['identity']['payoff'] if k in ('mean','risk') else all(d['identity'].values())
  if identity:expected_i=[F(),F()]
  actual=list(map(F,d['improvement_intervals'][k]));assert actual==expected_i
  assert actual[0]<=actual[1];calculated[k]=actual;checks+=1
 gate=calculated['J'][0]>0 and all(calculated[k][0]>=0 for k in ('mean','risk','calls'))
 assert gate==d['empirical_joint_pass']
 delta={k:[float(x) for x in ([-v[1],-v[0]] if k in ('risk','calls') else v)] for k,v in calculated.items()}
 diffs.append({k:d[k] for k in ('law','cohort','candidate','parent')}|{'delta_candidate_minus_parent':delta,'empirical_joint_pass':gate})
assert {(x['law'],x['cohort'],x['candidate'],x['parent']) for x in diffs}==expected
stats=[]
for s in stat['summaries']:
 assert s['independent_observations']==512 and F(s['candidate_fixed_eta'])==1
 q={k:F(v) for k,v in s['lower_bounds'].items()}
 gate=q['J']>0 and all(q[k]>=0 for k in ('mean','risk','calls'))
 assert gate==s['finite_sample_inequalities_pass']
 stats.append({k:s[k] for k in ('law','cohort','candidate','parent')}|{'joint_gate':gate,'lower_bounds_display':{k:float(v) for k,v in q.items()}})
assert {(x['law'],x['cohort'],x['candidate'],x['parent']) for x in stats}==expected
assert not any(x['joint_gate'] for x in stats)
assert not emp['production_eligible'] and not stat['production_adoption'] and not run['production_eligible']
# Recheck the fixed logarithms using rational positive exponential partial sums.
series=lambda x:sum((F(x)**k/F(math.factorial(k)) for k in range(25)),F())
alpha_checks=[]
for family,log_upper in ((9090,14),(15150,15)):
 s=series(log_upper);rhs=F(2*family)/F(1,40);assert s>rhs
 alpha_checks.append({'family':family,'log_upper':log_upper,'positive_exp_partial_sum_25_terms':str(s),'required_upper_argument':str(rhs),'exact_inequality_passed':True})
timings=[]
for l in labels:
 timings.append({'label':l,'policy_Actor_calls':counts[l+'_full_Actor_predict_returns'],
 'policy_Actor_CPU_seconds':counts[l+'_full_Actor_predict_CPU_ns']/1e9,
 'policy_Actor_wall_seconds':counts[l+'_full_Actor_predict_wall_ns']/1e9,
 'native_gate_calls':counts.get(l+'_native_clock_gate_attempts',0),
 'native_gate_CPU_seconds':counts.get(l+'_native_clock_CPU_ns',0)/1e9,
 'native_gate_wall_seconds':counts.get(l+'_native_clock_wall_ns',0)/1e9,
 'reference_replay_CPU_seconds':counts.get(l+'_reference_replay_CPU_ns',0)/1e9,
 'reference_replay_wall_seconds':counts.get(l+'_reference_replay_wall_ns',0)/1e9,
 'PMF_CPU_seconds_by_law':{law:counts[law+'_'+l+'_PMF_CPU_ns']/1e9 for law in laws},
 'PMF_wall_seconds_by_law':{law:counts[law+'_'+l+'_PMF_wall_ns']/1e9 for law in laws}})
result={'schema':'hepta.wsp.independent-clock-summary-audit.v1','passed':True,
 'arithmetic_interval_checks':checks,'J_identity_rows':30,'difference_rows':30,'joint_gate_rows':30,
 'empirical_joint_passes':sum(x['empirical_joint_pass'] for x in diffs),'finite_sample_joint_passes':sum(x['joint_gate'] for x in stats),
 'native_qualification_cases_rechecked':255,'full_prediction_identity_checks':15390,'non_target_parent_identity_checks':13342,'target_candidate_identity_checks':2048,'prediction_word_mismatches':0,
 'prediction_comparison_fields':['q6','belief','mass33','bank9','logit'],'stored_f64_words_compared_per_prediction':53,'unique_f64_values_per_prediction':50,
 'native_clock_scope':'Routing refinement under explicit checker, ABI, loader and hardware-model assumptions; not a neural-quality theorem.',
 'identity_scope':'Same input public/state and selected original Actor; not equality of outputs on different post-intervention trajectories.',
 'cost_scope':'Single shared run; per-law timings include shared caches and fixed evaluation order and are not isolated per-arm inference benchmarks.',
 'pooled_worlds':1024,'independent_paired_units':512,'parameter_updates':0,'graph_augmentation':True,
 'source_pins':PINS,'model_and_graph_bindings':run['policies'],'core_canonical_sha256':hashlib.sha256(canonical).hexdigest(),
 'chronology_checked':True,'old_test_or_holdout_reads':0,'alpha_checks':alpha_checks,
 'two_study_error_budget':'At most 1/20 for these two prospective families conditional on valid sampling and concentration assumptions; not project-wide.',
 'timings':timings,'whole_child_process_cost':cost,'evaluator_internal_CPU_seconds':run['CPU_seconds'],'evaluator_internal_wall_seconds':run['wall_seconds'],
 'differences':diffs,'statistics':stats,
 'audit_scope':'Exact arithmetic and published bindings/counts/gates; no independent reexecution of private PMFs or verification of external sampling provenance.',
 'new_training_or_model_calls':0,'production_eligible':False}
out=root/'INDEPENDENT_CLOCK_AUDIT.public.json';out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:result[k] for k in ['passed','arithmetic_interval_checks','J_identity_rows','difference_rows','joint_gate_rows','empirical_joint_passes','finite_sample_joint_passes','full_prediction_identity_checks']}))
print(json.dumps({'path':str(out),'bytes':out.stat().st_size,'sha256':hashlib.sha256(out.read_bytes()).hexdigest()}))

