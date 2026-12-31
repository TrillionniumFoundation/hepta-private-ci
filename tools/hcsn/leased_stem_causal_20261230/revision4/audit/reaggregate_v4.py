#!/usr/bin/env python3
"""Independent post-hoc arithmetic audit; no Stem/task imports or execution.
Descriptive mechanism diagnostics do not alter preregistered acceptance tests.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import time
import zipfile
import numpy as np

SOURCE_SHA='7cb771b80d4cc314ca3edae0aae04eb4748f3b652c28fbb804b24dfb626bec6a'
RESULT_SHA='14d5fb17a6a18e556751857799c77894c1be7da472e6e4c9c2df2a4bdde953be'
ZIP_SHA='8b0f31ed23f96f2dfb5a3d7725a8cb3f07f2e0794455d3ee24fb11d0a41eef9c'
ARMS=['legacy_stem','legacy_diff','legacy_ema64','bounded_stem','bounded_stem_zero',
 'bounded_stem_frozen','bounded_modes','bounded_modes_zero','bounded_modes_frozen',
 'bounded_compact','bounded_ema64','bounded_lag23','bounded_now']
METHODS=set(ARMS)|{f'{a}_fixed_head_{b}' for a in ['bounded_stem','bounded_modes','legacy_diff']
 for b in ['zero','frozen','swapped']}|{'selected_bounded_stem_stateless','selected_bounded_modes_stateless',
 'known_process_kalman','hidden_state_oracle','last_observation','zero_prior'}

def sha(b): return hashlib.sha256(b).hexdigest()
def sqsum(v): return sum((Fraction.from_float(float(x))**2 for x in v),Fraction(0))

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--output',required=True)
 args=p.parse_args();root=Path(args.root);output=Path(args.output)
 if output.exists():raise FileExistsError(output)
 wall,cpu=time.perf_counter(),time.process_time()
 errors={'absolute':0.,'relative_to_one_plus_expected':0.};comparisons=0
 def equal(observed,expected):
  nonlocal comparisons
  a,b=np.asarray(observed,dtype=float),np.asarray(expected,dtype=float)
  assert a.shape==b.shape and np.isfinite(a).all() and np.isfinite(b).all()
  if a.size:
   delta=np.abs(a-b);relative=delta/(1+np.abs(b))
   errors['absolute']=max(errors['absolute'],float(delta.max()))
   errors['relative_to_one_plus_expected']=max(errors['relative_to_one_plus_expected'],float(relative.max()))
   assert np.max(relative)<=2e-12,(float(delta.max()),float(relative.max()))
  comparisons+=a.size
 sb=(root/'source_bundle.zip').read_bytes();assert sha(sb)==SOURCE_SHA
 rb=(root/'RESULT.json').read_bytes();assert sha(rb)==RESULT_SHA
 zb=(root/'RESULTS.zip').read_bytes();assert sha(zb)==ZIP_SHA
 source=zipfile.ZipFile(io.BytesIO(sb));archive=zipfile.ZipFile(io.BytesIO(zb))
 assert source.testzip() is None and archive.testzip() is None
 assert len(source.namelist())==27 and len(set(source.namelist()))==27
 assert len(archive.namelist())==len(set(archive.namelist()))
 result=json.loads(rb);assert archive.read('RESULT.json')==rb
 freeze=json.loads((root/'PRELAUNCH_FREEZE.json').read_text())
 protocol=json.loads(source.read('tools/hcsn/leased_stem_causal_20261230/revision4/PROTOCOL.json'))
 assert protocol['arms']==ARMS and result['execution_complete'] is True
 assert result['sources']==freeze['sources'] and len(result['sources'])==26
 for name,digest in result['sources'].items():assert sha(source.read(name))==digest
 selection_bytes=archive.read('FROZEN_SELECTION.json');selection=json.loads(selection_bytes)
 head_bytes=archive.read('FROZEN_HEADS.npz');episodes=archive.read('EPISODES.jsonl.gz')
 assert sha(selection_bytes)==result['frozen_selection_sha256']
 assert sha(head_bytes)==result['frozen_heads_sha256']==selection['heads_sha256']
 assert sha(episodes)==result['episodes_sha256']
 assert selection['sources']==result['sources'] and selection['test_generated'] is False
 assert [r['replica'] for r in selection['records']]==list(range(18))
 start=json.loads(archive.read('HOLDOUT_START.json'))
 assert start['completed_training_replicas']==18 and start['frozen_selection_sha256']==sha(selection_bytes)
 assert datetime.fromisoformat(start['at_utc'])>=datetime.fromisoformat(selection['frozen_at_utc'])
 identity=result['identity'];assert identity==json.loads(archive.read('RUNTIME.json'))
 assert selection['runtime_id']==identity['runtime_id'] and selection['core_id']==identity['core_id']
 heads_report=[];candidate_checks=0;exact_selected=0;ranks=defaultdict(list)
 with np.load(io.BytesIO(head_bytes),allow_pickle=False) as heads:
  assert set(heads.files)=={f'r{i}__{a}' for i in range(18) for a in ARMS}
  for record in selection['records']:
   replica=record['replica'];indices=record['selected_hidden']
   assert record==json.loads(archive.read(f'TRAIN_VALIDATION_r{replica}.json'))
   assert len(indices)==8 and len(set(indices))==8 and all(0<=i<64 for i in indices)
   assert record['test_generated'] is False and set(record['arms'])==set(ARMS)
   for family in ['bounded_stem','bounded_modes']:
    choices=[family+'_zero',family+'_frozen']
    assert record['selected_stateless'][family]==min(choices,key=lambda a:record['arms'][a]['selected']['metrics']['mse'])
   for arm in ARMS:
    ar=record['arms'][arm];candidates=ar['all_candidates'];head=heads[f'r{replica}__{arm}']
    assert head.shape==(71,) and head.dtype==np.dtype('<f4') and np.isfinite(head).all()
    parameters=protocol['legacy_ridge'] if arm.startswith('legacy_') else protocol['norm_budgets']
    assert len(candidates)==8 and [r['parameter'] for r in candidates]==parameters
    assert ar['selected_index']==min(range(8),key=lambda j:candidates[j]['metrics']['mse'])
    assert ar['selected']==candidates[ar['selected_index']]
    assert sha(head.tobytes())==ar['selected']['head_sha256']
    metadata=dict(schema='hepta.research.leased-physical71.v4',arm=arm,selected_hidden=indices,
     candidate_parameter=ar['selected']['parameter'],
     metric=('legacy-standardized' if arm.startswith('legacy_') else 'physical-q-and-hidden;no-training-std;nonbias-L2-ball'),
     core_id=identity['core_id'],runtime_id=identity['runtime_id'],rates=identity['mode_rates'],
     mode_weights=identity['mode_weights'],sources=result['sources'],
     action_contract='three-valid-actions;common-positive-bounded-f64;no-fourth-row')
    assert sha(json.dumps(metadata,sort_keys=True).encode()+head.tobytes())==ar['profile_identity']
    exact=sqsum(head[:-1]);norm=math.sqrt(float(exact));d=ar['selected']['diagnostic']
    item=dict(replica=replica,arm=arm,parameter=ar['selected']['parameter'],nonbias_l2=norm,bias=float(head[-1]),
     numerical_rank=ar['fit']['numerical_rank'],validation_mse=ar['selected']['metrics']['mse'],
     validation_action_cost=ar['selected']['metrics']['action_cost'],diagnostic=d,
     selected_hidden=indices,selection_residual_norms=record['selection_residual_norms'])
    ranks[arm].append(ar['fit']['numerical_rank'])
    if not arm.startswith('legacy_'):
     budget=Fraction.from_float(float(ar['selected']['parameter']))
     assert exact<=budget**2;exact_selected+=1
     assert exact==Fraction(int(d['exact_nonbias_square_sum']['numerator']),int(d['exact_nonbias_square_sum']['denominator']))
     equal(norm,d['stored_nonbias_l2']);equal(float(head[-1]),d['stored_bias'])
     for candidate in candidates:
      cd=candidate['diagnostic'];b=Fraction.from_float(float(candidate['parameter']))
      value=Fraction(int(cd['exact_nonbias_square_sum']['numerator']),int(cd['exact_nonbias_square_sum']['denominator']))
      assert value<=b*b and cd['exact_norm_within_budget'] is True
      assert cd['ridge_floor']==protocol['ridge_floor'] and cd['total_multiplier']>=protocol['ridge_floor']
      assert 0<=cd['storage_corrections']<=4;candidate_checks+=1
     item['train_mse_from_logged_primal']=d['numerical_primal']-protocol['ridge_floor']*float(exact)
    if arm=='legacy_diff':
     # Exact real-coordinate identity: d0=2*q0-1; di=qi-q(i-1).
     values=[Fraction.from_float(float(v)) for v in head];qweight=[]
     for channel in range(4):
      z=values[15*channel:15*(channel+1)]
      qweight.extend([2*z[0]-z[1]]+[z[i]-z[i+1] for i in range(1,14)]+[z[14]])
     qweight.extend(values[60:70])
     item['equivalent_physical_q_nonbias_l2']=math.sqrt(float(sum((x*x for x in qweight),Fraction(0))))
     item['equivalent_physical_q_bias']=float(values[-1]-sum((values[15*c] for c in range(4)),Fraction(0)))
    heads_report.append(item)
 assert len(heads_report)==234 and exact_selected==180 and candidate_checks==1440
 pools=defaultdict(lambda:defaultdict(list));targets=defaultdict(list);seen=set();input_hashes=set()
 with gzip.open(io.BytesIO(episodes),'rt',encoding='utf-8') as stream:
  for line in stream:
   row=json.loads(line);key=(row['replica'],row['split']);index=(row['replica'],row['split'],row['episode'],row['query'])
   assert index not in seen and 0<=row['replica']<18 and row['split'] in ['test_id','test_shift'] and 0<=row['episode']<128 and row['query']==47
   seen.add(index);assert len(row['input_sha256'])==64;input_hashes.add(row['input_sha256'])
   assert set(row['methods'])==METHODS
   targets[key].append(row['target'])
   for method,values in row['methods'].items():
    pools[key][method].append([values[k] for k in ['prediction','action','raw_action','q24_action','score_max_abs','mse','action_cost','hindsight_regret']])
 assert len(seen)==4608 and len(input_hashes)==4608 and len(pools)==36
 panel_lookup={(x['replica'],x['split']):x for x in result['holdout_records']}
 assert set(panel_lookup)==set(pools)
 recomputed={};mechanism={};mismatches={'raw':0,'q24':0};penalty=protocol['action_penalty']
 for key in sorted(pools):
  r,split=key;y=np.asarray(targets[key]);assert y.shape==(128,)
  panel=panel_lookup[key];assert panel['count']==128 and set(panel['methods'])==METHODS
  assert panel==json.loads(archive.read(f'HOLDOUT_r{r}_{split}.json'))
  assert panel['frozen_selection_sha256']==sha(selection_bytes)
  recomputed[key]={};mechanism[key]={}
  kalman=np.asarray(pools[key]['known_process_kalman'])[:,0]
  actions=np.array([-1,0,1]);hindsight=np.min((y[:,None]+actions)**2+penalty*actions**2,axis=1)
  bayes_scores=-2*kalman[:,None]*actions-(1+penalty)*actions**2
  bayes_action=actions[np.argmax(bayes_scores,axis=1)]
  for method,rows in pools[key].items():
   a=np.asarray(rows,dtype=float);pred=a[:,0]
   raw=-2*pred[:,None]*actions-(1+penalty)*actions**2
   bounded=raw/np.maximum(1.,np.max(np.abs(raw),axis=1))[:,None]
   chosen=actions[np.argmax(bounded,axis=1)];raw_action=actions[np.argmax(raw,axis=1)]
   q24_action=actions[np.argmax(np.rint(bounded*2**24),axis=1)]
   equal(a[:,1],chosen);equal(a[:,2],raw_action);equal(a[:,3],q24_action)
   equal(a[:,4],np.max(np.abs(bounded),axis=1));assert np.abs(bounded).max()<=1
   loss=(pred-y)**2;cost=(y+chosen)**2+penalty*chosen**2
   equal(a[:,5],loss);equal(a[:,6],cost);equal(a[:,7],cost-hindsight)
   rm=int(np.sum(chosen!=raw_action));qm=int(np.sum(chosen!=q24_action))
   mismatches['raw']+=rm;mismatches['q24']+=qm
   stats=dict(mse=float(loss.mean()),action_cost=float(cost.mean()),hindsight_regret=float((cost-hindsight).mean()),
    nonzero_action_fraction=float(np.mean(chosen!=0)),maximum_bounded_score=float(np.abs(bounded).max()),
    bounded_argmax_mismatches=rm,q24_action_mismatches=qm)
   assert set(stats)==set(panel['methods'][method])
   for metric,value in stats.items():equal(value,panel['methods'][method][metric])
   recomputed[key][method]=stats
   residual=pred-kalman;future_noise=kalman-y
   excess=2*kalman*(chosen-bayes_action)+(1+penalty)*(chosen**2-bayes_action**2)
   assert excess.min()>=-2e-12
   decomposition=float(np.mean(residual**2))+float(np.mean(future_noise**2))+2*float(np.mean(residual*future_noise))
   equal(decomposition,loss.mean())
   mechanism[key][method]=dict(mse=float(loss.mean()),action_cost=float(cost.mean()),
    error_to_known_process_mean=float(np.mean(residual**2)),mean_error_to_known_process_mean=float(residual.mean()),
    error_variance_around_its_mean=float(np.var(residual)),logged_kalman_residual_mse=float(np.mean(future_noise**2)),
    empirical_cross_term=2*float(np.mean(residual*future_noise)),conditional_action_excess=float(excess.mean()),
    action_disagreement_with_known_process_mean=float(np.mean(chosen!=bayes_action)),
    missed_action_fraction=float(np.mean((chosen==0)&(bayes_action!=0))),
    spurious_action_fraction=float(np.mean((chosen!=0)&(bayes_action==0))),
    wrong_direction_fraction=float(np.mean(chosen*bayes_action<0)),
    oracle_threshold_near_fraction=float(np.mean(np.abs(np.abs(kalman)-(1+penalty)/2)<.1)),
    prediction_abs_max=float(np.abs(pred).max()),prediction_abs_q99=float(np.quantile(np.abs(pred),.99)),
    prediction_abs_over8_count=int(np.sum(np.abs(pred)>8)))
   if method.startswith('selected_'):
    family=method[len('selected_'):-len('_stateless')]
    selected=selection['records'][r]['selected_stateless'][family]
    equal(a,np.asarray(pools[key][selected]))
 gates={};aggregate={};mechanism_aggregate={}
 for split in ['test_id','test_shift']:
  aggregate[split]={};mechanism_aggregate[split]={}
  for method in sorted(METHODS):
   aggregate[split][method]={}
   for metric in ['mse','action_cost','hindsight_regret','nonzero_action_fraction']:
    value=float(np.mean([recomputed[r,split][method][metric] for r in range(18)]))
    equal(value,result['summary']['methods'][split][method][metric]);aggregate[split][method][metric]=value
   ma={metric:float(np.mean([mechanism[r,split][method][metric] for r in range(18)]))
    for metric in mechanism[0,split][method] if metric not in ['prediction_abs_max','prediction_abs_over8_count','prediction_abs_q99']}
   ma['prediction_abs_max']=max(mechanism[r,split][method]['prediction_abs_max'] for r in range(18))
   ma['prediction_abs_over8_count']=sum(mechanism[r,split][method]['prediction_abs_over8_count'] for r in range(18))
   pooled=np.concatenate([np.asarray(pools[r,split][method])[:,0] for r in range(18)])
   ma['prediction_abs_q99']=float(np.quantile(np.abs(pooled),.99));mechanism_aggregate[split][method]=ma
  for comparator in ['legacy_stem','legacy_diff','selected_bounded_modes_stateless']:
   for metric,margin in [('mse',.01),('action_cost',.005)]:
    values=np.array([recomputed[r,split][comparator][metric]-recomputed[r,split]['bounded_modes'][metric] for r in range(18)])
    count=int(np.sum(values>margin));probability=sum(math.comb(18,k) for k in range(count,19))/2**18
    mean=float(values.mean());se=float(values.std(ddof=1)/np.sqrt(18));name=split+':'+comparator+':'+metric
    old=result['summary']['primary_contrasts'][name]
    for actual,expected in [(values,old['values']),(mean,old['mean']),(count,old['above_margin_replicas']),
     (probability,old['one_sided_sign_p']),([mean-2.10981557783*se,mean+2.10981557783*se],old['approximate_95_percent_t_interval'])]:equal(actual,expected)
    passes=probability<.05/12 and mean>margin;assert passes==old['passes']
    gates[name]=dict(values=values.tolist(),mean=mean,above_margin_replicas=count,
     one_sided_sign_p=probability,practical_margin=margin,passes=passes)
 assert len(gates)==12 and sum(x['passes'] for x in gates.values())==result['summary']['gates_passed']==1
 assert not result['summary']['all_twelve_gates_pass']
 costs=result['cost'];expected={}
 for split,count in [('train',64),('validation',32),('test_id',128),('test_shift',128)]:
  for flavor in ['stem_full','stem_zero','stem_frozen']:expected[split+':'+flavor]=18*count*48
  if split.startswith('test_'):expected[split+':state_swap']=18*count
 assert costs['attempted_calls']==costs['completed_calls']==expected
 assert sum(expected.values())==costs['total_forward_calls']==916992
 assert costs['svd_calls']==18*13==234 and costs['ridge_candidates']==18*13*8==1872
 assert costs['candidate_validation_rows']==18*13*8*32==59904
 assert costs['linear_feature_events']==18*(64+32+128+128)*48==304128
 assert costs['native_calls']==costs['gradient_steps']==0
 diagnostics=dict(selected_budget_histograms={a:dict(Counter(str(h['parameter']) for h in heads_report if h['arm']==a)) for a in ARMS},
  numerical_rank_ranges={a:[min(v),max(v)] for a,v in ranks.items()},
  selected_head_max_abs_bias={a:max(abs(h['bias']) for h in heads_report if h['arm']==a) for a in ARMS},
  selected_head_nonbias_norm_ranges={a:[min(h['nonbias_l2'] for h in heads_report if h['arm']==a),max(h['nonbias_l2'] for h in heads_report if h['arm']==a)] for a in ARMS})
 audit=dict(schema='hepta.leased-physical-readout.independent-arithmetic-audit.v1',at_utc=datetime.now(timezone.utc).isoformat(),
  source_bundle_sha256=SOURCE_SHA,result_sha256=RESULT_SHA,results_zip_sha256=ZIP_SHA,
  audit_script_sha256=sha(Path(__file__).read_bytes()),verified=True,
  coverage=dict(source_files=26,archive_source_files_including_theory=27,training_replicas=18,
   selected_heads=234,selected_constrained_heads_recomputed_exactly=180,
   unselected_and_selected_constraint_records_checked=1440,holdout_rows=4608,methods=28,panels=36,primary_gates=12,
   scalar_comparisons=int(comparisons),argmax_mismatches=mismatches),
  arithmetic_errors=errors,summary=aggregate,gates=gates,head_diagnostics=diagnostics,
  selected_head_details=heads_report,mechanism_descriptive=mechanism_aggregate,
  mechanism_per_replica=[dict(replica=r,split=s,methods=mechanism[r,s]) for r,s in sorted(mechanism)],
  scientific_costs=costs,
  audit_cost=dict(wall_seconds=time.perf_counter()-wall,cpu_seconds=time.process_time()-cpu,
   peak_RSS_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
   model_forward_calls=0,task_generations=0,svd_calls=0,gradient_steps=0,seed_trials=0),
  scope=['Recomputes stored outputs and frozen head arithmetic;does not independently regenerate all model predictions.',
   'Selected head bytes permit exact norm reconstruction;1440 candidate norm records are internally checked but unselected head bytes were not retained.',
   'Conditional-mean/action decompositions are post-hoc descriptive diagnostics;no new acceptance gate or threshold selection.',
   'MSE-to-Kalman error does not identify finite-sample versus approximation/information limits without a new intervention.',
   'No clipping,retraining,seed selection,profile change,native HIA execution,production owner adoption or RSI claim.'])
 output.write_text(json.dumps(audit,indent=2,sort_keys=True,allow_nan=False)+'\n')
 print(json.dumps({k:audit[k] for k in ['verified','coverage','arithmetic_errors','head_diagnostics','audit_cost']}))

if __name__=='__main__':main()
