"""Pinned CPU numerical qualification: no optimizer update or selection."""
from pathlib import Path
import hashlib, json, os, resource, signal, sys, time, traceback
HERE = Path(__file__).resolve().parent
ASSET = Path('/home/qian-qi/wsp_scan_strong_cpu_r2_20261222_a467/assets_stage_v1')
def pin(b): return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def main():
 start,cpu=time.monotonic(),time.process_time()
 resource.setrlimit(resource.RLIMIT_CPU,(90,91))
 resource.setrlimit(resource.RLIMIT_AS,(3*1024**3,3*1024**3))
 resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
 def expire(*args): raise TimeoutError('CPU qualification 120s wall')
 signal.signal(signal.SIGALRM,expire);signal.alarm(120)
 for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):os.environ[k]='1'
 sys.dont_write_bytecode=True
 frozen=json.loads((ASSET/'FROZEN.json').read_bytes())
 assets=json.loads((ASSET/'ASSET_RESULT.json').read_bytes())
 assert assets['completed'] and assets['git_blobs']==558
 for n,i in assets['files'].items():assert pin((ASSET/'assets'/n).read_bytes())==i
 sys.path.insert(0,str(ASSET/'assets/source'))
 import numpy as np
 import torch
 from weightcode.baselines.instance_io import load_instance
 from weightcode.baselines.fit import seqgrad as SG,scanrefs as R,runner
 from weightcode.common.identity import params_sha256
 torch.set_num_threads(1);torch.set_num_interop_threads(1)
 assert torch.__version__=='2.15.0+cpu' and not torch.cuda.is_available()
 instance=load_instance(ASSET/'assets/downloads/hf/weights/instances/ncc5c260f');base=instance.params
 assert instance.params_sha256==frozen['parent_sha256']
 assert params_sha256(instance.evidence)==frozen['experience_sha256']
 assert instance.forward_sha256==frozen['forward_sha256']
 evidence=runner.load_scan_evidence(instance)
 assert evidence.n_rand==1 and evidence.n_replay==64 and evidence.x.shape==(65,59)
 x,y=(torch.from_numpy(np.ascontiguousarray(a)) for a in (evidence.x,evidence.y))
 counts={'numpy_forward_rows':0,'torch_forward_rows':0,'backward_rows':0,'optimizer_updates':0,'dev_queries':0,'test_queries':0}
 active=[False]
 def forward(p,xx):
  counts['numpy_forward_rows']+=len(xx);torch.set_flush_denormal(False)
  try:return instance.forward(p,xx)
  finally:torch.set_flush_denormal(active[0])
 rows=[];grads=[]
 for flush in (False,True):
  active[0]=flush;assert torch.set_flush_denormal(flush)
  model=SG.rebuild(base);wall0,cpu0=time.monotonic(),time.process_time()
  parity=R.device_parity(model,base,forward,evidence.x,'cpu');counts['torch_forward_rows']+=len(x)
  loss=SG.token_loss(model,x,y);counts['torch_forward_rows']+=len(x)
  loss.backward();counts['backward_rows']+=len(x)
  grad=np.concatenate([p.grad.detach().numpy().reshape(-1).copy() for _,p in sorted(model.named_parameters())])
  assert grad.shape==(803975,) and np.isfinite(grad).all()
  assert params_sha256(SG.T.export_seq_params(model))==frozen['parent_sha256']
  grads.append(grad)
  rows.append({'flush_denormal_training':flush,'numpy_flush_denormal':False,'training_ce':float(loss.detach()),'parity':parity,'gradient_l2':float(np.linalg.norm(grad.astype(np.float64))),'gradient_max_abs':float(np.abs(grad).max()),'CPU_seconds':time.process_time()-cpu0,'wall_seconds':time.monotonic()-wall0})
  del model
 torch.set_flush_denormal(False)
 diff=grads[1].astype(np.float64)-grads[0].astype(np.float64)
 fit=R.rulegen_fit_set('addprim_jump','full');xx,yy,record=R.fit_rows('rulegen_grad_full',instance,evidence,fit)
 assert len(xx)==len(yy)==2065
 result={'schema':'hepta.scan.cpu-numeric-qualification.v1','completed':True,'torch':torch.__version__,'numpy':np.__version__,'python':sys.version,'parent_sha256':frozen['parent_sha256'],'asset_result':pin((ASSET/'ASSET_RESULT.json').read_bytes()),'counts':counts,'rows':rows,'gradient_difference_l2':float(np.linalg.norm(diff)),'gradient_difference_max_abs':float(np.abs(diff).max()),'rulegen_fit_shape':list(xx.shape),'rulegen_xy_sha256':params_sha256({'x':xx,'y':yy}),'rulegen_fit_record':record,'no_optimizer_or_selection':True,'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start,'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
 signal.alarm(0)
 with (HERE/'CPU_NUMERIC_QUALIFICATION.json').open('x') as f:json.dump(result,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
 print(json.dumps({k:v for k,v in result.items() if k!='rulegen_fit_record'}),flush=True)
if __name__=='__main__':
 try:main()
 except BaseException as e:
  with (HERE/'CPU_NUMERIC_FAILURE.json').open('x') as f:json.dump({'error':repr(e),'traceback':traceback.format_exc()},f,indent=2)
  raise
