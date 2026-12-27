"""Typed, immutable worker-cost research helpers; no global autograd training."""
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import numpy as np

SCHEMA='hepta.hcsn.stem.worker-cost-role.v1'
SOURCE_NAMES=('common.py','data.py','fit.py','phase.py')
ALPHAS=(1e-6,1e-4,1e-2,1.,100.,10000.)
DATA_SHA='cefbf1043cd34b9a2b269b6039197a98eacfd98f6b381f5e55cbb56f91148405'
Q24=1<<24
ADAPTER_SEED=4987801
NUMERICAL_TOLERANCES={'gpu_cpu_log_location_max_abs':5e-4,'gpu_cpu_probability_max_abs':5e-5,'log_mse':5e-3,'group_log_mse':5e-3,'brier':5e-5,'group_brier':5e-5,'log_loss':5e-4}
BRIDGE_SOURCES={'runtime_contract.py':'32403bd49042a41ec8b14a1ca5fa81c00ec71dd45fa19daece1d41ffd19abd53','checkpoint_runtime.py':'2dd8681e7d95e19ed3b10b85602b761a5dae229953c8941c9d743183905c387f','shared_latent_runtime.py':'97365042069280b4c5c1d881bfe117c9b170fbe73ac265621a0c35da37085fd3'}
CLASSES=('python','shell','build_tool','repository_tool','filesystem_inspection','system_tool','other_language_runtime','hepta_binary')
FIELDS=['exe_'+name for name in CLASSES]+['timeout_seconds','cpu_quota_percent','memory_max_bytes','nice']+['present_'+name for name in ('timeout_seconds','cpu_quota_percent','memory_max_bytes','nice')]
DEFINITION=dict(schema=SCHEMA,input_fields=FIELDS,input_width=16,
 duration_target='log1p(supervisor_elapsed_ms / 1000)',duration_decoder='1000 * expm1(max(log_location, 0))',
 duration_scope='back-transformed log location conditional on qualified uncensored completion; not arithmetic expected duration',
 failure_classes=['qualified_zero_exit','qualified_nonzero_exit'],
 failure_scope='P(nonzero exit | qualified, noncensored, complete durable terminal receipt, observed features)',
 state_policy='one cold event per physical execution; no historical queue/load/state imputation',
 latent_profile='tanh_unit_v1/host-f64-math-tanh/nearest-even-q24/full-width',
 input_profile='fixed-unit-transform/train-present-resource-normalization/clamp8/f32/nearest-even-q24/body-dtype',
 new_frontend='new seeded 16-to-D affine projection, fixed during this readout phase',
 body_updates=False,input_projection_updates=False,head_dtype='float32',
 runtime_validation_tolerances=NUMERICAL_TOLERANCES,
 action_proposal=None,confidence_ppm=None,calibration_status='unavailable',authority='advisory_only')

def sha_file(path):
 h=hashlib.sha256()
 with open(path,'rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()

def json_digest(x):
 return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def sources():
 return {n:sha_file(Path(__file__).parent/n) for n in SOURCE_NAMES}

def write_json(path,value):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 if path.exists():raise FileExistsError(str(path))
 tmp=path.with_name(path.name+'.tmp')
 with open(tmp,'x') as f:
  json.dump(value,f,indent=2,ensure_ascii=False,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
 os.replace(tmp,path)

def tensor_hash(t):
 import torch
 t=t.detach().cpu().contiguous();meta=json.dumps(dict(shape=list(t.shape),dtype=str(t.dtype)),sort_keys=True).encode()
 return hashlib.sha256(meta+t.reshape(-1).view(torch.uint8).numpy().tobytes()).hexdigest()

def checkpoint(path,expected):
 import torch
 with open(path,'rb') as f:
  h=hashlib.sha256()
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
  if h.hexdigest()!=expected:raise ValueError('checkpoint SHA mismatch')
  f.seek(0);x=torch.load(f,map_location='cpu',weights_only=True)
 return x

def load_plan(root):
 p=json.loads((Path(root)/'plan.json').read_text())
 if p['schema']!=SCHEMA or p['sources']!=sources() or p['worker_test_targets_materialized']:raise ValueError('phase plan/source/schema changed')
 return p

def normalize(raw,norm):
 raw=np.asarray(raw,np.float64)
 if raw.ndim!=2 or raw.shape[1]!=16 or not np.isfinite(raw).all():raise ValueError('invalid raw metadata')
 if np.any((raw[:,:8]!=0)&(raw[:,:8]!=1)) or np.any(raw[:,:8].sum(1)!=1):raise ValueError('invalid executable category')
 if np.any((raw[:,12:]!=0)&(raw[:,12:]!=1)):raise ValueError('invalid presence bits')
 limits=[(1,604800),(1,1000),(16777216,2**63-1),(0,19)]
 for j,(lo,hi) in enumerate(limits,8):
  present=raw[:,j+4]==1
  if np.any((~present)&(raw[:,j]!=0)) or np.any(present&((raw[:,j]<lo)|(raw[:,j]>hi)|(raw[:,j]!=np.rint(raw[:,j])))):raise ValueError('invalid resource metadata or missing placeholder')
 fixed=raw.copy();fixed[:,8]=np.log1p(raw[:,8]);fixed[:,9]=raw[:,9]/100.;fixed[:,10]=np.log1p(raw[:,10]/1048576.);fixed[:,11]=raw[:,11]/19.
 for j in range(8,12):
  present=raw[:,j+4]==1;fixed[:,j]=np.where(present,(fixed[:,j]-norm['resource_mean'][j-8])/norm['resource_std'][j-8],0.)
 if not np.isfinite(fixed).all():raise ValueError('nonfinite normalized metadata')
 clipped=np.clip(fixed,-8.,8.).astype(np.float32);q=np.rint(clipped.astype(np.float64)*Q24).astype(np.int32)
 return fixed,q,dict(components=int((np.abs(fixed)>8).sum()),rows=int((np.abs(fixed)>8).any(1).sum()))

def export_hidden(hidden):
 a=hidden.detach().double().cpu().numpy()
 if not np.isfinite(a).all():raise ValueError('nonfinite hidden')
 transformed=np.fromiter((math.tanh(float(v)) for v in a.reshape(-1)),np.float64,count=a.size).reshape(a.shape)
 return (np.rint(transformed*Q24)/Q24).astype(np.float32)

def model_classes(source):
 import torch
 sys.path.insert(0,str(Path(source).resolve()))
 from config import HCSNConfig
 from model import HCSNStem
 class ProfileReadout(torch.nn.Linear):
  def forward(self,hidden):
   x=torch.as_tensor(export_hidden(hidden),device=hidden.device,dtype=torch.float32)
   return torch.nn.functional.linear(x,self.weight,self.bias)
 return HCSNConfig,HCSNStem,ProfileReadout

def build_worker(parent,source,initial_body=False):
 import torch
 HCSNConfig,HCSNStem,ProfileReadout=model_classes(source);dtype=getattr(torch,parent['contract']['dtype'])
 if initial_body:
  with torch.random.fork_rng(devices=[]):
   torch.manual_seed(parent['contract']['seed']);old=HCSNStem(HCSNConfig(**parent['config']),device='cpu',dtype=dtype)
  body={n:t for n,t in old.state_dict().items() if n.startswith('blocks.')}
  for n,t in body.items():
   if tensor_hash(t)!=parent['initial_hashes']['tensors'][n]['sha256']:raise ValueError('initial body reconstruction differs')
 else:body={n:t for n,t in parent['model'].items() if n.startswith('blocks.')}
 config=dict(parent['config'],input_dim=16,heads={'cost_log':{'kind':'mse','dim':1},'exit_class':{'kind':'ce','dim':2}})
 model=HCSNStem(HCSNConfig(**config),device='meta',dtype=dtype)
 with torch.random.fork_rng(devices=[]):
  torch.manual_seed(ADAPTER_SEED);adapter=torch.nn.Linear(16,config['width'],bias=True,device='cpu',dtype=dtype)
 state=dict(body,**{'input_projection.'+n:t for n,t in adapter.state_dict().items()})
 for name,dim in [('cost_log',1),('exit_class',2)]:
  model.heads[name]=ProfileReadout(config['width'],dim,bias=True,device='meta',dtype=torch.float32)
  state['heads.'+name+'.weight']=torch.zeros(dim,config['width'],dtype=torch.float32);state['heads.'+name+'.bias']=torch.zeros(dim,dtype=torch.float32)
 model.load_state_dict(state,strict=True,assign=True);model.eval().requires_grad_(False)
 return model,config

def sigmoid(x):
 x=np.asarray(x,np.float64);return np.exp(-np.logaddexp(0.,-x))

def decode(cost_log,exit_logits):
 cost_log=np.asarray(cost_log,np.float64).reshape(-1);exit_logits=np.asarray(exit_logits,np.float64)
 if exit_logits.shape!=(len(cost_log),2) or not np.isfinite(cost_log).all() or not np.isfinite(exit_logits).all():raise ValueError('nonfinite head output')
 positive=np.maximum(cost_log,0.)
 if np.any(positive>np.log1p((2**63-1)/1000.)):raise ValueError('duration exceeds declared int64-ms scope')
 return dict(log_location=positive,back_transformed_log_location_ms=np.expm1(positive)*1000.,nonzero_exit_probability=sigmoid(exit_logits[:,1]-exit_logits[:,0]),negative_log_mask=cost_log<0,projected_negative_log_count=int((cost_log<0).sum()))
