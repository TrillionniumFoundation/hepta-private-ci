"""Original data/parser replay and bounded parameterization diagnostics.

No tokenizer, encoder, learned head, optimizer, or model prediction is executed.
The historical holdout eligibility check precedes any new predictive study.
"""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from original.dataset import rows_for_training
from original.integrity import digest, read_json
from original.resident_row_accounting import row_id
from tensor_reader import read_adapter


def audit(root,output):
 start,cpu=time.monotonic(),time.process_time()
 root=Path(root);out=Path(output);out.mkdir(mode=0o700,exist_ok=False)
 data=read_json(root/'original_job_dataset.json',8<<20)
 job=read_json(root/'job.json');current=read_json(root/'latest_candidate.json');parent=read_json(root/'parent_candidate.json')
 if digest({k:v for k,v in current.items()if k!='candidate_id'})!=current['candidate_id']:
  raise ValueError('original complete current candidate commitment')
 if digest({k:v for k,v in parent.items()if k!='candidate_id'})!=parent['candidate_id']:
  raise ValueError('original complete parent candidate commitment')
 if hashlib.sha256((root/'original_job_dataset.json').read_bytes()).hexdigest()!=job['dataset_sha256']:
  raise ValueError('original job dataset identity')
 if job['window']!=current['window'] or data['frozen_at_ms']!=job['window']['training_end_ms']:
  raise ValueError('original frozen job cutoff')
 rows,excluded=rows_for_training(data,job['window'])
 primary={row_id(r):r for r in rows if r['horizon_sec']==300}
 if len(primary)!=512 or len(data['samples'])!=512:raise ValueError('complete original primary source population')
 samples={s['sample_id']:s for s in data['samples']}
 if len(samples)!=512:raise ValueError('unique original sample identities')
 intervals={};causal_count=0;after_parent=0;history_lengths=[]
 for key,row in primary.items():
  sample=samples[row['sample_id']];history=sample['input_snapshot']['quotes'];known=sample['known_at_ms']
  if (any(q['known_at_ms']>known or q['t']>sample['anchor_ms'] for q in history)
    or any(not 0<b['t']-a['t']<=30000 for a,b in zip(history,history[1:]))
    or digest(sample['input_snapshot'])!=sample['sample_id']):
   raise ValueError('original input causality/gap/identity')
  end=sample['outcome_receipts'][0]['available_at_ms']
  intervals[key]=(history[0]['t'],end)
  after_parent+=history[0]['t']>parent['window']['training_end_ms']
  history_lengths.append(len(history));causal_count+=1
 wanted=current['row_accounting']['applied_row_ids']
 if len(wanted)!=32 or len(set(wanted))!=32 or set(wanted)!=set(job['training_row_ids']):
  raise ValueError('exact32 actually used price training row identities')
 if [r['training_row_id']for r in current['final_price_raw_forward_receipts']]!=wanted:
  raise ValueError('original prediction/gradient receipt order')
 train=[primary[key]for key in wanted]
 for key,old,new in zip(wanted,current['parent_price_forward_receipts'],current['final_price_raw_forward_receipts']):
  row=primary[key]
  if (new['target_class']!=row['target_class'] or new['price_input_id']!=digest(row['state'])
    or old['price_input_id']!=new['price_input_id']
    or old['price_input_profile']!='LEGACY_RAW_CAUSAL_QUOTES_V1'
    or new['price_input_profile']!='LEGACY_RAW_CAUSAL_QUOTES_V1'):
   raise ValueError('same original raw causal PRICE input, target and paired receipts')
 wanted_set=set(wanted);train_intervals=[intervals[key]for key in wanted]
 not_used=[key for key in primary if key not in wanted_set]
 disjoint=[];overlapping=[];intersection_counts=[]
 for key in not_used:
  left,right=intervals[key]
  count=sum(not(right<a or b<left)for a,b in train_intervals)
  intersection_counts.append(count)
  (overlapping if count else disjoint).append(key)
 # Strictly prospective means every input event follows all used TRAIN labels.
 latest_train_label=max(end for _,end in train_intervals)
 prospective=[key for key in not_used if intervals[key][0]>latest_train_label]
 if not set(prospective)<=set(disjoint):raise ValueError('prospective subset of purged replay')
 c,cpin=read_adapter(root/'latest_adapter.safetensors',current['adapter_sha256'])
 p,ppin=read_adapter(root/'parent_adapter.safetensors',parent['adapter_sha256'])
 geometry={}
 for label,factors in [('PARENT',p),('CURRENT',c)]:
  a=[Fraction(float(x))for x in factors['model.scorer.3.A'].reshape(-1)]
  b=Fraction(float(factors['model.scorer.3.B'][0,0]));aa=sum(x*x for x in a)
  conditioning=None if b==0 else (aa+b*b)/(b*b)
  geometry[label]=dict(a_norm_squared=float(aa),b_squared=float(b*b),
   first_order_plain_SGD_metric_condition=None if conditioning is None else float(conditioning),
   condition_exact=None if conditioning is None else dict(numerator=str(conditioning.numerator),denominator=str(conditioning.denominator)),
   scope='Euclidean factor-SGD pullback metric b^2 I + a a^T only. Actual original optimizer is AdamW; its effective conditioning and convergence are not established by this diagnostic.')
 cal=current['price_calibration'];alpha=Fraction(float(cal['model_weight']))
 intercept=[Fraction(float(x))-alpha*Fraction(float(y))for x,y in zip(cal['train_prior_probs'],cal['mean_training_raw_probs'])]
 all_positive=all(x>0 for x in intercept)
 results=dict(schema='hepta.actual-laya-data-and-parameterization-audit.v1',status='COMPLETE',
  original_dataset_bytes=(root/'original_job_dataset.json').stat().st_size,
  original_dataset_sha256=job['dataset_sha256'],source_parser='byte-identical original historical job dataset.py / integrity.py / resident_row_accounting.py',
  original_sample_count=512,original_primary_rows=len(primary),all_horizon_rows=len(rows),excluded_rows=len(excluded),
  original_input_causal_and_gap_checks=causal_count,source_events_after_parent_training_cutoff=after_parent,
  used_price_training_rows=32,matched_original_price_inputs_and_labels=32,
  source_history_min_quotes=min(history_lengths),source_history_max_quotes=max(history_lengths),
  not_used_in_current_price_gradient=len(not_used),
  not_used_with_overlapping_train_information_intervals=len(overlapping),
  purged_nonoverlapping_historical_replay_rows=len(disjoint),
  prospective_after_all_used_train_labels=len(prospective),
  independent_future_performance_observations=0,
  interval_scope='Closed [earliest source input quote event, observed 300s label availability]. Disjoint intervals do not prove stochastic independence or unseen use in other research.',
  source_prefix_files_replayed=False,original_tokenization_replayed=False,
  scalar_head_gauge_geometry=geometry,
  calibration=dict(model_weight=float(alpha),all_affine_probability_intercepts_strictly_positive=all_positive,
   minimum_affine_probability_intercept=float(min(intercept)),
   nonconstant=alpha>0,
   affine_logit_compilation_obstruction_applies=all_positive and alpha>0,
   obstruction_scope='No single finite affine map on all possible class logits can realize this nonconstant probability-affine map globally. This does not exclude arbitrary nonlinear circuit edits or fitting finite examples.'),
  new_neural_forwards=0,neural_gradients=0,new_optimizers=0,weight_writes=0,
  exact_GD_or_AdamW_quality_comparison=False,production_adoption=False)
 private=dict(schema='hepta-laya-replay-row-eligibility.v1',training_rows=train,
  purged_historical_rows=[primary[k]for k in disjoint],prospective_row_ids=prospective,
  excluded_overlap_row_ids=overlapping,all_information_intervals=intervals,
  input_row_ids_follow_original_digest=True,
  caution='No new model evaluation. Historical temporal purge is not independent live efficacy.')
 (out/'PRIVATE_ROWS.json').write_text(json.dumps(private,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n')
 results['body_cpu_seconds']=time.process_time()-cpu;results['body_wall_seconds']=time.monotonic()-start
 results['cost_scope']='Includes private derived row write; excludes imports and final RESULT write'
 (out/'RESULT.json').write_text(json.dumps(results,sort_keys=True,indent=2,allow_nan=False)+'\n')
 print(json.dumps(results,sort_keys=True))
 return results
