"""Re-fit independent speaker projections, invert monetary ODE solutions by bisection."""
from pathlib import Path
import os
os.sched_setaffinity(0,{0})
import json,sys,itertools,hashlib
import numpy as np,mpmath as mp
from scipy.spatial.distance import pdist,cdist
from hidden_solve.audio.run import data
from ..check import read,sha,oracle

here=Path(__file__).resolve().parent

def field_check(o):
    mp.mp.dps=80
    upper=mp.mpf('-.004')
    lower=mp.mpf('-.016')
    alpha=mp.mpf('1.5')
    shift=mp.log(2)/alpha
    guard=mp.mpf('.04')
    x0=upper+guard
    high=o.cost(lower,'stationary')
    low=o.cost(upper,'stationary')
    norm=o.value(upper,x0)-o.value(lower,x0)
    out=[]
    for d in ['.00001','.01','.07','.2','.5','1','4','24']:
        x=x0+mp.mpf(d)
        def P(g,beta):
            if beta==alpha:return (1+alpha*g)*mp.exp(-alpha*g)
            return (beta*mp.exp(-alpha*g)-alpha*mp.exp(-beta*g))/(beta-alpha)
        def residual(c,beta):
            q=(high-o.cost(c,'stationary'))/(high-low)
            # The two full physical values are evaluated independently below.
            z=(o.derivative(c)*mp.exp(alpha*(c-x))-o.derivative(lower)*mp.exp(alpha*(lower-x)))/(alpha*norm)
            p=P(x-c,beta)
            u=P(x+shift-c,beta)
            r=((2*u-p)/mp.log(2) if beta==alpha else (mp.mpf(12)/7*u-mp.mpf(3)/28*p))*mp.exp(alpha*guard)
            return q+z/2-3*r/2
        l,h=lower,upper
        for _ in range(160):
            m=(l+h)/2
            if residual(m,6)>0:h=m
            else:l=m
        c=(l+h)/2
        money=o.b*mp.exp(c)
        state=(o.value(c,x)-o.value(lower,x))/norm
        rec=(high-o.cost(c,'stationary'))/(high-low)
        L=(o.value(c,x0)-o.value(lower,x0))/norm
        k=rec/(mp.mpf('1.5')*mp.exp(alpha*(c-upper))-L/2)
        test=dict(offset=d,threshold=float(c),boundary=float(money),
                  distinct=float(abs(residual(c,6))),merged=float(abs(residual(c,alpha))),
                  full_A_difference=float(abs(state-L*mp.exp(-alpha*(x-x0)))),
                  gaussian_error=float(abs(k-mp.exp(-alpha*(x-x0)))))
        assert max(test[k] for k in ['distinct','merged','full_A_difference','gaussian_error'])<1.e-40
        out.append(test)
    return out

def audit(path):
    source=read(here/'SOURCE_MANIFEST.json')
    r=read(here/'RESULT.json')
    assert sha(here/'SOURCE_MANIFEST.json')==r['manifest']
    for filename,h in source['files'].items():assert sha(here.parent.parent/filename)==h
    raw,y,g=data(path,source)
    o=oracle()
    out=dict(sha256=sha(here/'RESULT.json'),script=sha(Path(__file__)),field=field_check(o),studies={})
    print('independent scalar tests complete',flush=True)
    b=float(o.b)
    en,ep,f0,K0=map(float,(o.negative,o.positive,o.f_minus/o.r,o.s*o.reset_equity))
    a=1.5
    reset=float(o.a)
    s=float(o.s)
    lo=-.016
    hi=-.004
    def shape(c):
        z=b*np.exp(c)
        zn=en*np.exp(-a*c)
        zp=ep*np.exp(2*c)
        derivative=z-a*zn+2*zp
        val=z+zn+zp+f0
        return K0-val-derivative*(1.-s*np.exp(a*(c-reset)))/a,derivative*np.exp(a*c)/a
    high,zlo=shape(lo)
    low,zhi=shape(hi)
    def invert(k):
        left=np.full_like(k,lo)
        right=np.full_like(k,hi)
        for _ in range(46):
            v=(left+right)*.5
            cost,z=shape(v)
            residual=(high-cost)/(high-low)+(.5*(z-zlo)/(zhi-zlo)-1.5*np.exp(a*(v-hi)))*k
            left=np.where(residual<0,v,left)
            right=np.where(residual>0,v,right)
            eq=residual==0
            left[eq]=right[eq]=v[eq]
        return b*np.exp((left+right)*.5)
    def decode(B):
        c=np.log(B/b)
        cost,z=shape(c)
        return (high-cost)/(high-low)/(1.5*np.exp(a*(c-hi))-.5*(z-zlo)/(zhi-zlo))
    import hidden_solve.audit as reference
    _,phys=reference.setup()
    for rep,arr in [('flat',raw),('centered',raw-raw.mean(1,keepdims=True))]:
        Z=arr.reshape(960,96)
        for model in ('fisher','discriminant'):
            tag=rep+'_'+model
            expected=r['studies'][tag]['models']
            checks={name:hashlib.sha256() for name in ('teacher','pair_affine','pair_double','pair_center32','pair_raw32')}
            err=0.
            for j,idx in enumerate(itertools.combinations(range(8),4)):
                fit=np.isin(g,idx)
                Q=(Z-Z[fit].mean(0))/Z[fit].std(0)
                X=Q[fit]
                labels=y[fit]
                Y=np.where(labels[:,None]==np.arange(10),*phys['targets'][::-1])
                def means(A):return np.vstack([A[labels==k].mean(0) for k in range(10)])
                centers=means(X)
                W=np.cov(X-centers[labels],rowvar=False,bias=True)
                S=np.linalg.cholesky(W+np.trace(W)*np.eye(96)/96.)
                M=np.linalg.solve(S,(centers-X.mean(0)).T)
                if model=='discriminant':M=np.linalg.svd(M,full_matrices=False)[0][:,:9]
                P=np.linalg.solve(S.T,M)
                h=Q@P
                h=h/np.sqrt((h*h).sum(1))[:,None]
                C=means(h[fit])
                C=C/np.sqrt((C*C).sum(1))[:,None]
                gamma=1/np.median(pdist(h[fit],'sqeuclidean'))
                K=np.exp(-gamma*(1.-h@C.T))
                G=np.exp(-gamma*(1.-C@C.T))
                R=np.linalg.cholesky(G)
                F=np.linalg.solve(R,K[fit].T).T
                B=np.linalg.solve(R.T,np.linalg.solve(F.T@F+.48*np.eye(10),F.T@Y))
                money=invert(K)
                old=b*np.exp(lo)
                err=max(err,float(abs(decode(money)-K).max()))
                signal=(money-money[fit].mean(0))/money[fit].std(0)
                T=np.column_stack((signal,np.ones(len(signal))))
                U=np.linalg.solve(T[fit].T@T[fit]+.48*np.eye(11),T[fit].T@Y)
                cast=lambda v:v.astype('f4').astype(float)
                scores={'teacher':K[~fit]@B,'pair_double':decode(money[~fit])@B,'pair_affine':T[~fit]@U,
                        'pair_raw32':decode(cast(money[~fit]))@B,
                        'pair_center32':decode(old+cast(money[~fit]-old))@B}
                for name,S in scores.items():
                    winner=S.argmax(1)
                    checks[name].update(winner.astype('u1').tobytes())
                    assert (winner==y[~fit]).sum()==expected[name]['counts'][j]
            result=dict(max_decode_error=err,hashes={key:v.hexdigest()==expected[key]['winner_hash'] for key,v in checks.items()})
            print(tag,result,flush=True)
            out['studies'][tag]=result
    return out

if __name__=='__main__':
    report=audit(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as f:json.dump(report,f,indent=2)

