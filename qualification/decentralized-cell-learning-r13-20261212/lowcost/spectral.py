from pilot import *
def evaluate(groups,policy='base',limit=256):
 g=X[:,groups]@(1<<np.arange(len(groups)))
 regs=[.5,2,4,8,16,32,64];z=np.zeros((len(regs),len(y),27))
 for _,blocks,test in trials:
  tr=np.concatenate(blocks)
  for d in np.unique(g):
   r=tr[g[tr]==d];te=test[g[test]==d]
   if not len(r):continue
   x=X[r].astype(float);t=Y[r]
   C=np.zeros((P,27));C[:61]=x.T@t;C[61]=t.sum(0)
   for j in range(27):
    u=x[t[:,j]==1];C[62:,j]=(u.T@u)[A,B]
   n=C[62:].sum(1)[:,None]
   p=C[61]/len(r)
   if policy=='base':id=choose(C,limit)
   else:
    if policy=='gini':score=((C[62:]-p*n)**2/(n+4)).sum(1)
    if policy=='nn':score=(((C[62:]+1)/(n+27)-p)**2*C[62:]).sum(1)
    if policy=='adjust':
     H=x.T@x;H.flat[::62]+=4
     w=solve(H,x.T@t,assume_a='pos')
     res=t-x@w
     cor=np.empty((len(A),27))
     for j in range(27):
      cor[:,j]=(x.T@(x*res[:,j,None]))[A,B]
     score=(cor**2/(n+4)).sum(1)
    score[(np.isin(A,groups)|np.isin(B,groups))]=-1
    id=np.r_[np.arange(62),62+np.argsort(-score,kind='stable')[:limit]]
   Xr=feat(x,id);Xe=feat(X[te],id)
   H=Xr.T@Xr
   for j,l in enumerate(regs):
    h=H.copy();h.flat[::len(h)+1]+=l
    z[j,te]=Xe@solve(h,C[id],assume_a='pos',check_finite=False)
 m=np.array([measure(u) for u in z])
 best=np.unravel_index(m.argmax(),m.shape)
 print(groups,policy,limit,m[:,5].tolist(),regs[best[0]],int(best[1]),int(m.max()),flush=True)
for groups in [[47],[47,0]]:
 for policy in ['base','adjust','gini']:
  for k in (32,96,192,256,384):
   evaluate(groups,policy,k)
