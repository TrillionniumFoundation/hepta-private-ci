"""Versioned TRAIN-only solver/decoder gates; original four sources stay frozen."""
import argparse
import json
from pathlib import Path
import time
import numpy as np
from common import ALPHAS,SCHEMA,load_plan,sha_file,sources,write_json
from data import load_view
from fit import compressed,pack,infer,metrics
from solver_candidates import candidate_heads_solver_safe,require_selected_heads
EXTENSION_SCHEMA='hepta.hcsn.worker-cost-candidate-admissibility.v2'
ADMISSIBILITY_ERRORS=('duration exceeds declared int64-ms scope','nonfinite head output')
def admissible_infer(x,patch,excluded,kind,key,fold,inverse=None):
 try:return infer(x,patch)
 except ValueError as error:
  if str(error) not in ADMISSIBILITY_ERRORS:raise
  import torch
  with torch.no_grad():
   inputs=torch.as_tensor(x,dtype=torch.float32)
   cost=torch.nn.functional.linear(inputs,torch.from_numpy(patch['cost_weight']),torch.from_numpy(patch['cost_bias'])).numpy().reshape(-1)
   exits=torch.nn.functional.linear(inputs,torch.from_numpy(patch['exit_weight']),torch.from_numpy(patch['exit_bias'])).numpy()
  limit=float(np.log1p((2**63-1)/1000.));bad=(~np.isfinite(cost))|(~np.isfinite(exits).all(1))|(cost>limit)
  finite=cost[np.isfinite(cost)]
  excluded[kind].setdefault(key,[]).append(dict(fold=fold,partition='training_internal_validation',reason=str(error),excluded_from_all_folds=True,
   unique_validation_inputs=len(x),invalid_unique_inputs=int(bad.sum()),invalid_physical_presentations=int(bad[inverse].sum()) if inverse is not None else None,
   declared_max_log_location=limit,observed_max_finite_log_output=float(finite.max()) if len(finite) else None))
  return None
def complete_scores(scores,excluded,total_groups):
 result={kind:{key:row['sum']/row['groups'] for key,row in table.items() if key not in excluded[kind] and row['groups']==total_groups} for kind,table in scores.items()}
 if any(not table for table in result.values()):raise ValueError('no fully evaluated admissible candidate')
 return result
def fit(args):
 import torch
 torch.set_num_threads(args.cpu_threads)
 root=Path(args.output);plan=load_plan(root);destination=root/'fit'/args.arm
 protocol_path=Path(__file__).with_name('SOLVER_ADMISSIBILITY_EXTENSION_V1.json');protocol=json.loads(protocol_path.read_text())
 if args.arm not in protocol['applicable_arms']:raise ValueError('arm not declared for solver extension')
 for name,expected in protocol['source_files'].items():
  if sha_file(Path(__file__).with_name(name))!=expected:raise ValueError('solver extension source changed')
 if (destination/'selection.json').exists():raise FileExistsError('selection already frozen')
 hidden=None;feature_receipt=None
 if args.arm!='metadata':
  feature_receipt=json.loads((root/'features'/(args.arm+'.json')).read_text())
  if feature_receipt['plan_sha256']!=sha_file(root/'plan.json') or sha_file(feature_receipt['path'])!=feature_receipt['sha256']:raise ValueError('feature binding changed')
  with np.load(feature_receipt['path'],allow_pickle=False) as a:hidden=a['hidden'].copy()
 started=time.perf_counter();scores={'cost':{},'failure':{}};folds=[];excluded={'cost':{},'failure':{}};total_groups=0
 for fold in plan['folds']:
  name=fold['name'];train=load_view(plan,name,'fit');validation=load_view(plan,name,'validation');total_groups+=len(np.unique(validation['group']))
  cost,failure,stats,_,_=candidate_heads_solver_safe(train,hidden,fold_name=name,phase='training_internal_fit')
  for key,rejected in stats['solver_failures'].items():
   excluded['failure'].setdefault(key,[]).append(rejected)
  vx,vinv,_,_,_=compressed(validation,hidden);fold_scores={}
  for kind,heads in [('cost',cost),('failure',failure)]:
   for key,head in heads.items():
    cw,cb=head if kind=='cost' else cost['constant'];fw,fb=head if kind=='failure' else failure['constant']
    unique=admissible_infer(vx,pack(cw,cb,fw,fb),excluded,kind,key,name,vinv)
    if unique is None:
     fold_scores[kind+':'+key]=dict(status='inadmissible',reason=excluded[kind][key][-1]['reason']);continue
    pred={k:(v[vinv] if isinstance(v,np.ndarray) else v) for k,v in unique.items()}
    result=metrics(validation,pred);metric='group_log_mse' if kind=='cost' else 'group_brier'
    row=scores[kind].setdefault(key,dict(sum=0.,groups=0));row['sum']+=result[metric]*result['request_groups'];row['groups']+=result['request_groups']
    fold_scores[kind+':'+key]=result[metric]
  folds.append(dict(name=name,training_statistics=stats,validation_rows=len(validation['log_duration']),scores=fold_scores))
  print(json.dumps(dict(event='training_fold_complete',arm=args.arm,fold=name,unique_fit_inputs=stats['unique_input_rows'],rank=stats['numerical_rank'])),flush=True)
 selection_scores=complete_scores(scores,excluded,total_groups)
 selected={kind:min(table,key=table.get) for kind,table in selection_scores.items()}
 train=load_view(plan,'final','fit');cost,failure,stats,_,_=candidate_heads_solver_safe(train,hidden,fold_name='final_training_refit',phase='training_final_fit')
 require_selected_heads(selected,cost,failure)
 patch=pack(*cost[selected['cost']],*failure[selected['failure']])
 selection=dict(schema=SCHEMA,arm=args.arm,selected=selected,training_only_scores=selection_scores,folds=folds,final_fit_statistics=stats,
  plan_sha256=sha_file(root/'plan.json'),feature_receipt=feature_receipt,phase_sources=sources(),
  fitting_extension=dict(schema=EXTENSION_SCHEMA,source_sha256=sha_file(__file__),solver_candidate_source_sha256=sha_file(Path(__file__).with_name('solver_candidates.py')),decoder_gate_source_sha256=sha_file(Path(__file__).with_name('fit_admissible.py')),protocol_sha256=sha_file(protocol_path),full_training_solver_failures=stats['solver_failures'],excluded=excluded,required_validation_group_presentations=total_groups,policy='Every alpha attempted in every TRAIN fold; only named original PCG nonconvergence or existing decoder violations reject a whole head candidate; keep cost independent; never rank partial folds; original tolerances/grid unchanged; selected full-training refit failure stays fatal'),
  selection_metrics={'cost':'pooled request-group mean squared log-duration error','failure':'pooled request-group mean Brier error'},
  alphas=list(ALPHAS),development_used_for_selection=False,worker_test_used=False,
  frontend_trained=False,body_trained=False,readout_only=True,
  cost_decoder='explicit max(log_location,0), then expm1 *1000; not arithmetic expected latency',
  failure_scope='conditional qualified uncensored durable process exit',training_seconds=time.perf_counter()-started)
 write_json(destination/'selection.json',selection)
 np.savez_compressed(destination/'head_patch.npz',**patch,selection_sha256=np.asarray(sha_file(destination/'selection.json')))
 # Held-out worker development outcomes are opened only after immutable selection.
 dev=load_view(plan,'final','validation')
 results={}
 for name,data in [('train',train),('development',dev)]:
  ux,inv,_,_,_=compressed(data,hidden);unique=infer(ux,patch);pred={k:(v[inv] if isinstance(v,np.ndarray) else v) for k,v in unique.items()}
  results[name]=metrics(data,pred)
  results[name]['subgroups']={}
  for cls in range(8):
   mask=data['raw'][:,cls]==1
   if not mask.any():continue
   sub={k:v[mask] for k,v in data.items()};pr={k:(v[mask] if isinstance(v,np.ndarray) else v) for k,v in pred.items()}
   results[name]['subgroups'][str(cls)]=metrics(sub,pr)
 report=dict(schema=SCHEMA,arm=args.arm,selected=selected,selection_sha256=sha_file(destination/'selection.json'),patch_sha256=sha_file(destination/'head_patch.npz'),
  metrics=results,fitting_extension=selection['fitting_extension'],actual_labeled_training_executions=plan['train_rows'],independent_user_task_count=None,
  elapsed_seconds=time.perf_counter()-started,frontend_trained=False,body_trained=False,
  worker_test_used=False,domain_role_differentiation=True,general_foundation_quality_established=False)
 write_json(destination/'report.json',report)
 print(json.dumps(dict(event='fit_complete',arm=args.arm,selected=selected,development={k:v for k,v in results['development'].items() if k not in ('subgroups','probability_calibration_bins')})),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);p.add_argument('--arm',required=True);p.add_argument('--cpu-threads',type=int,default=2);args=p.parse_args()
 if args.cpu_threads<1:p.error('invalid CPU thread count')
 fit(args)
