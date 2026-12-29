"""Existing public arithmetic only; no scientific execution or private weights."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,math
D=Path(__file__).resolve().parent;S=D/'new_sources';pins={};checks=[]
def read(n):
 raw=(S/n).read_bytes();pins[n]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()};return json.loads(raw)
def check(ok,name):
 if not ok:raise AssertionError(name)
 checks.append(name)
def close(a,b,name):check(math.isclose(a,b,rel_tol=0,abs_tol=1e-15),name)
fields=[('J','J',1),('mean','mean',1),('risk_reduction','risk',-1),('calls_reduction','calls',-1)]
arms=[]
for mode,run in [('unconstrained','full_train_v2'),('ball','full_train_v1')]:
 d=read('belief49_comparison/'+mode+'/'+run+'/QUALITY_SUMMARY.public.json')
 check(d['completed'] and d['all128_baseline_PMFS_exactly_replayed'],mode+' complete baseline')
 check(d['heldout_reads']==d['new_worlds']==d['new_training_steps']==0 and not d['production_adoption'],mode+' development scope')
 base=d['arms']['E6']['metrics'];calls=0
 for name,a in d['arms'].items():
  m=a['metrics'];imp=a['improvement_vs_E6'];tag=mode+' '+name
  close(m['J'],m['mean']-m['risk']/4-m['calls']/100,tag+' J identity display')
  close(imp['J'],imp['mean']+imp['risk_reduction']/4+imp['calls_reduction']/100,tag+' delta J display')
  for k,metric,sign in fields:close(imp[k],sign*(m[metric]-base[metric]),tag+' '+k+' difference display')
  calls+=d['counts'][name+'_Actor_calls']
  if name!='E6':
   check(imp['J']<0 and not a['endpoint_budget']['proposal_post_gate_passed'],tag+' negative global J and rejected proposal')
   check(a['endpoint_budget']['within_L2_one']==(mode=='ball'),tag+' L2 admission')
   check(a['protection_action_failures']==(17 if mode=='ball' else 13),tag+' protected action failures')
   arms.append({'mode':mode,'method':name,'J_improvement_display':imp['J'],'protection_action_failures':a['protection_action_failures'],'within_L2_one':a['endpoint_budget']['within_L2_one']})
 check(calls==d['counts']['complete_Actor_calls'],mode+' all Actor calls')
 check(d['counts']['complete_world_PMFs']==128*len(d['arms']),mode+' all PMFs')
m=read('full_mlp_baseline/actual_v1/RESULT.public.json');t=read('full_mlp_baseline/train_v1/RESULT.public.json')
check(m['completed'] and t['completed'],'full MLP complete')
metrics={}
for name,a in m['arms'].items():
 vals={k:F(v['exact']) for k,v in a['metrics'].items()};metrics[name]=vals
 check(vals['J']==vals['mean']-vals['risk']/4-vals['calls']/100,name+' exact J identity')
 for k,v in a['metrics'].items():check(float(vals[k])==v['display'],name+' '+k+' exact/display agreement')
base=metrics['E6'];new=metrics['full_mlp_adam_1024'];a=m['arms']['full_mlp_adam_1024']
for k,metric,sign in fields:
 delta=F(a['improvement_vs_E6'][k]['exact'])
 check(delta==sign*(new[metric]-base[metric]),'full MLP exact '+k+' difference')
 check(delta<0,'full MLP exact '+k+' degradation')
 check(float(delta)==a['improvement_vs_E6'][k]['display'],'full MLP '+k+' display agreement')
trained=t['methods']['full_mlp_adam_1024']
check(trained['changed_F64_words']==4324 and trained['steps']==1024,'full MLP parameter/step counts')
check(F(trained['stored_delta_norm_squared_exact'])==F(a['endpoint_budget']['stored_L2_squared_exact'])<1,'full MLP exact L2 admission')
check(trained['candidate_checkpoint']==m['checkpoint_pins']['full_mlp_adam_1024'],'full MLP same trained/evaluated checkpoint')
check(a['target_action_failures']==0 and a['protection_action_failures']==21 and not a['post_gate_passed'],'full MLP protected actions fail')
check(trained['final_objective']['total']<t['initial_objective'],'full MLP proxy decreased')
check(m['counts']['complete_Actor_calls']==m['counts']['E6_Actor_calls']+m['counts']['full_mlp_adam_1024_Actor_calls']==2830,'full MLP all calls')
check(m['heldout_reads']==m['new_worlds']==0 and not m['production_adoption'],'full MLP development scope')
c=read('composition_counterexample/RESULT.public.json');post=read('composition_counterexample/POSTHOC_SUMMARY.public.json')
norm={k:F(v) for k,v in c['stored_delta_L2_squared'].items()}
check(norm['composed']==norm['Q46']+norm['B17']<1,'disjoint exact squared L2 additivity')
check(c['changed_F64_words']['composed']==c['changed_F64_words']['Q46']+c['changed_F64_words']['B17']==63,'disjoint word counts')
check(c['expected_change_conflicts']==[] and c['missing_or_different_expected_changes']=={},'coordinate edits present')
check(len(c['actual_action_changes'])==post['union_support_action_changes']==34,'34 union changes')
check(sum(x['candidate_reached'] for x in c['actual_action_changes'])==post['candidate_actual_positive_support_action_changes']==33,'33 reached changes')
check(len(c['unexpected_action_changes'])==post['additional_union_action_changes']==26,'26 extra changes')
check(len(c['new_candidate_states'])==post['new_candidate_states']==9,'nine new states')
check(len(c['removed_parent_states'])==post['removed_parent_states']==36,'36 removed states')
check(len(c['worlds_with_nonzero_joint_PMF_interaction'])==post['worlds_with_nonzero_joint_PMF_interaction']==23,'23 distribution interactions')
counts=c['counts']
check(counts['complete_Actor_calls']==counts['E6_flow_Actor_calls']+counts['E6_diagnostic_Actor_calls']+counts['composed_flow_Actor_calls']+counts['composed_diagnostic_Actor_calls']==2790,'all actual and counterfactual Actor calls')
check(counts['complete_world_PMFs']==2*128,'all composed PMFs')
inter={k:F(v) for k,v in c['factorial_metric_interaction'].items()}
check(inter['J']==inter['mean']-inter['risk']/4-inter['calls']/100,'exact factorial J identity')
check(all(v!=0 for v in inter.values()),'all four exact factorial interactions nonzero')
for k,v in inter.items():check(float(v)==post['factorial_raw_metric_interaction_display'][k],'factorial '+k+' exact/display agreement')
imp=c['improvements_display']['composed']
close(imp['J'],imp['mean']+imp['risk_reduction']/4+imp['calls_reduction']/100,'composed delta J display')
check(imp['J']>0 and imp['mean']<0 and not post['four_metric_TRAIN_quality_condition_passed'],'positive J fails four metric gate')
check(not c['production_adoption'] and not c['population_quality_proven'] and c['new_holdout_reads']==c['new_training_steps']==c['new_worlds']==0,'composition development scope')
out={'schema':'hepta.main-fa24-public-arithmetic-review.v1','passed':True,'checks':len(checks),'check_names':checks,
 'source_commit':'fa24ba17912cf340026b16662e2a3682af198858','input_identities':pins,'belief49_four_method_arms':arms,
 'full_MLP_all_four_quality_improvements_exactly_negative':True,'composition_norm_additivity_exact':True,
 'composition_factorial_interactions_exactly_nonzero':True,
 'composition_quality_signs_from_public_displays_not_private_PMF_recalculation':True,
 'scientific_candidate_imports':0,'new_model_optimizer_target_native_calls':0,'private_parameter_or_PMF_files_read':0,
 'scope':'saved public arithmetic and accounting only; not independent full model replay'}
(D/'PUBLIC_ARITHMETIC_REVIEW.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in out.items() if k not in ('check_names','input_identities')}))
