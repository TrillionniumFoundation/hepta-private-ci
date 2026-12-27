"""Full-size HCSN forward, separate worker readout artifacts and typed runtime."""
import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys
import time
import numpy as np
import torch
from common import ADAPTER_SEED,BRIDGE_SOURCES,DEFINITION,NUMERICAL_TOLERANCES,Q24,SCHEMA,build_worker,checkpoint,decode,export_hidden,json_digest,load_plan,model_classes,normalize,sha_file,sources,tensor_hash,write_json
from data import load_view,prepare

def profile(model,device):
 return dict(batch=1,time=1,state='cold per request',scan=model.config.scan_mode,body_dtype=str(model.input_projection.weight.dtype),
  head_dtype='float32',latent=DEFINITION['latent_profile'],python_version=sys.version.split()[0],torch_version=str(torch.__version__),device=str(device),
  device_name=torch.cuda.get_device_name(device) if str(device).startswith('cuda') else 'cpu',cpu_threads=torch.get_num_threads(),
  float32_matmul_precision=torch.get_float32_matmul_precision(),deterministic_algorithms=torch.are_deterministic_algorithms_enabled(),cuda_matmul_allow_tf32=torch.backends.cuda.matmul.allow_tf32,cross_profile_bitwise_equivalence=False)

def collect(args):
 torch.set_num_threads(args.cpu_threads);root=Path(args.output);plan=load_plan(root)
 parent=checkpoint(args.parent,args.parent_sha256)
 for name,expected in parent['contract']['source_hashes'].items():
  if sha_file(Path(args.model_source)/name)!=expected:raise ValueError('frozen source mismatch')
 model,config=build_worker(parent,args.model_source,args.initial_body)
 parent_sources=parent['contract']['source_hashes'];parent_steps=parent['trainer']['steps'];del parent
 initial={n:dict(sha256=tensor_hash(t),shape=list(t.shape),dtype=str(t.dtype),elements=t.numel()) for n,t in model.state_dict().items()}
 actual=sum(p.numel() for p in model.parameters());nominal={'0.1B':1e8,'0.5B':5e8,'1B':1e9}[args.scale]
 if not abs(actual/nominal-1)<=.05:raise ValueError('worker model is not requested full scale')
 binding=plan['unique_encoder_inputs']
 if sha_file(binding['path'])!=binding['sha256']:raise ValueError('unique input cache changed')
 with np.load(binding['path'],allow_pickle=False) as a:q=a['input_q24'].copy()
 model.to(args.device);p=profile(model,args.device);folder=root/'features'/args.arm;folder.mkdir(parents=True,exist_ok=True)
 contract=dict(plan_sha256=sha_file(root/'plan.json'),parent_path=str(Path(args.parent).resolve()),parent_sha256=args.parent_sha256,
  parent_training_steps=parent_steps,parent_sources=parent_sources,initial_body=args.initial_body,scale=args.scale,
  config=config,actual_parameters=actual,initial_tensor_hashes=initial,profile=p,model_source=str(Path(args.model_source).resolve()),
  frontend_seed=ADAPTER_SEED,frontend_trained=False,body_trained=False)
 contract_path=folder/'contract.json'
 if contract_path.exists():
  if json.loads(contract_path.read_text())!=contract:raise ValueError('collection continuation changed profile/source/weights')
 else:write_json(contract_path,contract)
 final=root/'features'/(args.arm+'.npz');final_receipt=final.with_suffix('.json')
 if final_receipt.exists():
  saved=json.loads(final_receipt.read_text())
  if any(saved.get(key)!=value for key,value in contract.items()) or sha_file(final)!=saved['sha256']:raise ValueError('completed feature cache changed')
  print(json.dumps(dict(event='collection_already_complete',arm=args.arm,unique_forwards=saved['unique_input_forwards'])),flush=True);return
 started=time.perf_counter();chunks=[];completed=0
 for begin in range(0,len(q),64):
  end=min(begin+64,len(q));output=folder/(str(begin).zfill(8)+'.npz');receipt=output.with_suffix('.json')
  if receipt.exists():
   row=json.loads(receipt.read_text())
   if row['contract_sha256']!=sha_file(contract_path) or sha_file(output)!=row['sha256']:raise ValueError('cached feature chunk changed')
   chunks.append(row);continue
  if output.exists():raise ValueError('uncommitted feature chunk')
  hidden=[];tick=time.perf_counter();raw_max=0.
  with torch.no_grad():
   for values in q[begin:end]:
    x=torch.as_tensor(values.astype(np.float64)/Q24,device=args.device,dtype=model.input_projection.weight.dtype)[None,None,:]
    result=model(x);h=result['hidden'];raw_max=max(raw_max,float(h.abs().max()));hidden.append(export_hidden(h)[0,0])
  np.savez_compressed(output,hidden=np.asarray(hidden,np.float32))
  row=dict(path=str(output.resolve()),sha256=sha_file(output),start=begin,stop=end,seconds=time.perf_counter()-tick,raw_hidden_abs_max=raw_max,contract_sha256=sha_file(contract_path));write_json(receipt,row);chunks.append(row);completed+=end-begin
  if time.perf_counter()-started>=args.time_budget:
   print(json.dumps(dict(event='collection_pause',arm=args.arm,completed_through=end,total_unique=len(q),new_forwards=completed)),flush=True);return
 values=[]
 for row in chunks:
  with np.load(row['path'],allow_pickle=False) as a:values.append(a['hidden'].copy())
 if final.exists():raise ValueError('uncommitted final feature cache')
 np.savez_compressed(final,hidden=np.concatenate(values))
 report=dict(contract,path=str(final.resolve()),sha256=sha_file(final),unique_input_forwards=len(q),width=config['width'],
  seconds=sum(x['seconds'] for x in chunks),raw_hidden_abs_max=max(x['raw_hidden_abs_max'] for x in chunks),
  peak_allocated_bytes=torch.cuda.max_memory_allocated() if str(args.device).startswith('cuda') else None,
  private_test_targets_used=False,all_hidden_coordinates_retained=True,chunk_receipts=chunks)
 write_json(final.with_suffix('.json'),report)
 print(json.dumps(dict(event='collection_complete',arm=args.arm,parameters=actual,unique_forwards=len(q),width=config['width'],seconds=report['seconds'],frontend_trained=False,body_trained=False)),flush=True)

class WorkerCostRuntime:
 def __init__(self,path,expected_sha256,model_source,device='cpu',generation=1):
  if not isinstance(generation,int) or isinstance(generation,bool) or generation<1:raise ValueError('worker generation must be a positive integer')
  artifact=checkpoint(path,expected_sha256)
  if artifact.get('schema')!=SCHEMA or artifact['definition']!=DEFINITION or artifact['phase_sources']!=sources():raise ValueError('wrong worker role/source contract')
  for name,expected in artifact['parent_sources'].items():
   if sha_file(Path(model_source)/name)!=expected:raise ValueError('model source mismatch')
  HCSNConfig,HCSNStem,ProfileReadout=model_classes(model_source)
  self.model=HCSNStem(HCSNConfig(**artifact['config']),device='meta',dtype=getattr(torch,artifact['body_dtype']))
  for name,dim in [('cost_log',1),('exit_class',2)]:self.model.heads[name]=ProfileReadout(artifact['config']['width'],dim,bias=True,device='meta',dtype=torch.float32)
  self.model.load_state_dict(artifact['model'],strict=True,assign=True);self.model.to(device).eval().requires_grad_(False)
  self.normalization=artifact['normalization'];self.device=device;self.generation=generation
  self.binding=dict(checkpoint_sha256=expected_sha256,weights_digest=artifact['weights_digest'],normalization_digest=json_digest(self.normalization),definition_digest=json_digest(DEFINITION))
  self.profile=profile(self.model,device);self.profile_digest=json_digest(self.profile)
  self.versions=tuple((id(p),p._version) for p in self.model.parameters())

 def check(self):
  if tuple((id(p),p._version) for p in self.model.parameters())!=self.versions or profile(self.model,self.device)!=self.profile:raise ValueError('loaded worker generation/profile changed')
  if json_digest(self.normalization)!=self.binding['normalization_digest']:raise ValueError('normalization changed')

 @torch.no_grad()
 def predict(self,raw):
  self.check();_,q,_=normalize(raw,self.normalization);hidden=[];cost=[];exits=[]
  for row in q:
   x=torch.as_tensor(row.astype(np.float64)/Q24,device=self.device,dtype=self.model.input_projection.weight.dtype)[None,None,:]
   output=self.model(x);hidden.append(export_hidden(output['hidden'])[0,0]);cost.append(float(output['heads']['cost_log'][0,0,0]));exits.append(output['heads']['exit_class'][0,0].cpu().numpy())
  return dict(decoded=decode(cost,exits),hidden=np.asarray(hidden,np.float32),cost_log=np.asarray(cost),exit_logits=np.asarray(exits))

 def shared_step(self,raw,*,bridge_source,scope,logical_sequence,monotonic_micros,deadline_micros,source_frontier,ndu_snapshot_digest,cell_ids):
  """One cold event, full shared latent, separate typed cost; no owner receipt."""
  self.check();sys.path.insert(0,str(Path(bridge_source).resolve()))
  for name,expected in BRIDGE_SOURCES.items():
   if sha_file(Path(bridge_source)/name)!=expected:raise ValueError('full latent bridge source changed')
  from runtime_contract import EventEnvelope,FeatureBinding
  from shared_latent_runtime import SharedLatentSession
  _,q,clipping=normalize(np.asarray(raw)[None,:],self.normalization)
  binding=FeatureBinding(encoder_digest=json_digest(dict(self.binding,profile=self.profile_digest)),weights_digest=self.binding['weights_digest'],generation=self.generation,
   observation_schema_digest=json_digest(dict(schema='hepta.worker.causal-metadata.v1',fields=DEFINITION['input_fields'])),feature_schema_digest=json_digest(dict(self.binding,input_profile=DEFINITION['input_profile'])),
   normalization_digest=self.binding['normalization_digest'],input_units_digest=json_digest(['boolean']*8+['seconds','percent','bytes','nice_adjustment']+['boolean']*4),
   objective_digest=json_digest(dict(duration=DEFINITION['duration_target'],failure=DEFINITION['failure_scope'])),input_width=16,
   output_schema_digest=json_digest(dict(schema=SCHEMA,width=self.model.config.width,definition=DEFINITION)),output_width=self.model.config.width)
  digest=json_digest(dict(raw=np.asarray(raw).tolist(),input_q24=q[0].tolist(),source_frontier=source_frontier,normalization=self.binding['normalization_digest']))
  event=EventEnvelope(scope,binding,logical_sequence,monotonic_micros,deadline_micros,source_frontier,digest,ndu_snapshot_digest)
  session=SharedLatentSession(self.model,binding,transform='tanh_unit_v1');out=session.forward(event,q[0].tolist(),cell_ids)
  values=decode(out['heads']['cost_log'],np.asarray(out['heads']['exit_class'])[None,:])
  return dict(schema=SCHEMA,binding=self.binding,generation=self.generation,execution_profile_digest=self.profile_digest,input_digest=digest,source_frontier=source_frontier,
   shared_features_q24=list(out['shared'].features_q24),shared_cell_count=len(out['shared'].cell_ids),
   cost=dict(log_location=float(values['log_location'][0]),back_transformed_log_location_ms=float(values['back_transformed_log_location_ms'][0]),scope=DEFINITION['duration_scope']),
   conditional_nonzero_exit_probability=float(values['nonzero_exit_probability'][0]),failure_scope=DEFINITION['failure_scope'],
   input_clipping=clipping,action_proposal=None,confidence_ppm=None,uncertainty=None,calibration_status='unavailable',decision='abstain',
   authority='advisory_only',native_owner_receipt=None,legacy_quote_readouts=None,measured_inference_latency_micros=out['model_latency_micros'])

def materialize(args):
 from fit import infer,metrics
 torch.set_num_threads(args.cpu_threads);root=Path(args.output);plan=load_plan(root);folder=root/'fit'/args.arm
 selection=json.loads((folder/'selection.json').read_text());report=json.loads((folder/'report.json').read_text())
 receipt=json.loads((root/'features'/(args.arm+'.json')).read_text())
 if receipt!=selection['feature_receipt'] or receipt['plan_sha256']!=sha_file(root/'plan.json'):raise ValueError('materialized feature receipt differs from frozen selection')
 if sha_file(receipt['path'])!=receipt['sha256']:raise ValueError('selected features changed')
 if selection['plan_sha256']!=sha_file(root/'plan.json') or report['selection_sha256']!=sha_file(folder/'selection.json') or report['patch_sha256']!=sha_file(folder/'head_patch.npz'):raise ValueError('selection binding changed')
 parent=checkpoint(receipt['parent_path'],receipt['parent_sha256']);model,config=build_worker(parent,receipt['model_source'],receipt['initial_body']);del parent
 with np.load(folder/'head_patch.npz',allow_pickle=False) as a:
  if str(a['selection_sha256'])!=sha_file(folder/'selection.json'):raise ValueError('patch selection mismatch')
  patch={k:a[k].copy() for k in ('cost_weight','cost_bias','exit_weight','exit_bias')}
 changes={};initial=receipt['initial_tensor_hashes']
 for name,tensor in model.state_dict().items():
  if tensor_hash(tensor)!=initial[name]['sha256']:raise ValueError('worker initial tensor changed')
 mapping={'heads.cost_log.weight':'cost_weight','heads.cost_log.bias':'cost_bias','heads.exit_class.weight':'exit_weight','heads.exit_class.bias':'exit_bias'}
 with torch.no_grad():
  for name,tensor in model.named_parameters():
   if name in mapping:
    value=torch.from_numpy(patch[mapping[name]])
    if value.shape!=tensor.shape or value.dtype!=torch.float32 or not torch.isfinite(value).all():raise ValueError('invalid typed head patch')
    count=int((tensor!=value).sum());tensor.copy_(value);changes[name]=dict(changed_elements=count,elements=value.numel(),after_sha256=tensor_hash(value),before_sha256=initial[name]['sha256'])
 state={n:t.detach().cpu() for n,t in model.state_dict().items()};hashes={n:tensor_hash(t) for n,t in state.items()}
 if any(hashes[n]!=initial[n]['sha256'] for n in state if n not in mapping):raise AssertionError('body or frontend changed')
 artifact=dict(schema=SCHEMA,definition=DEFINITION,config=config,model=state,body_dtype=str(model.input_projection.weight.dtype).split('.')[-1],
  normalization=plan['final']['normalization'],phase_sources=sources(),parent_sources=receipt['parent_sources'],weights_digest=json_digest(hashes),
  lineage=dict(parent_checkpoint_path=receipt['parent_path'],parent_checkpoint_sha256=receipt['parent_sha256'],parent_training_steps=receipt['parent_training_steps'],
   initial_body=receipt['initial_body'],worker_dataset_sha256=plan['dataset_sha256'],plan_sha256=sha_file(root/'plan.json'),selection_sha256=sha_file(folder/'selection.json'),patch_sha256=sha_file(folder/'head_patch.npz'),
   training_rows=plan['train_rows'],development_used_for_selection=False,worker_test_used=False),
  role_training=dict(body_changed_elements=0,frontend_changed_elements=0,frontend_random_initialized_elements=17*config['width'],frontend_seed=ADAPTER_SEED,
   head_changes=changes,net_changed_elements=sum(v['changed_elements'] for v in changes.values()),initial_reference='new worker model, fixed imported body/new random frontend/zero FP32 heads'),
  collector_profile=receipt['profile'],existing_quote_campaign_resume_compatible=False)
 target=folder/'worker_cost_model.pt'
 if target.exists():raise FileExistsError(str(target))
 with open(target,'xb') as f:torch.save(artifact,f);f.flush();os.fsync(f.fileno())
 binding=dict(path=str(target.resolve()),sha256=sha_file(target),bytes=target.stat().st_size)
 del artifact,state,model
 runtime=WorkerCostRuntime(target,binding['sha256'],receipt['model_source'],args.device)
 if runtime.profile!=receipt['profile']:raise ValueError('runtime numerical qualification must use collected profile')
 dev=load_view(plan,'final','validation');ids,first,inv=np.unique(dev['feature_index'],return_index=True,return_inverse=True)
 actual=runtime.predict(dev['raw'][first])
 with np.load(receipt['path'],allow_pickle=False) as a:expected_hidden=a['hidden'][ids].copy()
 hidden_error=float(np.abs(actual['hidden']-expected_hidden).max())
 if hidden_error!=0:raise AssertionError('worker artifact changed fixed hidden profile')
 cpu=infer(expected_hidden,patch);pred={k:(v[inv] if isinstance(v,np.ndarray) else v) for k,v in actual['decoded'].items()}
 full=metrics(dev,pred);prior=report['metrics']['development']
 verification=dict(schema=SCHEMA,artifact=binding,actual_parameters=receipt['actual_parameters'],hidden_width=runtime.model.config.width,
  net_changed_elements=sum(v['changed_elements'] for v in changes.values()),body_changed_elements=0,frontend_changed_elements=0,
  randomly_initialized_frontend_elements=17*config['width'],head_changes=changes,non_head_tensors_bitwise_unchanged=True,
  unique_development_inputs=len(ids),development_rows=len(dev['raw']),hidden_max_abs_difference=hidden_error,
  gpu_cpu_probability_max_abs=float(np.abs(actual['decoded']['nonzero_exit_probability']-cpu['nonzero_exit_probability']).max()),
  gpu_cpu_log_location_max_abs=float(np.abs(actual['decoded']['log_location']-cpu['log_location']).max()),
  metric_differences={key:full[key]-prior[key] for key in ('log_mse','group_log_mse','brier','group_brier','log_loss')},
  runtime_development_metrics=full,worker_test_used=False,core_retrained_in_this_phase=False,frontend_fitted=False,general_foundation_quality_established=False)
 failures=[]
 for key in ('gpu_cpu_probability_max_abs','gpu_cpu_log_location_max_abs'):
  if not np.isfinite(verification[key]) or verification[key]>NUMERICAL_TOLERANCES[key]:failures.append(key)
 for key,value in verification['metric_differences'].items():
  if not np.isfinite(value) or abs(value)>NUMERICAL_TOLERANCES[key]:failures.append(key)
 verification.update(numerical_tolerances=NUMERICAL_TOLERANCES,qualified=not failures,numerical_gate_failures=failures)
 write_json(folder/'materialization.json',verification)
 if failures:raise ValueError('worker artifact failed predeclared numerical gates: '+','.join(failures))
 print(json.dumps(dict(event='materialized',arm=args.arm,artifact=binding,actual_parameters=receipt['actual_parameters'],changed_head_elements=verification['net_changed_elements'],hidden_error=hidden_error,metric_differences=verification['metric_differences'])),flush=True)

def main():
 os.umask(0o077);parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
 prep=sub.add_parser('prepare');prep.add_argument('--dataset',required=True);prep.add_argument('--output',required=True)
 col=sub.add_parser('collect')
 for name in ('output','arm','parent','parent-sha256','model-source','scale'):col.add_argument('--'+name,required=True)
 col.add_argument('--device',default='cuda');col.add_argument('--cpu-threads',type=int,default=2);col.add_argument('--time-budget',type=float,default=180);col.add_argument('--initial-body',action='store_true')
 fit_parser=sub.add_parser('fit');fit_parser.add_argument('--output',required=True);fit_parser.add_argument('--arm',required=True);fit_parser.add_argument('--cpu-threads',type=int,default=2)
 mat=sub.add_parser('materialize');mat.add_argument('--output',required=True);mat.add_argument('--arm',required=True);mat.add_argument('--device',default='cuda');mat.add_argument('--cpu-threads',type=int,default=2)
 args=parser.parse_args()
 if getattr(args,'cpu_threads',1)<1 or not 0<getattr(args,'time_budget',1)<=240:parser.error('invalid bounded worker phase configuration')
 from fit import fit
 return {'prepare':prepare,'collect':collect,'fit':fit,'materialize':materialize}[args.command](args)

if __name__=='__main__':main()
