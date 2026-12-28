"""Paired stream replay. Each candidate is installed, read back and evaluated in a temporary directory."""
from dynamic import *
import time,platform,sys,scipy
METHODS=['direct','rebuild','bp4','bp8','anchor']
OPS=[0,1,2,3,4,5,-2,-5,-4,-3,-1]
def clock():return np.array([time.perf_counter_ns(),time.process_time_ns()],dtype=np.int64)
def bp(x,t,epochs,initial=None):
 rng=np.random.default_rng(13)
 if initial is None:
  A=rng.normal(size=(62,48))*np.sqrt(2/62);B=rng.normal(size=(48,27))/np.sqrt(48)
  rate0=.018
 else:
  A,B=[z.copy()for z in initial];rate0=.003
 weights=[A,B];m=[np.zeros_like(w)for w in weights];v=[np.zeros_like(w)for w in weights];steps=0
 for epoch in range(epochs):
  index=rng.permutation(len(x));rate=rate0*(.15+.85*(1-epoch/epochs))
  for j in range(0,len(x),512):
   ids=index[j:j+512];u=x[ids]
   h=np.tanh(u@A);z=h@B
   p=np.exp(z-z.max(1)[:,None]);p/=p.sum(1)[:,None]
   dz=(p-t[ids])/len(ids)
   gradients=[u.T@((dz@B.T)*(1-h*h)),h.T@dz]
   steps+=1;eta=rate*np.sqrt(1-.999**steps)/(1-.9**steps)
   for i,w in enumerate(weights):
    g=gradients[i]+w/len(x)
    m[i]=.9*m[i]+.1*g;v[i]=.999*v[i]+.001*g*g
    w-=eta*m[i]/(np.sqrt(v[i])+1e-8)
 return weights
def bpx(r):return np.column_stack([X[r],np.ones(len(r))])
def serialize(m,linear):return dump(m)if linear else b''.join(a.astype('<f8',copy=False).tobytes()for a in m)
def install(td,m,linear,te):
 blob=serialize(m,linear);file=td/'snapshot';file.write_bytes(blob);file.replace(td/'current')
 wire=(td/'current').read_bytes();assert wire==blob
 if linear:z=scores(load(wire),te)
 else:
  assert len(wire)==48*(62+27)*8
  w=np.frombuffer(wire,'<f8');a=w[:62*48].reshape(62,48);b=w[62*48:].reshape(48,27)
  z=np.tanh(bpx(te)@a)@b
 return z.argmax(1).astype('u1'),hashlib.sha256(wire).hexdigest(),len(wire)
def run(strict):
 h=native()
 out=[];pred={k:np.full((len(OPS),len(y)),255,dtype='u1')for k in METHODS}
 with tempfile.TemporaryDirectory()as dest:
  for i,blocks,te in splits(strict):
   rng=np.random.default_rng(9123+i);active=np.zeros(len(y),bool)
   roots={};before=None
   for j,op in enumerate(OPS):
    block=blocks[abs(op)]
    active[block]=op>=0
    tr=np.flatnonzero(active);costs={};digests={}
    for mode in rng.permutation(METHODS):
     t=clock();linear=(mode in ('direct','rebuild'))
     if mode=='direct':
      if j==0:ed=Editor(h)
      ed.change(block,1 if op>=0 else -1);m=ed.fit()
     elif mode=='rebuild':m=rebuild(tr)
     elif mode=='anchor':
      if j==0:anchor=bp(bpx(block),Y[block],8)
      r=tr[~np.isin(tr,blocks[0])]
      if len(r):
       selected=np.random.default_rng(731).choice(blocks[0],min(len(r),len(blocks[0])),replace=False)
       r=np.sort(np.r_[r,selected]);m=bp(bpx(r),Y[r],1,anchor)
      else:m=anchor
     else:m=bp(bpx(tr),Y[tr],int(mode[-1]))
     fit=clock();p,digest,length=install(Path(dest),m,linear,te);stop=clock()
     pred[mode][j,te]=p
     if not j:roots[mode]=digest
     if j==len(OPS)-1:assert digest==roots[mode]
     digests[mode]=digest
     costs[mode]=dict(fit=(fit-t).tolist(),total=(stop-t).tolist(),bytes=length,ok=int((p==y[te]).sum()),mistake=int(((p>0)&(y[te]==0)).sum()))
     if mode=='direct':
      joins=[set(ids[62:].tolist())for ids,w in m]
      changed=sum(len(u-v)for u,v in zip(joins,before))if before else 0
      before=joins
    assert np.array_equal(active,ed.active)
    assert digests['direct']==digests['rebuild'] and np.array_equal(pred['direct'][j,te],pred['rebuild'][j,te])
    out.append(dict(fold=i,step=j,op=op,n=len(tr),test=len(te),events=len(block),changed=changed,digest=digests,times=costs))
   print(i,len(tr),'done',flush=True)
 assert all(v.max()<27 for v in pred.values())
 return out,pred
def summarize(out,pred):
 sums={}
 for name,steps in [('init',[0]),('add',range(1,6)),('withdraw',range(6,11)),('all',range(11)),('onboarded',[5])]:
  events=[r for r in out if r['step']in steps];sums[name]={}
  tm={}
  for mode,v in pred.items():
   p=v[list(steps)]
   tm[mode]=np.array([[np.array([r['times'][mode][attr]for r in events if r['fold']==i]).sum(0)for attr in ('fit','total')]for i in range(20)])
   sums[name][mode]=dict(total=p.size,ok=int((p==y).sum()),rate=float((p==y).mean()),mistake=int(((p>0)&(y==0)).sum()),active_ok=int(((p==y)&(y>0)).sum()),times_sec=(tm[mode].sum(0)/1e9).tolist())
  for mode in pred:
   sums[name][mode]['relative_to_direct']=np.median(tm[mode]/tm['direct'],axis=0).tolist()
   if mode=='direct':continue
   diff=(pred['direct'][list(steps)]==y).astype('i2')-(pred[mode][list(steps)]==y).astype('i2')
   delta=np.bincount(owner,weights=diff.mean(0));counts=np.bincount(owner)
   idx=np.random.default_rng(4302).integers(len(counts),size=(10000,len(counts)))
   ci=np.quantile(delta[idx].sum(1)/counts[idx].sum(1),[.025,.975])
   sums[name][mode]['direct_minus']=[float(diff.mean()),*ci.tolist()]
 return sums
if __name__=='__main__':
 strict='--strict'in sys.argv;prefix='purged' if strict else 'events'
 rows,pred=run(strict);summary=summarize(rows,pred)
 info=dict(strict=strict,python=platform.python_version(),machine=platform.machine(),numpy=np.__version__,scipy=scipy.__version__,moments_per_gate=T,moments_bytes=8*T,summary=summary,events=rows)
 (D/(prefix+'.json')).write_text(json.dumps(info,indent=None,separators=(',',':')))
 np.savez_compressed(D/(prefix+'.npz'),**pred)
 print(summary['all'])
