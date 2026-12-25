"""Bound and fit a nonnegative, bias-neutral convex logit stack with a constant option."""
from pathlib import Path
import hashlib,json,sys,io,os
os.environ.update(OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1')
import numpy as np
cfg=json.load(sys.stdin);root=Path(cfg['workspace']);buf=(root/'private.npz').read_bytes()
assert __debug__ and hashlib.sha256(buf).hexdigest()==cfg['settled']
a=np.load(io.BytesIO(buf));p=a['part'];d=a['day'];y=a['y'][:,0];k=y>=0
b=(p=='B')&k;c=(p=='C')&k;f=(p=='F')&k;later=f&(d>max(d[c]))
lp=np.log((np.bincount(y[b],minlength=7)+.5)/(b.sum()+3.5))
q=[];tags=['histogram'];seen=set()
for i,file in enumerate(['experiments','refine','timing']):
 data=np.load(root/(file+'.npz'))
 for w,z,arm in zip(data['weights'],data['z'],data['names'],strict=True):
  key=hashlib.sha256(w.tobytes()).hexdigest()
  if key in seen:continue
  seen.add(key);tags.append(str(i)+'_'+arm)
  Z=z.astype(float);Z-=Z.mean(1,keepdims=True);Z-=Z[b].mean(0)
  q.append(Z)
assert len(q)==83
Z=np.stack([np.zeros_like(q[0])]+q,axis=2);m=len(tags)
clean=np.array([i for i,arm in enumerate(tags)if not any(bad in arm for bad in ['reverse','random','perm','shuffle','_pre_','_post_'])])
def evalq(X,Y,w,prob,l=None):
 z=lp+X@w
 m=np.logaddexp.reduce(z,axis=1);v=np.exp(z-m[:,None])
 loss=prob@(m-z[np.arange(len(Y)),Y]);r=prob[:,None]*(v-np.eye(7)[Y])
 grad=X.reshape(-1,len(w)).T@r.flatten()
 return loss,grad,v
def prob(mask,equal):
 if not equal:return np.full(mask.sum(),1./mask.sum())
 _,ix,cnt=np.unique(d[mask],return_inverse=True,return_counts=True)
 return 1./(len(cnt)*cnt[ix])
def fit(mask,ids,equal):
 X=np.ascontiguousarray(Z[mask][:,:,ids]);Y=y[mask];r=prob(mask,equal)
 w=np.zeros(len(ids));w[0]=1.
 for step in range(800):
  loss,g,v=evalq(X,Y,w,r)
  j=g.argmin();i=np.argmax(np.where(w>1e-16,g,-np.inf))
  gap=float(w@g-g[j])
  if gap<1.e-10:break
  assert i!=j
  dx=X[:,:,j]-X[:,:,i];z=lp+X@w
  target=r@dx[np.arange(len(Y)),Y];lo=0.;hi=w[i]
  for _ in range(40):
   a=.5*(lo+hi);sc=z+a*dx;pr=np.exp(sc-np.logaddexp.reduce(sc,axis=1)[:,None])
   if r@np.sum(pr*dx,1)<target:lo=a
   else:hi=a
  if hi>w[i]*(1-1e-10):hi=w[i]
  w[j]+=hi;w[i]-=hi
 value,g,_=evalq(X,Y,w,r);gap=float(w@g-g.min())
 full=np.zeros(m);full[ids]=w
 assert abs(full.sum()-1)<1.e-10 and min(full)>=-1e-15
 return full,dict(steps=step+1,min_value=float(value),gap=gap,lower=float(value-gap),support=int((full>1.e-6).sum()),largest=tags[full.argmax()])
out={};flat=np.eye(m)[0]
for equal in (False,True):
 out[str(equal)]={}
 w,diag=fit(c,clean,equal)
 for name,sel in [('C',c),('F',f),('later',later)]:
  X=Z[sel];Y=y[sel];r=prob(sel,equal)
  ac,_,pr=evalq(X,Y,w,r);base,g0,p0=evalq(X,Y,flat,r)
  oracle,info=fit(sel,np.arange(m),equal)
  delta=np.log(p0/pr)[np.arange(len(Y)),Y]
  unique_days=np.unique(d[sel]);A=(unique_days[:,None]==d[sel]).astype(float);values=(A@delta)/A.sum(1)
  B=np.random.default_rng(121735).multinomial(len(unique_days),np.full(len(unique_days),1/len(unique_days)),20000)
  boot=B@values/len(unique_days) if equal else (B@(A@delta))/(B@A.sum(1))
  out[str(equal)][name]=dict(fit=diag,histogram=float(base),selected=float(ac),best_direction=float(g0.min()),oracle=info,
    selected_hits=int(sum(pr.argmax(1)==Y)),constant_hits=int(sum(p0.argmax(1)==Y)),
    delta_ci=np.quantile(boot,[.025,.975]).tolist(),days_better=int(sum(values<0)))
print(json.dumps(out))
