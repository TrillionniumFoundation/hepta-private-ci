"""Paired F32 weight replay. Forecast first, settle independently, never select on later data."""
from pathlib import Path
import csv,sys,hashlib,json,itertools,os
import numpy as np
from scipy.special import softmax
HERE=Path(__file__).resolve().parent
D=Path(os.environ.get("R16_DEVICE",HERE.parent/'device'));E=Path(os.environ.get('EVIDENCE',HERE.parents[1]/'evidence'))
R=Path(os.environ.get('OUT',HERE/'results'));R.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def get(p,h):
 assert sha(p)==h;return np.load(p)
def save(p,v):
 with (R/p).open('w',newline='')as f:
  w=csv.DictWriter(f,list(v[0]));w.writeheader();w.writerows(v)
obs=get(E/'sample.npz','d48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a')
arms=get(D/'arms.npz','5dcdf9381a04e0ace319be0e7fcad411d0da1c0c7c6e78dffcc17895339f1c00')
names=['v8','cal_only']
info=json.loads(str(arms['meta']))
newnames=[str(x['f'])+'_'+x['name']for x in info]
assert len(set(newnames))==10
names+=newnames;names+=['row_'+x for x in newnames]
GA=15/16
M=obs['M'];V=GA*obs['V']
def prepare(key):
 if key in ('N','D'):
  keep=(obs['A_t']//86400000<20788)==(key=='N')
  sel=keep[obs['A_ix']];ix=(keep.cumsum()-1)[obs['A_ix'][sel]]
  assert np.array_equal(arms['base'],obs['A_z'])
  return obs['A_t'][keep],ix,obs['A_cost'][sel],arms['base'][sel],arms['scores'][:,sel]
 q=np.load(D/'new.npz');m=np.load(D/'forecast.npz')
 assert str(m['meta'])==str(arms['meta'])
 idx=q[key+'_ix'];t=q[key+'_t'];ts=t[idx]-q[key+'_age']
 i=np.searchsorted(m['anchor'],ts)
 assert np.array_equal(m['anchor'][i],ts)and np.array_equal(m['parent'][i],q[key+'_z'])
 return t,idx,q[key+'_cost'],q[key+'_z'],m['scores'][:,i]
def act(t,idx,cost,parent,scores):
 z=np.concatenate([parent[None],parent[None],scores,scores],0).astype(float)
 d=np.r_[0,.025*np.ones(11),np.zeros(10)]
 alpha=obs['alpha']+d;beta=obs['beta'][None]-d[:,None]*np.eye(7)[1]
 prob=softmax(z,axis=-1)*alpha[:,None,None]+beta[:,None]
 assert prob.min()>0 and np.max(abs(prob.sum(2)-1))<1e-12
 a=np.stack([np.clip(s*M-cost[:,None,None]-.1+V[idx%4,:2,None],-4,4)-V[idx%4,1:,None]for s in [1,-1]],2)
 adv=np.einsum('urak,nuk->nura',a,prob)
 assert adv[0,:,:,0].max()<0
 ans=np.zeros((len(names),len(t),2),dtype='i1')
 ans[:,idx]=np.array([0,1,-1])[np.concatenate([np.zeros(adv.shape[:3]+(1,)),adv],-1).argmax(-1)]
 left=np.full((len(names),len(t)//4),2);path=np.zeros_like(ans[:,:,0])
 for j in range(4):
  path[:,j::4]=np.where(left,np.take_along_axis(ans[:,j::4],(left-1)[:,:,None],axis=2)[:,:,0],0)
  left-=abs(path[:,j::4])
 assert left.min()>=0
 if len(idx)==365 and len(t)==420:
  assert np.all(np.abs(path[2:12]).sum(1)==7)
  assert np.all((path[2:12]==1).sum(1)==1)
 if len(idx)==34 and len(t)==36:
  assert all(abs(path[j]).sum()==3 and (path[j]==1).sum()==1 for j,n in enumerate(names) if n.startswith('399_'))
 return path,prob
def score(t,idx,path,prob,y,pay,group):
 pos=y>=0;assert len(y)==len(idx) and pos.any()
 days=t[::4]//86400000;uniq=np.unique(days)
 assert np.array_equal(t//86400000,np.repeat(days,4))
 sel=np.array([~np.isin(days,e)for n in range(3)for e in itertools.combinations(uniq,n)])
 nq=np.where(pos)[0]
 nll=-np.log(prob[:,nq,y[pos]]).mean(1)
 brier=((prob[:,pos]-np.eye(7)[y[pos]])**2).sum(-1).mean(1)
 hits=(prob[:,pos].argmax(2)==y[pos]).sum(1)
 items=[]
 for j,lag in enumerate([1,250,1000]):
  for fee in [0,.1,.25,.5]:
   x=np.where(path!=0,path*pay[:,j,0]-pay[:,j,1]-fee,0).reshape(len(names),-1,4)
   missing=np.isnan(x).sum((1,2))
   lo=hi=0.
   for r in x.transpose(2,0,1)[::-1]:
    lo=np.nan_to_num(np.clip(r+GA*lo,-4,4),nan=-4.)
    hi=np.nan_to_num(np.clip(r+GA*hi,-4,4),nan=4.)
   cash=np.nansum(x,2)
   wc,wu=(cash@sel.T).min(1),(lo@sel.T).min(1)
   abs_pass=(wu>1e-10)&(wc>1e-10)&(missing==0)
   rel=((lo-hi[[0]])@sel.T).min(1)
   for u,n in enumerate(names):
    row=dict(group=group,arm=n,lag=lag,fee=fee,trades=int(abs(path[u]).sum()),calls=int((path[u]==1).sum()),missing=missing[u],known_cash=cash[u].sum(),lower=lo[u].sum(),upper=hi[u].sum(),delete_cash=wc[u] if not missing[u]else None,delete_ndu=wu[u],abs_pass=int(abs_pass[u]),rel_min=rel[u],vs_parent=int(abs_pass[u]and rel[u]>1.e-10),labels=len(nq),hits=hits[u],nll=nll[u],brier=brier[u])
    items.append(row)
 return items
def settle(k,F):
 t,idx,*_=prepare(k)
 if k in ['N','D']:
  keep=(obs['A_t']//86400000<20788)==(k=='N')
  lab=np.load(E/'score.npz');ii=obs['A_ix'][keep[obs['A_ix']]]+32
  assert np.array_equal(lab['ts'][ii],t[idx]-obs['A_age'][keep[obs['A_ix']]])
  y=lab['y'][ii];p=obs['A_pay'][keep]
 else:
  s=np.load(D/(k+'.npz'));p=s[k+'_pay'];y=s[k+'_outcome'][idx,0]
 v=score(t,idx,F[k+'_path'],F[k+'_prob'],y,p,k)
 if k=='F':
  for name,h in [('F_dec',t//86400000>=20788),('F_new_archive',np.load(D/'new.npz')['F_fresh'])]:
   sel=h[idx];ix=(h.cumsum()-1)[idx[sel]]
   v+=score(t[h],ix,F[k+'_path'][:,h],F[k+'_prob'][:,sel],y[sel],p[h],name)
 save(k+'_metrics.csv',v)
 for group in sorted(set(q['group']for q in v)):
  for n in ['v8','cal_only','365_quota14','365_Adam768','399_quota14']:
   rows=[q for q in v if q['group']==group and q['arm']==n]
   q=rows[1]
   print(group,n,q['trades'],q['calls'],round(q['known_cash'],4),round(q['lower'],4),round(q['nll'],5),sum(q['abs_pass']for q in rows))
if __name__=='__main__':
 if sys.argv[1]=='freeze':
  f={}
  for k in 'NDBCF':f[k+'_path'],f[k+'_prob']=act(*prepare(k))
  np.savez_compressed(R/'locked.npz',**f)
  paths=[Path(__file__),R/'locked.npz',D/'new.npz',D/'forecast.npz',D/'arms.npz']
  h={p.name:sha(p)for p in paths}
  (R/'seal.json').write_text(json.dumps(dict(inputs=h,names=names),indent=2)+'\n')
  print(sha(R/'seal.json'))
 elif sys.argv[1]=='old':
  for k in 'ND':
   a,b=act(*prepare(k));settle(k,{k+'_path':a,k+'_prob':b})
 else:
  h=json.loads((R/'seal.json').read_bytes())
  for p in [Path(__file__),R/'locked.npz',D/'new.npz',D/'forecast.npz',D/'arms.npz']:assert sha(p)==h['inputs'][p.name]
  assert h['names']==names;settle(sys.argv[1],np.load(R/'locked.npz'))
