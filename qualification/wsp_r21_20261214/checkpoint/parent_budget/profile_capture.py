"""Pinned actual Torch profile, private capture and verification, no live edits."""
import ast,hashlib,io,json,os,sys,time
from pathlib import Path
from types import SimpleNamespace
os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',CUDA_VISIBLE_DEVICES='',HIP_VISIBLE_DEVICES='',ROCR_VISIBLE_DEVICES='');os.umask(0o077)
PINS={'source':'94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0','parent':'52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73','base':'9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204','model_source':'64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d','resident_source':'5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb'}
def sha(b):return hashlib.sha256(b).hexdigest()
def ints(a):
 import numpy as np
 for v in np.ascontiguousarray(a,dtype='<f4').view('<u4').ravel():
  q=int(v);e=(q>>23)&255;m=q&((1<<23)-1);assert e<255
  n=m if e==0 else ((1<<23)|m)<<(e-1)
  yield -n if q>>31 else n

def exact_norms(parent,candidate):
 d=n=0
 for p,c in zip(ints(parent),ints(candidate),strict=True):d+=p*p;n+=(c-p)**2
 return {'denominator_scaled_2p298':str(d),'numerator_scaled_2p298':str(n)}

def construct(cfg):
 import numpy as np
 import torch
 from torch import nn
 from torch.nn import functional as F
 from safetensors.torch import load
 torch.set_num_threads(2);torch.set_num_interop_threads(1);torch.set_grad_enabled(False)
 raw={}
 for k in ('source','parent','model_source','resident_source'):
  p=Path(cfg[k]);before=p.stat();b=p.read_bytes();after=p.stat()
  assert (before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
  assert sha(b)==PINS[k],k;raw[k]=b
 bp=Path(cfg['base']);before=bp.stat();base={}
 with bp.open('rb') as f:
  assert hashlib.file_digest(f,'sha256').hexdigest()==PINS['base']
  f.seek(0);n=int.from_bytes(f.read(8),'little');meta=json.loads(f.read(n))
  for k in ('scorer.1.weight','scorer.1.bias','scorer.3.weight','scorer.3.bias','act_head.2.weight','act_head.2.bias'):
   q=meta[k];lo,hi=q['data_offsets'];f.seek(8+n+lo)
   base[k]=np.frombuffer(f.read(hi-lo),dtype={'F16':'<f2','F32':'<f4'}[q['dtype']]).astype('float32').reshape(q['shape'])
 after=bp.stat();assert (before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
 ns={'torch':torch,'nn':nn,'F':F,'ContractError':RuntimeError,'PROFILE':{'global_relative_limit':.0025,'per_layer_relative_limit':.005}}
 tree=ast.parse(raw['model_source']);resident=ast.parse(raw['resident_source'])
 row=next(x for x in tree.body if isinstance(x,ast.ClassDef) and x.name=='RowLoRALinear')
 cell=next(x for x in tree.body if isinstance(x,ast.ClassDef) and x.name=='TradingDecisionCell')
 norm=next(x for x in cell.body if isinstance(x,ast.FunctionDef) and x.name=='norm_report')
 action=next(x for x in resident.body if isinstance(x,ast.ClassDef) and x.name=='MaskedActionLinear')
 exec(compile(ast.Module(body=[row,norm,action],type_ignores=[]),'pinned_actual_profile','exec'),ns)
 adapters={}
 for name,outs,ins in [('scorer.1',768,768),('scorer.3',1,768),('act_head.2',2,256)]:
  layer=nn.Linear(ins,outs);layer.weight.copy_(torch.from_numpy(base[name+'.weight']));layer.bias.copy_(torch.from_numpy(base[name+'.bias']))
  a=ns['MaskedActionLinear'](layer) if name=='act_head.2' else ns['RowLoRALinear'](layer,list(range(4)) if outs==768 else [0],2 if outs==768 else 1,20261007)
  adapters[name]=a.requires_grad_(False).eval()
 source=load(raw['source']);parent=load(raw['parent'])
 def assign(state):
  for name,a in adapters.items():
   for key in ('A','B'):
    t='model.'+name+'.'+key
    if t in state:getattr(a,key).copy_(state[t])
    else:assert name=='act_head.2' and not torch.count_nonzero(a.B)
 assign(parent);refs={n:a.full_effective_weight().detach().clone() for n,a in adapters.items()}
 obj=SimpleNamespace(adapters=adapters,parent_effective=refs);assign(source)
 return np,torch,load,base,raw,adapters,refs,obj,assign,ns['norm_report']

def main(cfg):
 started=time.monotonic();np,torch,load,base,raw,adapters,refs,obj,assign,norm=construct(cfg)
 out=Path(cfg['output']);out.mkdir(parents=True,exist_ok=True);source_norm=norm(obj)
 if cfg['phase']=='capture':
  values={'base_output':base['scorer.3.weight'],'base_output_bias':base['scorer.3.bias']};exact={}
  for name,a in adapters.items():
   key=name.replace('.','_');p=refs[name].numpy().copy();s=a.full_effective_weight().numpy().copy()
   values['parent_'+key]=p;values['source_'+key]=s;exact[name]=exact_norms(p,s)
  buf=io.BytesIO();np.savez_compressed(buf,**values);data=buf.getvalue()
  with (out/'profile_snapshot.npz').open('xb') as f:f.write(data)
  result={'schema':'hepta.wsp.actual-parent-profile-capture.v1','pins':PINS,'norm_report_source':source_norm,'exact_squared_norms':exact,'snapshot_sha256':sha(data),'snapshot_bytes':len(data),'arrays':{k:{'shape':list(v.shape),'sha256':sha(v.tobytes())} for k,v in values.items()},'missing_parent_action_pair_semantics':'initialized B zero; full effective parent action equals base','actual_pinned_norm_report':True,'device':'cpu','torch':torch.__version__,'numpy':np.__version__};name='profile_capture.json'
 else:
  candidate_result=json.loads((out/'verification_input.json').read_bytes());records={}
  for r in candidate_result['candidates']:
   p=out/r['filename'];b=p.read_bytes();assert sha(b)==r['sha256'];assign(load(b));report=norm(obj)
   exact={n:exact_norms(refs[n].numpy(),a.full_effective_weight().numpy()) for n,a in adapters.items()}
   expected=np.asarray(r['actual_output_bits'],dtype='<u4')
   assert np.array_equal(adapters['scorer.3'].full_effective_weight().numpy().ravel().view('<u4'),expected)
   assert report['within_profile']==r['actual_full_profile_pass']
   for layer in exact:assert exact[layer]==r['exact_squared_norms'][layer],(r['id'],layer)
   records[r['id']]={'sha256':r['sha256'],'norm_report':report,'exact_squared_norms':exact,'effective_output_bits_match_solver':True,'all_exact_norms_match_solver':True}
  assign(load(raw['source']));assert norm(obj)==source_norm
  result={'schema':'hepta.wsp.budget-candidates-pinned-profile-verification.v1','pins':PINS,'candidates':records,'in_memory_source_restore_exact':True,'actual_pinned_norm_report':True,'device':'cpu','torch':torch.__version__,'numpy':np.__version__};name='profile_verification.json'
 for k in ('source','parent','model_source','resident_source'):assert sha(Path(cfg[k]).read_bytes())==PINS[k]
 result.update(seconds=time.monotonic()-started,production_writes=0,broker_calls=0,source_files_unchanged=True)
 with (out/name).open('x') as f:json.dump(result,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
 print(json.dumps({'phase':cfg['phase'],'seconds':result['seconds'],'complete':True,'source_within_profile':source_norm['within_profile']}),flush=True)
if __name__=='__main__':main(json.loads(sys.argv[1]))
