"""Class-subspace residual from moments. Single triangular array per digit."""
import numpy as np
from waveform import need

def surfaces(x,y,reg=.05,center=1.,pooled=.0,adjust=0.):
    width=x.shape[1]
    eye=np.eye(width)
    cols=np.triu_indices(width)
    A=[x[y==d]for d in range(10)]
    sums=[v.sum(0)for v in A]
    mu=[center*u/len(v)for v,u in zip(A,sums)]
    gram=[(v.T@v-np.outer(m,u)-np.outer(u,m)+len(v)*np.outer(m,m))/len(v)
          for v,u,m in zip(A,sums,mu)]
    avg=np.mean(gram,0)
    terms=[]
    for m,g in zip(mu,gram):
        matrix=eye+((1-pooled)*g+pooled*avg)/reg
        W=np.linalg.solve(matrix,eye)
        sign,logdet=np.linalg.slogdet(matrix)
        need(sign==1)
        quad=eye-(W+W.T)/2
        pair=quad[cols]*np.where(cols[0]==cols[1],1.,2.)
        terms.append(np.r_[-m@W@m-adjust*reg*logdet,2*W@m,pair])
    return np.stack(terms,axis=1)


def predict(x,w):
    i,j=np.triu_indices(x.shape[1])
    out=[]
    for k in range(0,len(x),48):
        p=x[k:k+48]
        t=np.column_stack((np.ones(len(p)),p,p[:,i]*p[:,j]))
        out.append(np.einsum('ik,kj->ij',t,w,optimize=False))
    return np.concatenate(out)


def quantize(w):
    hi=np.rint(w*8192)
    need(np.isfinite(w).all() and abs(hi).max()<32768)
    return hi.astype('<i2')
