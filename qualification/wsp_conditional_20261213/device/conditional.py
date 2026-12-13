"""Exact within-hour conditional likelihood plus date-paired max-statistic test."""
import numpy as np,io,hashlib,json,sys,zlib,base64,itertools,os
from pathlib import Path as P
cfg=json.load(sys.stdin)
folder=P(cfg['workspace'])
sha=lambda b:hashlib.sha256(b).hexdigest()
buf=(folder/'private.npz').read_bytes()
assert __debug__ and sha(buf)==cfg['settled']
q=np.load(io.BytesIO(buf));ix=q['ix'];part=q['part'];y=q['y'][:,0];day=q['day']
mask=(part=='B')&(y>=0)
p=(np.bincount(y[mask],minlength=7)+.5)/(mask.sum()+3.5)
names=['histogram'];z=[np.tile(np.log(p),(len(ix),1))]
seen=set()
for k,name in enumerate(('experiments','refine','timing') if cfg.get('expanded') else ('experiments','refine')):
 a=np.load(folder/(name+'.npz'))
 assert np.array_equal(a['y'],y) and np.array_equal(a['day'],np.unique(day,return_inverse=True)[1])
 for row,v,w in zip(a['names'],a['z'],a['weights'],strict=True):
  h=sha(w.tobytes())
  if h in seen:continue
  seen.add(h)
  names.append(str(k)+'_'+row);z.append(v)
z=np.stack(z).astype(float);assert len(names)==len(set(names))
def loss(z,y):return np.logaddexp.reduce(z,axis=-1)-z[:,np.arange(len(y)),y]
def conditional(m):
 arrays=[];days=[];ns=[]
 for hour in sorted(set(ix[m]//4)):
  j=np.where(m&(ix//4==hour)&(y>=0))[0]
  if len(np.unique(y[j]))<=1:continue
  assert len(set(day[j]))==1
  perm=np.array(sorted(set(itertools.permutations(y[j].tolist()))))
  h=z[:,j];h=h-h.mean(1,keepdims=True)
  u=h[:,np.arange(len(j))[None,:],perm].sum(2)
  score=h[:,np.arange(len(j)),y[j]].sum(1)
  ex=(np.logaddexp.reduce(u,axis=1)-score-np.log(len(perm)))/len(j)
  assert abs(ex[0])<2e-13
  days.append(day[j[0]]);ns.append(len(j));arrays.append(ex)
 days=np.asarray(days);a=np.array(arrays);g=np.array([a[days==d].mean(0) for d in np.unique(days)])
 return dict(hours=len(days),days=len(g),rows=sum(ns)),g
def adjust(g):
 n=len(g)
 M=np.linalg.norm(g,axis=0)
 b=np.divide(g,M,out=np.zeros_like(g),where=M>1.e-12)
 t=np.abs(b.sum(0));maxima=[]
 for i in range(0,1<<n,2048):
  s=(np.arange(i,min(1<<n,i+2048))[:,None]>>np.arange(n))&1
  maxima.extend(np.abs((1-2*s)@b).max(1).tolist())
 return (np.array(maxima)[:,None]>=t[None,:]-1.e-12).mean(0)
def calc(m):
 detail,g=conditional(m)
 idx=np.where(m&(y>=0))[0]
 v=loss(z[:,idx],y[idx]);d=day[idx]
 out=dict(detail=detail,nll=v.mean(1).tolist(),nll_day=np.mean([v[:,d==k].mean(1)for k in np.unique(d)],axis=0).tolist(),
   conditional=g.mean(0).tolist(),better_days=(g<-1.e-13).sum(0).tolist(),adjusted=adjust(g).tolist())
 return out,g
b,g0=calc(part=='B');c,g1=calc(part=='C');f,g2=calc(part=='F')
later,g3=calc((part=='F')&(day>max(day[part=='C'])))
primary=np.array([i for i,k in enumerate(names) if not any(s in k for s in ('random','shuffle','reverse','post_','pre_','perm'))])
# Centering is only for retrospective scoring. It is never supplied to an action rule.
take=lambda k:names[int(primary[np.argmin(np.array(c[k])[primary])])]
out=dict(names=names,B=b,C=c,F=f,later=later,selected=[take('conditional'),take('nll_day')],n=len(names)-1)
raw=json.dumps(out,separators=(',',':'),allow_nan=False).encode()
print('BUNDLE',sha(raw),base64.b64encode(zlib.compress(raw,9)).decode())
