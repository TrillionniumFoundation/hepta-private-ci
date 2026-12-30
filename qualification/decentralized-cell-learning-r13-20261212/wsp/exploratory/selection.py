from pilot import *
a,b=np.triu_indices(61,1)
def dictionary(X,Y,mode,num):
 idx=Y.argmax(1)
 Z=np.empty((len(a),27))
 for j in range(27):
  m=X[idx==j]
  Z[:,j]=(m.T@m)[a,b]
 n=Z.sum(1)[:,None];mu=Y.mean(0)
 if mode=='basic':
  strength=(((Z+1)/(n+27)-mu)**2*Z).sum(1)
 if mode=='gini':
  strength=((Z-mu*n)**2/(4+n)).sum(1)
 if mode=='lift':
  strength=(((Z+1)/(n+27)-mu)**2*Z).sum(1)
  m=X.sum(0)
  strength*=np.sqrt((m[a]+m[b]-2*n[:,0])/(m[a]+m[b]+1))
 return np.argsort(-strength,kind='stable')[:num]
def feature(x,ids):
 return np.ascontiguousarray(np.column_stack([x,np.ones(len(x)),x[:,a[ids]]*x[:,b[ids]]]))
def train(mode='basic',num=128,l=4.,g=[47]):
 t=time.process_time();out=np.zeros_like(Y);G=X[:,g]@(1<<np.arange(len(g)))
 for s,k,tr,te in rows():
  for i in np.unique(G):
   h=tr[G[tr]==i];n=te[G[te]==i];fs=dictionary(X[h],Y[h],mode,num)
   u=feature(X[h],fs)
   A=u.T@u;A.flat[::len(A)+1]+=l
   W=solve(A,u.T@Y[h],assume_a='pos',check_finite=False)
   out[n]=feature(X[n],fs)@W
 p=out.argmax(1)
 print(mode,num,l,g,'%.3f'%(time.process_time()-t),np.sum(p==y),np.sum((p!=0)&(y==0)),np.sum((p==y)&(y>0)),flush=True)
if __name__=='__main__':
 for m in ('basic','lift','gini'):
  for n in (96,192,256):
   for g in ([47],[0,47]):
    train(m,n,4,g)
