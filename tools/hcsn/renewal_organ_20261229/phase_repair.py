"""Follow-up after the resize counterexample. Receiver-only interval correction."""
import os
for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[name]='1'
from fractions import Fraction as F
from pathlib import Path
from functools import lru_cache
import sys,json
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import phase_packets as c
import phase_data as data
from phase_bounds import lift
from phase_core import check,digest
from phase_transfer import sha,encode,summarize,verify


@lru_cache(maxsize=1)
def interval():
    # Exact rational mismatch between the stored binary64 rows of A and
    # the real, unrounded time-integrated gain of the stored W.
    R=F.from_float(float(c.SCALE))
    W,wd=lift(c.W)
    A,ad=lift(c.A)
    M=np.zeros_like(A,dtype=object)
    for i in range(28):
        M[:,28*i:28*(i+1)]=W[i]*(3*R.numerator*63**(27-i)*64**i)
    denom=wd*64**27*512*R.denominator
    diff=M*ad-A*denom
    residual=F(int(np.max(np.abs(diff).sum(1))),denom*ad)
    check(np.max(np.abs(A))<=ad and np.max(np.abs(A).sum(1))<=30*ad,'A')
    check(np.max(np.abs(W).sum(2))<=2*wd,'W')
    geometric=(1-F(63,64)**28)*64
    bias=R*geometric*F(63,128*c.Q)
    bound=R*geometric*(F(1,2*c.Q)+F(1,64*(1<<38)))+residual+F(1,1<<33)
    radius=np.nextafter(float(bound),np.inf)
    check(F.from_float(float(radius))>=bound,'outward')
    return dict(bias=float(bias),radius=float(radius),exact_radius=str(bound),mismatch=float(residual))


def repair(packet,start=None):
    """No input pixels, labels, source identity, validation statistics or encoder side channel."""
    y=c.legacy(packet) if start is None else np.array(start,dtype=np.float64,copy=True)
    check(y.shape==(len(packet)//192,784) and np.all((y>=0)&(y<=1)),'prior')
    a=interval()
    radius=a['radius']
    r=(c.coeff(packet)+a['bias'])-y@c.A.T
    u=np.sign(r)*np.maximum(np.abs(r)-radius,0.)
    valid=np.max(np.abs(r),axis=1)<=32
    u[~valid]=0.
    v=u@c.A
    # Use the actual binary64 u in the inequality. Avoid claims from tiny positive roundoff.
    valid&=np.max(np.abs(v),axis=1)<=2
    g=2*(np.sum(r*u,axis=1)-radius*np.sum(np.abs(u),axis=1))-np.sum(v*v,axis=1)
    bound=np.where(valid,np.maximum(g-1e-6,0.)/784,0.)
    nz=bound>0
    y[nz]=c.clip(y[nz]+v[nz])
    return y,bound


def shared_basis():
    spans=[]
    for n in (8,16):
        eye=np.eye(n*n).reshape(n*n,n,n)
        for flag in (False,True):spans.append(data.expand(eye,flag).T)
    M=np.hstack(spans)
    U,s,_=np.linalg.svd(M,full_matrices=False)
    rank=int(np.sum(s>1e-10))
    U=U[:,:rank]
    P=U@U.T
    check(np.max(np.abs(P@M-M))<1e-12,'span')
    return P,dict(rank=rank,smallest_retained=float(s[rank-1]),largest_removed=float(s[rank]),
        residual=float(np.max(np.abs(P@M-M))),matrix=digest(P))


def test(x,P):
    packet=encode(x)
    old=c.legacy(packet)
    errors=np.mean((old-x)**2,axis=1)
    report={}
    identity=np.eye(784)
    for name,B in [('universal',identity),('mixed',P),('aligned',c.P16)]:
        initial=old if name=='universal' else c.clip(old@B)
        updated,lb=repair(packet,initial)
        actual=np.mean((x-initial)**2,axis=1)-np.mean((x-updated)**2,axis=1)
        check(np.min(actual-lb)>=-1e-13,'lower bound')
        # The interval is about x, a fact used here only in the independent scorer.
        q=interval()
        delta=np.abs((c.coeff(packet)+q['bias'])-x@c.A.T)
        check(delta.max()<=q['radius'],'measured encoding error')
        report[name]=dict(initial=summarize(x,initial,errors),corrected=summarize(x,updated,errors),
            commits=int((lb>0).sum()),conditional_gain_lower_mean=float(lb.mean()),
            smallest_margin=float((actual-lb).min()),max_code_error=float(delta.max()))
    # A pure linear consistency decoder can lose after the old activation.
    report['mixed_linear']=summarize(x,c.clip(c.coeff(packet)@c.readout(P)),errors)
    return report


def main():
    pin=verify()
    P,stats=shared_basis()
    result={}
    for label in ('hold','postal'):
        raw=data.uci('hold') if label=='hold' else data.postal()
        for flag in (False,True):
            result[label+('_bilinear' if flag else '')]=test(data.expand(raw,flag),P)
    rng=np.random.default_rng(92026011)
    result['out_of_span_synthetic']=test(rng.integers(0,2,(128,784)).astype(float),P)
    return dict(protocol=pin,posthoc=True,script=sha(Path(__file__).read_bytes()),results=result,
                mixed=stats,interval=interval(),service_actions=0)


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
