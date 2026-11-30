"""Read current Laya adapters and analyze an idealized fixed-prefix temperature path.

No Torch import, neural forward, optimizer, weight edit, or trading action.
Counterfactual probabilities computed from saved TRAIN outputs are not new
checkpoint execution. The scalar-path obstruction does not exclude other edits.
"""
import base64
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import time

import numpy as np


def sha(raw):return hashlib.sha256(raw).hexdigest()


def unique_pairs(rows):
 d={}
 for key,value in rows:
  if key in d:raise ValueError('duplicate JSON key')
  d[key]=value
 return d


def parsed(raw):return json.loads(raw,object_pairs_hook=unique_pairs)


def fractions(values):return [Fraction(float(v))for v in np.asarray(values).reshape(-1)]


def read_adapter(path,expected):
 raw=Path(path).read_bytes()
 if sha(raw)!=expected:raise ValueError('complete original adapter identity')
 n=struct.unpack('<Q',raw[:8])[0]
 if not 0<n<=16384:raise ValueError('bounded header')
 header=parsed(raw[8:8+n]);data=raw[8+n:];arrays={};ranges=[]
 for name,row in header.items():
  if name=='__metadata__':continue
  if row['dtype']!='F32' or len(row['shape'])!=2:raise ValueError('exact two-dimensional F32 factors')
  lo,hi=row['data_offsets'];count=int(np.prod(row['shape']))
  if not 0<=lo<hi<=len(data) or hi-lo!=count*4:raise ValueError('exact complete tensor range')
  value=np.frombuffer(data[lo:hi],dtype='<f4').reshape(row['shape']).copy()
  if not np.isfinite(value).all():raise ValueError('nonfinite factor')
  arrays[name]=value;ranges.append((lo,hi))
 ranges.sort()
 if ranges[0][0]!=0 or ranges[-1][1]!=len(data)or any(a[1]!=b[0]for a,b in zip(ranges,ranges[1:])):
  raise ValueError('no gaps/aliases/trailing bytes')
 return arrays,dict(bytes=len(raw),sha256=sha(raw),tensor_count=len(arrays),word_count=sum(x.size for x in arrays.values()))


def metrics(prob,truth):
 if prob.shape!=(len(truth),7)or not np.isfinite(prob).all()or np.any(prob<=0):raise ValueError('positive finite seven classes')
 q=prob/prob.sum(1,keepdims=True)
 target=np.eye(7)[truth]
 return dict(brier=float(np.mean(np.sum((q-target)**2,axis=1))),
  nll=float(np.mean(-np.log(q[np.arange(len(q)),truth]))),
  correct=int(np.sum(np.argmax(q,axis=1)==truth)),rows=len(q),
  argmax_counts=np.bincount(np.argmax(q,axis=1),minlength=7).tolist())


def temperature(logp,scale):
 value=logp*scale;value-=value.max(1,keepdims=True)
 ex=np.exp(value);return ex/ex.sum(1,keepdims=True)


def exact_temperature_interval(parent,current):
 """Necessary real scalar interval from the final layer alone, no global gate."""
 p,c=fractions(parent),fractions(current)
 pp=sum(x*x for x in p);cc=sum(x*x for x in c);pc=sum(x*y for x,y in zip(p,c))
 radius=Fraction(float(.005));allowed=radius*radius*pp
 discriminant=pc*pc-cc*(pp-allowed)
 if min(pp,cc)<=0 or discriminant<0:raise ValueError('nonempty positive layer ball')
 def residual(s):
  s=Fraction(s);return cc*s*s-2*pc*s+pp-allowed
 with localcontext()as ctx:
  ctx.prec=100
  dec=lambda q:Decimal(q.numerator)/Decimal(q.denominator)
  center=dec(pc)/dec(cc);half=dec(discriminant).sqrt()/dec(cc)
  lo,hi=float(center-half),float(center+half)
 # Conservative interior stored F64 endpoints, with exact dyadic verification.
 for _ in range(8):
  if residual(lo)<=0:break
  lo=float(np.nextafter(lo,np.inf))
 for _ in range(8):
  if residual(hi)<=0:break
  hi=float(np.nextafter(hi,-np.inf))
 if not 0<lo<=1<=hi or residual(lo)>0 or residual(hi)>0:raise ValueError('exact interior scalar endpoint check')
 def q(x):return dict(numerator=str(x.numerator),denominator=str(x.denominator))
 return lo,hi,dict(parent_squared_norm=q(pp),current_squared_norm=q(cc),parent_current_dot=q(pc),
  layer_limit=float(radius),layer_limit_exact=q(radius),allowed_squared_displacement=q(allowed),
  lower_hex=lo.hex(),upper_hex=hi.hex(),lower_exact_residual=q(residual(lo)),upper_exact_residual=q(residual(hi)),
  mathematical_scope='Real scalar multiple of the reconstructed effective F32 final row; final-layer ball only. Global/other-layer gates can only narrow the set.',
  emitted_factor_rounding_or_original_GPU_execution_verified=False)


def audit(root,output):
 started,cpu=time.monotonic(),time.process_time();root=Path(root);out=Path(output);out.mkdir(mode=0o700,exist_ok=False)
 manifest=parsed((root/'latest_candidate.json').read_bytes());parent_manifest=parsed((root/'parent_candidate.json').read_bytes())
 if sha((root/'latest_candidate.json').read_bytes())!='4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9':raise ValueError('whole selected candidate metadata')
 if sha((root/'parent_candidate.json').read_bytes())!='e95792264cb554d8d091d6d8e6ef65d68b293f8df2a9c29cb418e2251273f904':raise ValueError('whole original parent metadata')
 c,cpin=read_adapter(root/'latest_adapter.safetensors','94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0')
 p,ppin=read_adapter(root/'parent_adapter.safetensors','52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73')
 wanted={'model.scorer.1.A':(2,768),'model.scorer.1.B':(4,2),'model.scorer.3.A':(1,768),'model.scorer.3.B':(1,1),
  'model.act_head.2.A':(1,64),'model.act_head.2.B':(2,1)}
 if set(c)!=set(wanted)or set(p)!=set(wanted)-{'model.act_head.2.A','model.act_head.2.B'}:raise ValueError('original factor masks')
 if any(c[k].shape!=shape for k,shape in wanted.items())or cpin['word_count']!=2379:raise ValueError('known factor shapes')
 if (manifest['parent_id']!=parent_manifest['candidate_id']or manifest['base_id']!=parent_manifest['base_id']
  or manifest['adapter_sha256']!=cpin['sha256']or parent_manifest['adapter_sha256']!=ppin['sha256']):raise ValueError('original lineage')
 selected=(root/'SCORER_BASE.bin').read_bytes()
 if len(selected)!=1181186 or sha(selected)!='f4d03f3d03dd5e8e96864649ec48a8483fe5fdd89f5542f98d7d47a6d0fbe672':raise ValueError('original scorer complete selected ranges')
 base={'scorer.1':np.frombuffer(selected[:1179648],dtype='<f2').astype('<f4').reshape(768,768),
  'scorer.3':np.frombuffer(selected[1179650:],dtype='<f2').astype('<f4').reshape(1,768)}
 packet=parsed((root/'ACTUAL_RUNTIME_AND_ADMISSIONS.private.json').read_bytes())['action_base']['value']
 action_record=parsed(packet['content'][0]['text']);action=base64.b64decode(action_record['data_base64'],validate=True)
 if (len(action)!=1028 or action_record['offset']!=413300 or sha(action)!=action_record['chunk_sha256']):raise ValueError('complete original action output head bytes')
 base['act_head.2']=np.frombuffer(action[4:],dtype='<f2').astype('<f4').reshape(2,256)
 if not all(np.isfinite(v).all()for v in base.values()):raise ValueError('finite selected base weights')
 layers={};effective={};new_factors={}
 for name in ('scorer.1','scorer.3','act_head.2'):
  a,b=c['model.'+name+'.A'],c['model.'+name+'.B']
  ideal_delta=b.astype(np.float64)@a.astype(np.float64)
  prior_delta=(p['model.'+name+'.B'].astype(np.float64)@p['model.'+name+'.A'].astype(np.float64))if 'model.'+name+'.A'in p else np.zeros_like(ideal_delta)
  old,new=base[name].astype(np.float64).copy(),base[name].astype(np.float64).copy()
  if name=='scorer.1':old[:4]+=prior_delta;new[:4]+=ideal_delta
  elif name=='scorer.3':old+=prior_delta;new+=ideal_delta
  else:old[:,:64]+=prior_delta;new[:,:64]+=ideal_delta
  d=new-old
  ranks={n:int(np.linalg.matrix_rank(x.astype(np.float64)))for n,x in [('A',a),('B',b)]}
  layers[name]=dict(shapes=dict(A=list(a.shape),B=list(b.shape)),factor_ranks=ranks,
   algebraic_update_rank_upper=min(ranks.values()),effective_mask_coordinates=ideal_delta.size,
   reconstructed_relative_l2=float(np.linalg.norm(d)/np.linalg.norm(old)),
   reconstruction_scope='F64 from original F32 factors and F16 base; descriptive, not original GPU norm admission',
   changed_f32_factor_words={n:int(np.count_nonzero(c[n].view('<u4')!=p[n].view('<u4')))if n in p else None for n in ('model.'+name+'.A','model.'+name+'.B')},
   missing_parent_action_factor='No parent action adapter; only zero effective update is established'if name=='act_head.2'else None)
  effective[name]=(old,new)
 # The rank-one last layer has one product and one add per coordinate. This is
 # explicit IEEE F32 reconstruction, not a claim of replaying a GPU library.
 final_parent=(base['scorer.3']+p['model.scorer.3.B']*p['model.scorer.3.A']).astype('<f4')
 final_current=(base['scorer.3']+c['model.scorer.3.B']*c['model.scorer.3.A']).astype('<f4')
 lo,hi,interval=exact_temperature_interval(final_parent,final_current)
 parent_rows=manifest['parent_price_forward_receipts'];rows=manifest['final_price_raw_forward_receipts']
 ids=[x['training_row_id']for x in rows]
 if len(rows)!=32 or len(set(ids))!=32 or ids!=[x['training_row_id']for x in parent_rows]:raise ValueError('complete paired original32')
 if ids!=manifest['row_accounting']['applied_row_ids']:raise ValueError('same exposed TRAIN rows')
 if any(a['price_input_id']!=b['price_input_id']for a,b in zip(rows,parent_rows)):raise ValueError('same source-bound causal price input')
 if any(x['outcome_available_at_ms']>manifest['trained_until_ms']for x in rows):raise ValueError('training cutoff')
 truth=np.array([x['target_class']for x in rows]);current=np.array([x['raw_probs']for x in rows]);old=np.array([x['raw_probs']for x in parent_rows])
 if np.any(np.abs(current.sum(1)-1)>1e-6)or np.any(np.abs(old.sum(1)-1)>1e-6):raise ValueError('saved output normalization')
 current/=current.sum(1,keepdims=True);old/=old.sum(1,keepdims=True)
 cal=manifest['price_calibration'];prior=np.asarray(cal['train_prior_probs'])
 if not np.array_equal(np.bincount(truth,minlength=7),cal['real_target_class_counts']):raise ValueError('original train target counts')
 calibrated=prior+float(cal['model_weight'])*(current-np.asarray(cal['mean_training_raw_probs']))
 logp=np.log(current);calls=0
 def derivative(scale):
  nonlocal calls
  calls+=1;q=temperature(logp,scale)
  return float(np.mean(np.sum(q*logp,axis=1)-logp[np.arange(32),truth]))
 dl,dh,d0,d4=map(derivative,(lo,hi,0.,4.))
 constrained_scale=lo if dl>=0 else hi if dh<=0 else None
 if constrained_scale is None:
  left,right=lo,hi
  for _ in range(64):
   middle=(left+right)/2
   if derivative(middle)>0:right=middle
   else:left=middle
  constrained_scale=(left+right)/2
 if d0>=0:global_scale=0.;global_status='NONNEGATIVE_SCALE_GLOBAL_MIN_AT_ZERO_BY_CONVEXITY_OF_IDEAL_CACHED_LOGIT_NLL'
 elif d4<=0:global_scale=4.;global_status='UPPER_SEARCH_BOUND_STILL_DESCENDING_NOT_GLOBAL_CERTIFICATE'
 else:
  left,right=0.,4.
  for _ in range(64):
   middle=(left+right)/2
   if derivative(middle)>0:right=middle
   else:left=middle
  global_scale=(left+right)/2;global_status='NUMERICAL_BISECTION_BRACKET_OF_CONVEX_IDEAL_CACHED_LOGIT_OBJECTIVE'
 transforms={'PARENT_RAW':old,'CANDIDATE_RAW':current,'UNIFORM':np.full((32,7),1/7),
  'TRAIN_PRIOR':np.tile(prior,(32,1)),'EXISTING_CALIBRATED_CANDIDATE':calibrated,
  'IDEAL_TEMPERATURE_LAYER_LOWER':temperature(logp,lo),'IDEAL_TEMPERATURE_LAYER_UPPER':temperature(logp,hi),
  'IDEAL_TEMPERATURE_LAYER_OPTIMUM':temperature(logp,constrained_scale),
  'IDEAL_TEMPERATURE_NONNEGATIVE_SEARCH':temperature(logp,global_scale)}
 measurements={name:metrics(value,truth)for name,value in transforms.items()}
 result=dict(schema='hepta.actual-laya-adapter-and-ideal-temperature-audit.v1',status='COMPLETE',
  parent=ppin,candidate=cpin,base_whole_sha256='9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204',
  base_selected_bytes=len(selected)+len(action),layers=layers,
  continuous_generic_dimension=dict(factor_coordinates=2379,effective_matrix_mask_coordinates=3968,
   gauge_dimension=6,rank_manifold_dimension=2373,not_a_discrete_F32_state_count=True),
  paired_training_rows=32,training_only=True,historical_output_reanalysis=True,new_future_samples=0,
  measured_metrics=measurements,
  ideal_temperature_path=dict(interval=interval,selected_constrained_scale=constrained_scale,
   wider_search_scale=global_scale,wider_search_status=global_status,derivative_calls=calls,
   derivatives=dict(lower=dl,upper=dh,zero=d0,four=d4),
   scalar_layer_minimum_still_above_uniform_nll=measurements['IDEAL_TEMPERATURE_LAYER_OPTIMUM']['nll']>measurements['UNIFORM']['nll'],
   scope='Ideal mathematical softmax of scaled cached log-probabilities with all current prefix features fixed. No parameter artifact emitted; no original GPU forward or F32 equality is claimed.',
   other_weight_directions_excluded=False,global_weight_optimality=False),
  model_forwards=0,torch_imported=False,neural_gradients=0,optimizer_updates=0,weight_writes=0,
  production_adoption=False,source_status_scope='Current original checkpoint identity; saved32 TRAIN outputs were measured historically.',
  cost_scope='Body includes raw output archive write; excludes imports and final result write')
 with (out/'PRIVATE_OUTPUTS.npz').open('xb')as f:np.savez_compressed(f,truth=truth,**transforms)
 result['body_cpu_seconds']=time.process_time()-cpu
 result['body_wall_seconds']=time.monotonic()-started
 (out/'RESULT.json').write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n')
 print(json.dumps(dict(status=result['status'],body_cpu_seconds=result['body_cpu_seconds'],layers=layers,metrics=measurements,
  temperature=dict(lo=lo,hi=hi,optimum=constrained_scale,wider_scale=global_scale,derivatives=result['ideal_temperature_path']['derivatives'])),sort_keys=True))
 return result
