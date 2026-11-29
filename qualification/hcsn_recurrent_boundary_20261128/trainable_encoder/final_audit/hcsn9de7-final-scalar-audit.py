import sys,json,hashlib,time,os
from pathlib import Path
import numpy as np, torch
home=Path.cwd(); source=home.parent/'hcsn-cremad-e0bf-20261127'; sys.path[:0]=[str(home),str(source/'src')]
from study import Data,HASHES,inference
from delta_probe import net_from,set_beta
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text())
torch.set_num_threads(1)
out=home/'scalar-edits'; run=home/'run'; t=read(out/'terminal.json'); s=read(out/'seal.json'); m=read(run/'seal.json'); v=read(run/'strict_verification.json')
assert t['own_seal']==sha(out/'seal.json') and s['main_seal']==sha(run/'seal.json') and v['seal_sha']==sha(run/'seal.json') and v['terminal_sha']==sha(run/'terminal.json')
for f,h in HASHES.items():assert sha(source/f)==h
for f,h in s['sources'].items():assert sha(home/f)==h
data=Data(source); results={}; start=time.time()
for key,row in s['rows'].items():
 seed,rung=row['seed'],row['rung']; par=m[f'returning-{seed}']['history'][rung]; assert par==row['parent']; w=run/f'returning-{seed}'/par['file']; assert sha(w)==par['weight_sha']
 net=net_from(source,home,data,seed,w)
 for arm,rec in row['records'].items():
  ident=f'{key}-{arm}'; set_beta(net,rec['beta']); result={'weight_sha':sha(w),'beta':rec['beta']}
  for split,idx,h,quality in [('dev',data.dev,rec['score_sha'],rec['dev']),('held',data.test,t['models'][ident]['sha'],t['models'][ident]['held'])]:
   p=out/f'{ident}-{split}.npz'; assert sha(p)==h
   with np.load(p) as z:orig=z['logits']
   replay=inference(net,data,idx).numpy(); y=data.y[idx].numpy(); zz=replay.astype(float); nll=float((np.logaddexp.reduce(zz,axis=1)-zz[np.arange(len(y)),y]).mean()); acc=float((zz.argmax(1)==y).mean())
   assert np.array_equal(orig,replay) and abs(nll-quality['nll'])<1e-10 and abs(acc-quality['accuracy'])<1e-10, (ident,split)
   result[split]={'sha256':h,'logit_sha256':hashlib.sha256(replay.tobytes()).hexdigest(),'count':int(replay.size),'bitwise_equal':True,'nll':nll,'accuracy':acc}
  results[ident]=result
 print(key,flush=True)
groups=[np.where(data.actors[data.test]==a)[0] for a in np.unique(data.actors[data.test])]; draw=np.random.default_rng(812453).integers(0,len(groups),(4000,len(groups))); den=np.array(list(map(len,groups)))[draw].sum(1); y=data.y[data.test].numpy()
for rung in ('epoch1','time120','time900','time2600'):
 for lhs,rhs in [('forward_grid','parent'),('scalar_bp','parent'),('forward_grid','scalar_bp')]:
  dif=[]
  for seed in (137,311,557):
   arr=[]
   for arm in (lhs,rhs):
    with np.load(out/f'{seed}-{rung}-{arm}-held.npz') as z:zz=z['logits'].astype(float)
    arr.append(np.logaddexp.reduce(zz,axis=1)-zz[np.arange(len(y)),y])
   dif.append(arr[0]-arr[1])
  d=np.mean(dif,0); by=np.array([d[g].sum() for g in groups]); interval=np.quantile(by[draw].sum(1)/den,[.025,.975]); orig=t['paired'][f'{rung}-{lhs}-minus-{rhs}']; assert np.allclose(interval,orig['interval'],rtol=0,atol=1e-12) and abs(d.mean()-orig['mean'])<1e-12
report={'terminal_sha':sha(out/'terminal.json'),'seal_sha':sha(out/'seal.json'),'main_seal_sha':sha(run/'seal.json'),'main_strict_sha':sha(run/'strict_verification.json'),'data_sha':sha(source/'data/data.npz'),'script_sha':sha(Path(__file__)),'models':len(results),'arrays':2*len(results),'logits':sum(x[k]['count'] for x in results.values() for k in ('dev','held')),'all_bitwise_equal':True,'paired_intervals_recomputed':12,'actors':len(groups),'elapsed_seconds':time.time()-start,'results':results,'paired':t['paired']}
p=home/'independent'/'scalar-final-independent-audit.json'; p.write_text(json.dumps(report,indent=2)+'\n'); print('FINAL',sha(p),json.dumps({k:v for k,v in report.items() if k!='results'}),flush=True)
