#!/usr/bin/env python3
"""Post-hoc fixed-bin policy diagnosis of immutable V4 logs; no new policy fit."""
import argparse,gzip,hashlib,io,json,math,time,zipfile
from collections import defaultdict
from pathlib import Path
import numpy as np

METHODS=['bounded_modes','legacy_stem','legacy_diff','bounded_ema64',
 'selected_bounded_modes_stateless','known_process_kalman','zero_prior']
EDGES=[0.,.25,.5,.6,.7,.8,1.,1.5,2.,math.inf]

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--output',required=True)
 a=p.parse_args();root=Path(a.root);dest=Path(a.output)
 if dest.exists():raise FileExistsError(dest)
 wall,cpu=time.perf_counter(),time.process_time();blob=(root/'RESULTS.zip').read_bytes()
 assert hashlib.sha256(blob).hexdigest()=='8b0f31ed23f96f2dfb5a3d7725a8cb3f07f2e0794455d3ee24fb11d0a41eef9c'
 z=zipfile.ZipFile(io.BytesIO(blob));groups=defaultdict(list);replicas=defaultdict(list)
 max_violation=0.;rows=0;references=0
 for line in gzip.open(io.BytesIO(z.read('EPISODES.jsonl.gz')),'rt'):
  row=json.loads(line);rows+=1;split=row['split'];replica=row['replica'];target=row['target']
  mu=row['methods']['known_process_kalman']['prediction']
  refa=row['methods']['known_process_kalman']['action']
  for name in METHODS:
   m=row['methods'][name];pred=m['prediction'];action=m['action'];radius=abs(pred)
   band=next(i for i in range(len(EDGES)-1) if EDGES[i]<=radius<EDGES[i+1])
   radial_sign=1 if pred>0 else -1 if pred<0 else 0
   delta=2*action*target+1.2*action*action
   expected=2*action*mu+1.2*action*action
   regret=2*mu*(action-refa)+1.2*(action*action-refa*refa)
   bound=4*abs(pred-mu);max_violation=max(max_violation,regret-bound)
   assert regret>=-1e-12 and regret<=bound+1e-12
   assert abs((m['action_cost']-target*target)-delta)<=1e-12*(1+abs(delta))
   values=[radius,radial_sign*target,radial_sign*mu,radius-radial_sign*mu,
    delta,expected,regret,float(action!=0),float(action!=refa),bound]
   groups[split,name,band].append(values);replicas[split,name,band,replica].append(values);references+=1
 result=[]
 fields=['mean_abs_prediction','mean_signed_target','mean_signed_reference_mean','radial_prediction_overstatement',
  'realized_incremental_cost_vs_zero','reference_expected_incremental_cost_vs_zero',
  'reference_conditional_action_regret','nonzero_action_fraction','reference_action_disagreement','l1_regret_bound']
 for split in ['test_id','test_shift']:
  for name in METHODS:
   for band in range(len(EDGES)-1):
    values=groups[split,name,band]
    record=dict(split=split,method=name,band_lower=EDGES[band],
     band_upper=None if not math.isfinite(EDGES[band+1]) else EDGES[band+1],count=len(values),left_closed_right_open=True)
    record['means']=None if not values else dict(zip(fields,np.asarray(values).mean(0).tolist()))
    record['replicas']=[dict(replica=r,count=len(replicas[split,name,band,r]),
     means=None if not replicas[split,name,band,r] else dict(zip(fields,np.asarray(replicas[split,name,band,r]).mean(0).tolist()))) for r in range(18)]
    result.append(record)
 out=dict(schema='hepta.leased-physical-readout.posthoc-action-threshold.v1',posthoc=True,policy_changed=False,
  reference_mean='Logged known_process_kalman: privileged known-generator-parameter Gaussian filter in ordinary F64;not an interval-certified or deployable unknown-process oracle.',
  analysis_rules='Absolute prediction bins fixed in this diagnostic code after V4 completion. Descriptive only;no selected new policy/threshold and no new acceptance p-values.',
  theoretical_conditions='For exact mu and a_hat in argmin[-1,0,1] of 2*a*prediction+1.2*a*a,regret<=4*abs(prediction-mu).Current logged-reference arithmetic is checked numerically.',
  rows=rows,method_rows=references,maximum_bound_violation=max_violation,bins=result,
  script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
  costs=dict(wall_seconds=time.perf_counter()-wall,cpu_seconds=time.process_time()-cpu,
   model_forward_calls=0,task_generations=0,fits=0,seed_trials=0))
 dest.write_text(json.dumps(out,indent=2,sort_keys=True,allow_nan=False)+'\n')
 print(json.dumps({k:v for k,v in out.items() if k!='bins'}))

if __name__=='__main__':main()
