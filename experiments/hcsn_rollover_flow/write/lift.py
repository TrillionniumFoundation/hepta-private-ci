"""A graded continuous initializer with certified code-to-basin conversion."""
import csv
from pathlib import Path
import sys

import numpy as np

from solve.quant import Q, decode
from solve.openloop import sequences

HERE=Path(__file__).resolve().parent


def phi(x):
    r=np.hypot(x,1.)
    # Avoid cancellation at large negative pairwise gaps.
    return np.where(x<0, .5/(r*(r+np.abs(x))), .5*(1+x/r))


def initialize(y, *, graded=True, jacobian=False):
    """Normalized pre-quantization score coordinates. No argmax on this path."""
    y=np.asarray(y, dtype=np.result_type(np.asarray(y).dtype,np.float64))
    n,c=y.shape
    if not (2<=c<=10 and np.all(abs(y)<=8)):
        raise ValueError("expected two to ten scores in [-8,8]")
    # q=Q*y; at integral q break equalities towards the first column.
    # Differences at unequal scores have magnitude >= 8(C+1).
    idx=np.arange(c)
    scale=16*c*Q
    delta=scale*(y[:,:,None]-y[:,None,:])+8*(idx[None,:]-idx[:,None])
    p=phi(delta)
    p[:,idx,idx]=1
    a=np.prod(p,axis=2)
    v=y-y.mean(1,keepdims=True)
    alpha,beta=(.056,.004) if graded else (.06,0.)
    j=alpha*a+beta*phi(v)
    if not jacobian:
        return j
    # Off-diagonal entries are negatives of the partials of one factor.
    # Prefix/suffix products avoid a division by a small factor.
    ones=np.ones((n,c,1))
    pre=np.cumprod(np.concatenate((ones,p[:,:,:-1]),axis=-1),axis=2)
    post=np.cumprod(np.concatenate((p[:,:,1:],ones),axis=-1)[:,:,::-1],axis=2)[:,:,::-1]
    mat=-.5*alpha*scale*pre*post/np.hypot(1.,delta)**3
    mat-=.5*beta/(c*np.hypot(1.,v[:,:,None])**3)
    mat[:,idx,idx]=0
    mat[:,idx,idx]=-mat.sum(2)
    return j,mat


def verify():
    from fractions import Fraction as F
    # Distinct index codes differ by >= 8; even after read perturbation use 4.
    assert (2*F(985,1000)-1)**2<F(16,17)
    assert F(56,1000)*F(985,1000)**9+F(4,1000)*F(499,1000)>F(5087,100000)
    assert F(56,1000)*F(15,1000)+F(4,1000)<F(18,1000)
    rng=np.random.default_rng(1024)
    maximum=0.
    for c in (2,4,6,10):
        for scale in (1/Q,1.):
            y=rng.normal(size=(50,c))*scale
            vec=rng.normal(size=(50,c))
            step=scale*1.e-6
            a,m=initialize(y,jacobian=True)
            y=y.astype(np.longdouble)
            vec=vec.astype(np.longdouble)
            diff=(initialize(y+step*vec)-initialize(y-step*vec))/(2*step)
            analytic=np.einsum("nij,nj->ni",m,vec)
            maximum=max(maximum,float(np.max(abs(diff-analytic)/(1+abs(analytic)))))
            wave=np.ptp(analytic,axis=1)
            assert np.all(wave >= .002/257**1.5*np.ptp(vec,axis=1))
        rows=np.zeros((c,c))
        rows[np.diag_indices(c)]=1/Q
        test=np.r_[rows,rows-8,np.full((1,c),8.)]
        j=initialize(test)
        assert (j.max(1)>.05).all() and (np.sort(j,axis=1)[:,-2]<.018).all()
        np.testing.assert_array_equal(test.argmax(1),j.argmax(1))
    assert maximum<1.e-5, maximum
    return maximum


def study(root):
    report=[]
    for task in ("av","har","digits"):
        seed,labels,ref,mean,h,ratio,sigma,v,_,_=sequences(root,task,HERE.parent/"solve")
        for power in range(13,20):
            s,_=decode(h,2**power,ratio,v,sigma,mean,'q24')
            q=np.rint(s/sigma*Q)
            c=q.shape[1]
            y=q/Q
            np.testing.assert_array_equal(y.argmax(1),ref.argmax(1))
            j,m=initialize(y,jacobian=True)
            _,plain=initialize(y,graded=False,jacobian=True)
            win=np.eye(c,dtype=bool)[ref.argmax(1)]
            assert j[win].min()>.05 and j[win].max()<=.06 and j[~win].max()<.018
            for mm in (m,plain):
                assert np.isfinite(mm).all()
            report.append(dict(task=task,seed=seed,L=2**power,n=len(y),cells=j.size,
                               correct=int((j.argmax(1)==labels.argmax(1)).sum()),
                               min_gap_codes=int(np.min(-np.diff(np.sort(q,axis=1)[:,-1:-3:-1],axis=1))),
                               high_min=j[win].min(),low_max=j[~win].max(),
                               graded_min=m.diagonal(axis1=1,axis2=2).min(),
                               graded_median=np.median(m.diagonal(axis1=1,axis2=2)),
                               plain_median=np.median(plain.diagonal(axis1=1,axis2=2))))
    return report


if __name__=="__main__":
    print("max scaled directional error",verify(),file=sys.stderr)
    if len(sys.argv)>1:
        result=study(sys.argv[1])
        w=csv.DictWriter(sys.stdout,fieldnames=result[0],lineterminator="\n")
        w.writeheader()
        w.writerows(result)
    else:
        with (HERE/"results.csv").open() as f:
            rows=list(csv.DictReader(f))
        assert len(rows)==21 and sum(int(r["n"]) for r in rows)==26929
        for r in rows:
            assert float(r["high_min"])>.05 and float(r["low_max"])<.018
            assert float(r["graded_min"])>0 and int(r["min_gap_codes"])>0
