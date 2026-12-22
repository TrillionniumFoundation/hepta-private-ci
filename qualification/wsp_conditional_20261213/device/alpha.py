"""Enumerate one-dimensional readout-policy cells. Frozen weights, one scalar for the full panel."""
from pathlib import Path
import io,json,hashlib,sys,os
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
import numpy as np
cfg=json.load(sys.stdin);root=Path(cfg['workspace']);buf=(root/'private.npz').read_bytes()
assert __debug__ and hashlib.sha256(buf).hexdigest()==cfg['settled']
a=np.load(io.BytesIO(buf));idx=a['ix'];p=a['part'];d=a['day'];pay=a['pay'];raw=a['raw'].astype(float)
beta=np.array([.014353127778658879,.15211857960919384,.22548745152495278,.25316896161095026,.14768071338654457,.1212334209066301,.04620669842602081])
alpha=.0397510467570488
M=np.array([-13,-6,-2,0,2,6,13]);G=15/16
V=G*np.array([[0,.013350944279869194,.014747962023200866],[0,.00991943882109121,.010485844488565524],[0,.005577979462883188,.005577979462883188],[0,0,0]])
c=2.e4*(raw[:,-1,2]-raw[:,-1,1])/(raw[:,-1,2]+raw[:,-1,1])
A=np.stack([np.clip(side*M-c[:,None,None]-.1+V[idx%4,:2,None],-4,4)-V[idx%4,1:,None] for side in [1,-1]],2)
lin=A.reshape(-1,2,7)
def prob():
 seen=set()
 for k,f in enumerate(['experiments','refine','timing']):
  with np.load(root/(f+'.npz'))as bank:
   for w,z,arm in zip(bank['weights'],bank['z'],bank['names'],strict=True):
    digest=hashlib.sha256(w.tobytes()).digest()
    if digest in seen:continue
    seen.add(digest);v=z.astype(float);v=np.exp(v-v.max(-1,keepdims=True))
    yield str(k)+'_'+str(arm),v/v.sum(-1,keepdims=True)
def cuts(b,g):
 # Keep pairwise roots in [0,1] only when they are on the upper envelope of three lines.
 z,t=b.T;r,s=g.T;allcuts=[]
 for a1,d1,a2,d2 in [(z,r,t,s),(t,s,z,r),(z-t,r-s,-z,-r)]:
  q=np.divide(-a1,d1,out=np.full_like(a1,-2.),where=d1!=0)
  allcuts.append(q[(q>0)&(q<1)&(a2+q*d2<=1.e-12)])
 q=np.unique(np.r_[0.,np.concatenate(allcuts),1.])
 return np.sort(np.r_[q,(q[:-1]+q[1:])*.5]),float(np.diff(q).min())
def replay(q,b,g):
 C=b[:,0]+q[:,None]*g[:,0];P=b[:,1]+q[:,None]*g[:,1]
 # Numerical tie convention. Wait, then positive, then negative.
 eps=2.e-13
 acts=np.where(np.maximum(C,P)<=eps,0,np.where(C>=P-eps,1,-1)).astype(np.int8).reshape(len(q),-1,2)
 policy=np.zeros((len(q),1248,2),np.int8);policy[:,idx]=acts
 left=np.full((len(q),312),2,'i1');path=np.zeros((len(q),1248),'i1')
 for k in range(4):
  path[:,k::4]=np.where(left>0,np.where(left==2,policy[:,k::4,1],policy[:,k::4,0]),0)
  left-=abs(path[:,k::4])
 return path[:,idx]
def unique(paths):return np.unique(paths.copy(order='C').view(np.dtype((np.void,paths.shape[1]))).ravel(),return_index=True,return_inverse=True)[1:]
def stats(path,part):
 idx2=idx[p==part];day=d[p==part];cash=pay[p==part]
 tr=path[:,p==part];ind,inv=unique(tr);tr=tr[ind]
 miss=((tr!=0)&~np.isfinite(cash).all((1,2))[None]).sum(1)
 result=np.column_stack([(tr==1).sum(1),(tr==-1).sum(1),miss,np.full((len(tr),2),-1.e7)])
 ok=miss==0
 if ok.any():
  aa=tr[ok];u=np.zeros((len(aa),1248,3))
  u[:,idx2]=np.where(aa[:,:,None]==0,0.,aa[:,:,None]*cash[None,:,:,0]-cash[None,:,:,1]-.50)
  hours,first=np.unique(idx2//4,return_index=True);day=day[first]
  h=u.reshape(len(aa),312,4,3)[:,hours]
  def worst(v):
   by=np.stack([v[:,day==x].sum(1)for x in np.unique(day)],1)
   return (by.sum(1)-np.sort(by.clip(min=0),axis=1)[:,-2:].sum(1)).min(1)
  util=0.
  for k in range(3,-1,-1):util=np.clip(h[:,:,k]+G*util,-4,4)
  result[ok,3]=worst(h.sum(2));result[ok,4]=worst(util)
 return result[inv.ravel()],len(ind)
def evaluate(n,P,prior,cs):
 b=lin@prior;g=np.einsum('irak,ik->ira',A,P).reshape(-1,2)-b
 q,spacing=cuts(b[cs],g[cs])
 paths=np.vstack([replay(qq,b,g) for qq in np.array_split(q,(len(q)+159)//160)])
 return q,paths,spacing
def describe(t):
 c,u,m,a,b=t;return [int(c),int(u),int(m),None if m else float(a),None if m else float(b)]
out={}
for method,prior in [('original',beta/(1-alpha)),('symmetric',(beta+beta[::-1])/(2*(1-alpha)))]:
 detail=[];masks={};best={}
 for n,P in prob():
  info=dict(name=n)
  for key,sel in [('C',p=='C'),('BC',p!='F'),('F',p=='F')]:
   q,paths,spacing=evaluate(n,P,prior,np.repeat(sel,2))
   a,distinct=stats(paths,key[-1])
   score=a[:,3:].min(1)
   if key=='BC':score=np.minimum(score,stats(paths,'B')[0][:,3:].min(1))
   valid=score>1.e-9;two=valid&(a[:,0]>0)&(a[:,1]>0)
   jj=np.flatnonzero(valid)
   k=np.argmax(score)
   block=dict(tested=len(q),distinct=distinct,spacing=spacing,complete=int((a[:,2]==0).sum()),passing=len(jj),two=int(two.sum()),best=float(score[k]),alpha=float(q[k]),actions=describe(a[k]))
   if key!='F':
    fa,_=stats(paths[[k]],'F');block['F']=describe(fa[0])
   info[key]=block
   if key not in best or score[k]>best[key]['best']:best[key]=dict(name=n,**block)
  detail.append(info)
  if len(detail)%20==0:print(method,len(detail),flush=True)
 assert len(detail)==83
 out[method]=dict(best=best,rows=detail)
folder=root/'alpha_summary.json'
encoded=json.dumps(out,allow_nan=False,separators=(',',':')).encode()
if not folder.exists():
 with folder.open('xb')as f:f.write(encoded)
assert folder.read_bytes()==encoded
for m,v in out.items(): print('RESULT',m,json.dumps(v['best']),{k:[sum(r[k][j]for r in v['rows'])for j in ['tested','passing','two']] for k in ('B'+'C','C','F')})
