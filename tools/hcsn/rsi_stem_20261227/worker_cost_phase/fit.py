"""Exact duplicate-input aggregation, local ridge and binomial IRLS readout edits."""
import json
from pathlib import Path
import time
import numpy as np
from common import ALPHAS,SCHEMA,decode,json_digest,load_plan,sha_file,sigmoid,sources,write_json
from data import load_view

def compressed(data,hidden=None):
 if hidden is None:x,inv=np.unique(data['features'],axis=0,return_inverse=True)
 else:
  keys,inv=np.unique(data['feature_index'],return_inverse=True);x=hidden[keys]
 counts=np.bincount(inv).astype(np.float64)
 return x.astype(np.float64),inv,counts,np.bincount(inv,weights=data['log_duration']),np.bincount(inv,weights=data['exit_nonzero'])

def pack(cost_w,cost_b,fail_w,fail_b):
 cw=np.asarray(cost_w,np.float32).reshape(1,-1);fw=np.asarray(fail_w,np.float32).reshape(-1)
 return dict(cost_weight=cw,cost_bias=np.asarray([cost_b],np.float32),
  exit_weight=np.stack([-.5*fw,.5*fw]),exit_bias=np.asarray([-.5*fail_b,.5*fail_b],np.float32))

def irls(features,counts,positives,alpha,max_steps=80):
 n=counts.sum();p0=positives.sum()/n
 if not 0<p0<1:raise ValueError('both conditional exit classes are required for logistic fitting')
 a=np.c_[features,np.ones(len(features))];beta=np.zeros(a.shape[1]);beta[-1]=np.log(p0/(1-p0))
 reg=np.r_[np.full(features.shape[1],alpha),0.]
 def objective(v):
  z=a@v;return float((counts*np.logaddexp(0.,z)-positives*z).sum()/n+.5*np.dot(reg*v,v))
 converged=False;iterations=0
 for iterations in range(1,max_steps+1):
  z=a@beta;p=sigmoid(z);gradient=a.T@(counts*p-positives)/n+reg*beta
  if np.max(np.abs(gradient))<1e-8:converged=True;break
  curvature=counts*np.maximum(p*(1-p),1e-12)/n
  diagonal=np.maximum((a*a).T@curvature+reg,1e-14)
  matvec=lambda v:a.T@(curvature*(a@v))+reg*v
  step=np.zeros_like(gradient);residual=gradient.copy();pre=residual/diagonal;direction=pre.copy();rz=float(residual@pre)
  tolerance=max(float(np.linalg.norm(gradient))*1e-7,1e-12)
  for cg in range(min(500,2*len(gradient)+20)):
   hv=matvec(direction);denom=float(direction@hv)
   if denom<=0:raise ValueError('nonpositive IRLS curvature')
   fraction_cg=rz/denom;step+=fraction_cg*direction;residual-=fraction_cg*hv
   if np.linalg.norm(residual)<=tolerance:break
   pre=residual/diagonal;next_rz=float(residual@pre);direction=pre+(next_rz/rz)*direction;rz=next_rz
  if np.linalg.norm(residual)>max(tolerance*10,1e-9):raise ValueError('IRLS conjugate-gradient solve did not converge')
  before=objective(beta);fraction=1.
  while fraction>=2**-24:
   candidate=beta-fraction*step
   if objective(candidate)<=before-1e-4*fraction*np.dot(gradient,step):break
   fraction*=.5
  if fraction<2**-24:break
  beta=candidate
 if not np.isfinite(beta).all():raise ValueError('nonfinite IRLS edit')
 grad=a.T@(counts*sigmoid(a@beta)-positives)/n+reg*beta
 converged=converged or np.max(np.abs(grad))<1e-7
 if not converged:raise ValueError('IRLS failed explicit convergence gate')
 return beta[:-1],beta[-1],dict(iterations=iterations,gradient_max_abs=float(np.abs(grad).max()),converged=True)

def candidate_heads(data,hidden=None):
 x,inv,count,sumy,pos=compressed(data,hidden);n=count.sum();d=x.shape[1]
 mx=np.average(x,axis=0,weights=count);scale=np.maximum(np.sqrt(np.average((x-mx)**2,axis=0,weights=count)),1e-6)
 z=(x-mx)/scale;weighted=z*np.sqrt(count/n)[:,None]
 u,s,vt=np.linalg.svd(weighted,full_matrices=False)
 threshold=np.finfo(np.float64).eps*max(weighted.shape)*(s[0] if len(s) else 0.)
 active=s>threshold;u,s,vt=u[:,active],s[active],vt[active]
 mean=float(sumy.sum()/n);rate=float(pos.sum()/n);logit=float(np.log(rate/(1-rate)))
 zero=np.zeros(d);cost={'constant':(zero,mean)};failure={'constant':(zero,logit)};solvers={}
 target=(sumy/count-mean)*np.sqrt(count/n)
 projected=u.T@target;reduced=z@vt.T
 for alpha in ALPHAS:
  key='ridge:'+format(alpha,'.12g');w=vt.T@(s/(s*s+alpha)*projected)/scale
  cost[key]=(w,mean-mx@w)
  beta,b,receipt=irls(reduced,count,pos,alpha);fw=(vt.T@beta)/scale
  failure[key]=(fw,b-mx@fw);solvers[key]=receipt
 if hidden is None:
  cw=np.zeros(d);fw=np.zeros(d)
  for cls in range(8):
   take=x[:,cls]==1;cn=count[take].sum()
   cm=(sumy[take].sum()+20*mean)/(cn+20);cp=(pos[take].sum()+20*rate)/(cn+20)
   cw[cls]=cm;fw[cls]=np.log(cp/(1-cp))
  cost['exe_shrink20']=(cw,0.);failure['exe_shrink20']=(fw,0.)
 return cost,failure,dict(physical_executions=int(n),unique_input_rows=len(x),width=d,numerical_rank=len(s),
  solver='weighted centered economy SVD ridge; reduced-span FP64 Newton IRLS with diagonal-PCG; unit physical execution weights',
  svd_matrix_shape=list(weighted.shape),svd_small_dimension=min(weighted.shape),
  rank_threshold=float(threshold),irls=solvers),x,inv

def infer(x,patch):
 import torch
 with torch.no_grad():
  inp=torch.as_tensor(x,dtype=torch.float32)
  cost=torch.nn.functional.linear(inp,torch.from_numpy(patch['cost_weight']),torch.from_numpy(patch['cost_bias'])).numpy()
  exits=torch.nn.functional.linear(inp,torch.from_numpy(patch['exit_weight']),torch.from_numpy(patch['exit_bias'])).numpy()
 return decode(cost,exits)

def grouped_mean(values,groups):
 _,inv,count=np.unique(groups,return_inverse=True,return_counts=True)
 return float((np.bincount(inv,weights=values)/count).mean())

def metrics(data,pred):
 y=data['log_duration'];b=data['exit_nonzero'].astype(np.float64);p=pred['nonzero_exit_probability'];err=pred['log_location']-y
 epsilon=1e-15;pc=np.clip(p,epsilon,1-epsilon);logloss=-(b*np.log(pc)+(1-b)*np.log1p(-pc));brier=(p-b)**2
 raw_error=pred['back_transformed_log_location_ms']-data['duration_ms'];groups=data['group']
 _,inv=np.unique(p,return_inverse=True);pos=np.bincount(inv,weights=b);neg=np.bincount(inv,weights=1-b);P=pos.sum();N=neg.sum()
 auc=float((pos*(np.cumsum(neg)-.5*neg)).sum()/(P*N)) if P and N else None
 tp=np.cumsum(pos[::-1]);fp=np.cumsum(neg[::-1]);ap=float((pos[::-1]/P*tp/(tp+fp)).sum()) if P else None
 bins=[]
 for i in range(10):
  m=(p>=i/10)&((p<(i+1)/10) if i<9 else (p<=1))
  bins.append(dict(lower=i/10,upper=(i+1)/10,n=int(m.sum()),predicted=float(p[m].mean()) if m.any() else None,observed=float(b[m].mean()) if m.any() else None))
 return dict(rows=len(y),request_groups=len(np.unique(groups)),nonzero_exits=int(P),
  log_mse=float(np.mean(err**2)),log_mae=float(np.mean(np.abs(err))),group_log_mse=grouped_mean(err**2,groups),
  raw_location_mae_ms=float(np.mean(np.abs(raw_error))),raw_location_rmse_ms=float(np.sqrt(np.mean(raw_error**2))),
  brier=float(brier.mean()),group_brier=grouped_mean(brier,groups),log_loss=float(logloss.mean()),group_log_loss=grouped_mean(logloss,groups),
  auc=auc,average_precision=ap,probability_calibration_bins=bins,calibration_claim=False,
  negative_log_predictions_projected=int(pred['negative_log_mask'].sum()))

def view_inputs(data,hidden):
 if hidden is None:return data['features']
 return hidden[data['feature_index']]

def fit(args):
 import torch
 torch.set_num_threads(args.cpu_threads)
 root=Path(args.output);plan=load_plan(root);destination=root/'fit'/args.arm
 if (destination/'selection.json').exists():raise FileExistsError('selection already frozen')
 hidden=None;feature_receipt=None
 if args.arm!='metadata':
  feature_receipt=json.loads((root/'features'/(args.arm+'.json')).read_text())
  if feature_receipt['plan_sha256']!=sha_file(root/'plan.json') or sha_file(feature_receipt['path'])!=feature_receipt['sha256']:raise ValueError('feature binding changed')
  with np.load(feature_receipt['path'],allow_pickle=False) as a:hidden=a['hidden'].copy()
 started=time.perf_counter();scores={'cost':{},'failure':{}};folds=[]
 for fold in plan['folds']:
  name=fold['name'];train=load_view(plan,name,'fit');validation=load_view(plan,name,'validation')
  cost,failure,stats,_,_=candidate_heads(train,hidden);vx,vinv,_,_,_=compressed(validation,hidden);fold_scores={}
  for kind,heads in [('cost',cost),('failure',failure)]:
   for key,head in heads.items():
    cw,cb=head if kind=='cost' else cost['constant'];fw,fb=head if kind=='failure' else failure['constant']
    unique=infer(vx,pack(cw,cb,fw,fb))
    pred={k:(v[vinv] if isinstance(v,np.ndarray) else v) for k,v in unique.items()}
    result=metrics(validation,pred);metric='group_log_mse' if kind=='cost' else 'group_brier'
    row=scores[kind].setdefault(key,dict(sum=0.,groups=0));row['sum']+=result[metric]*result['request_groups'];row['groups']+=result['request_groups']
    fold_scores[kind+':'+key]=result[metric]
  folds.append(dict(name=name,training_statistics=stats,validation_rows=len(validation['log_duration']),scores=fold_scores))
  print(json.dumps(dict(event='training_fold_complete',arm=args.arm,fold=name,unique_fit_inputs=stats['unique_input_rows'],rank=stats['numerical_rank'])),flush=True)
 selection_scores={kind:{key:row['sum']/row['groups'] for key,row in table.items()} for kind,table in scores.items()}
 selected={kind:min(table,key=table.get) for kind,table in selection_scores.items()}
 train=load_view(plan,'final','fit');cost,failure,stats,_,_=candidate_heads(train,hidden)
 patch=pack(*cost[selected['cost']],*failure[selected['failure']])
 selection=dict(schema=SCHEMA,arm=args.arm,selected=selected,training_only_scores=selection_scores,folds=folds,final_fit_statistics=stats,
  plan_sha256=sha_file(root/'plan.json'),feature_receipt=feature_receipt,phase_sources=sources(),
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
  metrics=results,actual_labeled_training_executions=plan['train_rows'],independent_user_task_count=None,
  elapsed_seconds=time.perf_counter()-started,frontend_trained=False,body_trained=False,
  worker_test_used=False,domain_role_differentiation=True,general_foundation_quality_established=False)
 write_json(destination/'report.json',report)
 print(json.dumps(dict(event='fit_complete',arm=args.arm,selected=selected,development={k:v for k,v in results['development'].items() if k not in ('subgroups','probability_calibration_bins')})),flush=True)
