"""Saved scalar aggregate checks only; no policy/PMF/graph/target import."""
from collections import Counter
from fractions import Fraction as F
import hashlib,json,resource,signal,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent/'old196_joint_gate_filter_proposal_v1'
OUT=Path(__file__).resolve().parent/'FILTER_SAVED_AGGREGATE_INDEPENDENT_REVIEW.json'
checks=0;inputs={}
def check(v):
 global checks
 checks+=1
 if not v:raise ValueError('SAVED_CHECK_'+str(checks))
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def load(name):
 b=(ROOT/name).read_bytes();check(len(b)<=1<<20);inputs[name]=pin(b);return json.loads(b)
def iv(w):
 check(type(w)is list and len(w)==2 and all(type(v)is str and len(v)<3000 for v in w))
 lo,hi=map(F,w);check(lo<=hi);return lo,hi
def delta(a,b):return a[0]-b[1],a[1]-b[0]
def middle(v):return float((v[0]+v[1])/2)
def unwrap(v):
 if v.get('structuredContent')is not None:return v['structuredContent']
 if 'value'in v:return unwrap(v['value'])
 rows=[x['text']for x in v['content']if x['type']=='text'];check(len(rows)==1);return json.loads(rows[0])
def main():
 start=time.monotonic();resource.setrlimit(resource.RLIMIT_CPU,(2,3));resource.setrlimit(resource.RLIMIT_AS,(128<<20,)*2);signal.alarm(5)
 result=load('downloaded_output/RESULT.json');pooled=load('downloaded_output/POOLED_BOUNDS.json')
 cost=load('downloaded_output/POOLED_EXPECTED_COST_BOUNDS.json');qual=load('downloaded_output/SYNTHETIC_QUALIFICATION.json')
 cases=load('downloaded_output/CASE_INDEX.json');manifest=load('downloaded_output/OUTPUT_MANIFEST.json')
 status=unwrap(load('execution/ORIGINAL_SCIENCE_STATUS_01.json'));logs=unwrap(load('execution/ORIGINAL_SCIENCE_LOG_READ_01.json'))
 check(status['job_id']==logs['job_id']=='1a29d46afea-d253-976e')
 check(status['state']=='succeeded' and status['exit_code']==0 and status['output_durable'] and status['output_complete'] and status['terminal_publication_confirmed'] and status['timed_out']is False and status['cancelled']is False)
 for stream in ('stdout','stderr'):
  row=logs[stream];word=bytes.fromhex(row['bytes_hex'])
  check(row['offset']==0 and row['eof']is True and row['next_offset']==row['size']==len(word) and word==row['text'].encode() and status['log_synced'][stream]is True and status['log_truncated'][stream]is False and status['log_errors'][stream]is None and status['log_bytes'][stream]==dict(seen=len(word),stored=len(word)))
 terminal=json.loads(bytes.fromhex(logs['stdout']['bytes_hex']));check(terminal['event']=='wsp0b80-old196-joint-gate-filter-development177-once-v1' and terminal['output_and_ROOT_directory_fsync_completed']is True)
 declared={r['name']:{k:r[k]for k in ('bytes','sha256')}for r in manifest};check(len(declared)==len(manifest)==1427)
 for name in ('RESULT.json','POOLED_BOUNDS.json','POOLED_EXPECTED_COST_BOUNDS.json','SYNTHETIC_QUALIFICATION.json','CASE_INDEX.json'):check(inputs['downloaded_output/'+name]==declared[name])
 check(result['complete']is True and result['synthetic_qualification']==qual)
 check(qual['synthetic_graphs']==6 and qual['policies']==426 and qual['root_flow_calls']==858 and qual['independent_path_comparisons']==852 and qual['independent_scalar_or_PMF_checks']==8520 and qual['mean_hinge_proof_checks']==852 and len(qual['rejections'])==16 and qual['actual_inputs_read']==0)
 split_n=dict(old=1,train=16,validation=16,iid=72,ood=72)
 check(len(cases)==177 and [r['ordinal']for r in cases]==list(range(177)))
 check(len({r['case_id']for r in cases})==177 and sum(r['states']for r in cases)==76984 and Counter(r['split']for r in cases)==split_n and all(r['group']=='development177'for r in cases))
 for i,row in enumerate(cases):check(row['output']==dict(name='development_%03d_POLICY_EVALUATION.json'%i,**declared['development_%03d_POLICY_EVALUATION.json'%i]))
 arms=result['arms'];check(arms==['direct_q147','direct_belief49','direct_joint196','pgd20','pgd100','pgd500','pgd2000'])
 policies=['E6_BASELINE']+['old_'+a for a in arms]+['filtered_'+a for a in arms]
 check(result['policies']==policies and set(pooled)==set(cost)==set(policies))
 check(result['counts']['root_policy_expansions']==result['new_fixed_policy_root_distribution_expansions']==177*15)
 check(result['counts']['all_state_filtered_actions_verified']==76984*7 and result['counts']['parent_PMF_exact_matches']==177 and result['counts']['actual_original_input_files']==2149 and result['counts']['actual_original_input_bytes']==17678198 and result['counts']['sealed_output_read_calls']==1241)
 check(F(result['tail_mass'])==F(1,20) and F(result['common_eta'])==F(84307385024375687,72057594037927936))
 check(result['production_NDU']is False and result['weight_edits']==0 and result['all_worlds_previously_exposed']is True)
 for key in ('new_Actor','new_LP','new_argmax','new_gradient','new_hidden_or_head_forwards','new_worlds','independent_law_reads'):check(result[key]==0)
 axes=set();bounds={};costs={}
 for p in policies:
  row=pooled[p];axes.add(row['world_axis_sha256']);check(row['worlds']==177)
  mean,risk=iv(row['reward_mean_interval']),iv(row['cvar95_interval'])
  check(mean[1]-mean[0]==F(row['reward_mean_width'])<=F(row['mean_width_bound']))
  check(risk[1]-risk[0]==F(row['cvar95_width'])<=F(row['cvar95_width_bound']))
  check(F(row['scale'])==2**128 and F(row['retained_mass_integer'])+F(row['residual_mass_integer'])==2**128)
  bounds[p]=(mean,risk);costs[p]={}
  for k,c in cost[p].items():
   v=iv(c['mean_interval']);check(v[1]-v[0]==F(c['width']));axes.add(c['world_axis_sha256']);costs[p][k]=v
 check(len(axes)==1);rows=[]
 for arm in arms:
  full=result['root_comparison_counts'][arm]
  for key,value in full.items():check(value==sum(result['split_comparison_counts'][s][arm].get(key,0)for s in split_n))
  for split,n in split_n.items():check(result['split_comparison_counts'][split][arm]['worlds']==n)
  for comp in ('old_vs_parent','filtered_vs_parent','filtered_vs_old'):
   for metric in ('mean','cvar95','common_eta_hinge'):check(sum(full.get(comp+'_'+metric+'_delta_'+s,0)for s in ('negative','zero','positive'))==177)
  build=result['construction_counts'][arm]
  check(build['states']==76984 and build['replaced_old_actions']==full['all_state_changed_vs_old'] and build['retained_nonparent_actions']==full['all_state_changed_vs_parent'] and full['all_state_gate_passes']==177)
  check(full.get('filtered_vs_parent_mean_delta_negative',0)==0 and full.get('filtered_vs_parent_common_eta_hinge_delta_positive',0)==0)
  for comp,new,old in [('old_vs_parent','old_'+arm,'E6_BASELINE'),('filtered_vs_parent','filtered_'+arm,'E6_BASELINE'),('filtered_vs_old','filtered_'+arm,'old_'+arm)]:
   cell=result['uniform177_pooled_comparisons'][arm][comp];dm=delta(bounds[new][0],bounds[old][0]);dr=delta(bounds[new][1],bounds[old][1])
   check(iv(cell['mean_delta_interval'])==dm and iv(cell['cvar95_delta_interval'])==dr)
   check(cell['joint_nonregression_proved']==(dm[0]>=0 and dr[1]<=0))
   check(cell['mean_status']==('proved_nonregression'if dm[0]>=0 else 'proved_regression'if dm[1]<0 else 'unresolved'))
   check(cell['risk_status']==('proved_nonregression'if dr[1]<=0 else 'proved_regression'if dr[0]>0 else 'unresolved'))
   for utility in cell['fixed_risk_utility_grid']:
    k=F(utility['kappa']);check(k in (F(0),F(1,4),F(1),F(4)));gain=dm[0]-k*dr[1],dm[1]-k*dr[0]
    check(iv(utility['gain_interval'])==gain)
    check(utility['status']==('proved_positive'if gain[0]>0 else 'proved_negative'if gain[1]<0 else 'unresolved'))
  q=result['qualifications'][arm]
  check(q['directed_bounds']==result['uniform177_pooled_comparisons'][arm]['filtered_vs_parent'] and q['all_177_root_mean_nonregression'] and q['own_uniform177_pooled_CVaR_nonregression_by_common_eta'] and q['individual_world_CVaR_guaranteed']is False and q['production_NDU']is False)
  current='filtered_'+arm;dm=delta(bounds[current][0],bounds['E6_BASELINE'][0]);dr=delta(bounds[current][1],bounds['E6_BASELINE'][1])
  d=costs[current]['expected_decisions'];f=costs[current]['expected_fallback'];pd=costs['E6_BASELINE']['expected_decisions'];qd=d[0]+f[0]-pd[1],d[1]+f[1]-pd[0]
  rows.append(dict(arm=arm,mean_delta_display_approx=middle(dm),pooled_CVaR_delta_display_approx=middle(dr),root_mean_positive_zero_negative=[full.get('filtered_vs_parent_mean_delta_'+s,0)for s in ('positive','zero','negative')],root_CVaR_better_equal_worse=[full.get('filtered_vs_parent_cvar95_delta_'+s,0)for s in ('negative','zero','positive')],filtered_vs_old_root_mean_regressions=full.get('filtered_vs_old_mean_delta_negative',0),expected_fallback_display_approx=middle(f),equal_query_price_extra_calls_display_approx=middle(qd),old_pooled_mean_status=result['uniform177_pooled_comparisons'][arm]['old_vs_parent']['mean_status'],old_pooled_risk_status=result['uniform177_pooled_comparisons'][arm]['old_vs_parent']['risk_status']))
 report=dict(scope='saved scalar aggregate/identity only; no PMF/DP/BFS/model/target import',complete=True,checks=checks,inputs=inputs,original_H_job_id=status['job_id'],original_terminal_stdout=terminal,rows=rows,original_producer_counts=result['counts'],display_numbers_are_approximate_only=True,prices_known=False,new_policy_or_model_computation=0,CPU_seconds=time.process_time(),wall_seconds=time.monotonic()-start)
 raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
 with OUT.open('xb')as f:f.write(raw);f.flush()
 print(json.dumps(dict(checks=checks,report=pin(raw),rows=rows),sort_keys=True))
if __name__=='__main__':main()
