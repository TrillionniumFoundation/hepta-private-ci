"""Interval identification with a rounded teacher and a known error lattice."""
import numpy as np
S=1<<20
MAG=(41944,125829)

def bins(v):
    if v.dtype not in (np.dtype('float16'),np.dtype('float32')) or not np.isfinite(v).all():
        raise ValueError('expected finite FP16 or FP32 observations')
    below=np.nextafter(v,np.full_like(v,-np.inf)).astype(float)
    above=np.nextafter(v,np.full_like(v,np.inf)).astype(float)
    if not np.isfinite(below).all() or not np.isfinite(above).all():
        raise ValueError('unsupported endpoint')
    z=v.astype(float)
    return (below+z)/2,(above+z)/2

def intersect(x,lo,hi):
    # lo_i <= x_ij * delta <= hi_i simultaneously for a single changed column.
    if np.any(lo>hi):
        return
    zero=x==0.
    allowed=~(zero&((lo[:,None]>0)|(hi[:,None]<0))).any(0)
    aa=lo[:,None]/np.where(zero,1.,x)
    bb=hi[:,None]/np.where(zero,1.,x)
    low=np.maximum(-1,np.where(zero,-np.inf,np.minimum(aa,bb)).max(0))
    high=np.minimum(1,np.where(zero,np.inf,np.maximum(aa,bb)).min(0))
    for first,last in [MAG,(-MAG[1],-MAG[0])]:
        lowi=np.maximum(first,np.ceil(S*low))
        highi=np.minimum(last,np.floor(S*high))
        for j in np.flatnonzero(allowed&(lowi<=highi)):
            yield int(j),int(lowi[j]),int(highi[j])

def candidates(p,x,y,refinements=()):
    lower,upper=bins(y)
    w=p['w2']
    a=x@p['w1'].T+p['b1']
    h=np.tanh(a)
    z=h@w.T+p['b2']
    if y.shape!=z.shape or not np.isfinite(z).all():
        raise ValueError('invalid output')
    silent=np.array_equal(z.astype(y.dtype),y)
    for pos,high in refinements:
        if high.shape!=y[pos].shape or high.dtype!=np.dtype("float32"):
            raise ValueError("invalid extra probe")
        low_,high_=bins(high)
        lower[pos]=np.maximum(lower[pos],low_)
        upper[pos]=np.minimum(upper[pos],high_)
        if np.any(lower[pos]>upper[pos]):
            return z,[],0
        silent=silent and np.array_equal(z[pos].astype(high.dtype),high)
    if silent:
        return z,[],0
    pad=1.e-12
    lo=lower-z-pad
    hi=upper-z+pad
    result=[]
    changed=((lo>0)|(hi<0)).any(0)
    if changed.sum()==1:
        k=int(np.argmax(changed))
        for j,u,v in intersect(np.c_[h,np.ones(len(h))],lo[:,k],hi[:,k]):
            name,ix=('w2',(k,j)) if j<h.shape[1] else ('b2',(k,))
            result.append((name,ix,u,v))
    for k in range(w.shape[1]):
        col=w[:,k]
        if np.any((col==0)&changed) or not (col!=0).any():
            continue
        nz=col!=0
        left=lo[:,nz]/col[nz]
        right=hi[:,nz]/col[nz]
        dl=np.minimum(left,right).max(1)
        du=np.maximum(left,right).min(1)
        if np.any(dl>du):
            continue
        hl=h[:,k]+dl-pad
        hu=h[:,k]+du+pad
        if np.any(hl>=1) or np.any(hu<=-1):
            continue
        with np.errstate(divide='ignore'):
            al=np.arctanh(np.maximum(hl,-1))-a[:,k]-pad
            au=np.arctanh(np.minimum(hu,1))-a[:,k]+pad
        for j,u,v in intersect(np.c_[x,np.ones(len(x))],al,au):
            name,ix=('w1',(k,j)) if j<x.shape[1] else ('b1',(k,))
            result.append((name,ix,u,v))
    return z,result,sum(v-u+1 for _,_,u,v in result)

def solve(p,x,y,refinements=()):
    z,possible,n=candidates(p,x,y,refinements)
    if n!=1:
        return None,n
    key,i,u,_=possible[0]
    q={k:v.copy() for k,v in p.items()}
    q[key][i]+=u/S
    pred=np.tanh(x@q['w1'].T+q['b1'])@q['w2'].T+q['b2']
    if not np.array_equal(pred.astype(y.dtype),y) or any(
            not np.array_equal(pred[pos].astype(high.dtype),high) for pos,high in refinements):
        return None,n
    return (key,i,float(q[key][i])),n
