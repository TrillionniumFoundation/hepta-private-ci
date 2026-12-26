"""Bounded last-row EDIT. Includes a hindsight bound unavailable for model selection."""
from alter import Path, Protocol, np, norm, sys, json, S
from scipy.linalg import eigh

def solve_ball(M,b,r):
    e,U=eigh(M,driver='evd')
    if e.min()<-1.e-10*e.max():raise ArithmeticError('curvature')
    e=e.clip(min=0.)
    q=U.T@b
    def coef(lam):
        return q/(e+lam)
    lo,hi=0.,float(norm(q)/r)
    if e.min()>0 and norm(coef(0))<=r:
        hi=0.
    else:
        for _ in range(90):
            mid=(lo+hi)/2
            if norm(coef(mid))>r:lo=mid
            else:hi=mid
    x=U@coef(hi)
    assert norm(x)<=r+1e-12
    assert norm(M@x-b+hi*x)<=1.e-9*max(1.,norm(b))
    return x,hi

def study(path):
    p=Protocol(path,False)
    a=p.a
    l=p.layers[0]
    D=l.D[0]
    r=float(a.r3)
    assert np.hypot(np.hypot(norm(a.L-a.P),r),p.act)<a.r1
    raw=(r+norm(D))/abs(a.B3)
    assert raw<1 and l.A.size<=1024
    H=a.Hcur-a.Hcur.mean(1,keepdims=True)
    # Use centered teacher differences relative to each task, as in scoring.
    def data(where):
        xx=[H[where&(p.flag==b)].reshape(-1,768) for b in (False,True)]
        G,N=[(X.T@X)/(2*norm(X@D)**2) for X in xx]
        return N,G
    report={}
    N,G,mu=l.C
    for name in ('published_moments','centered','balanced'):
        fits={}
        for s in S:
            if name=='published_moments':
                N0,G0,mu0=N,G,mu
            elif name=='centered':
                new,guard=[H[p.fit&(p.flag==b)].reshape(-1,768) for b in (True,False)]
                N0=new.T@new/len(new)
                G0=guard.T@guard/len(guard)
                mu0=1.e-3*np.trace(G0)/768
            else:
                N0,G0=data(p.fit)
                mu0=1.e-3*np.trace(G0)/768
            M=N0+s*G0+mu0*np.eye(768)
            b=N0@D
            # Small absolute inward slack to absorb binary32 round-to-nearest.
            x,lam=solve_ball(M,b,r-1.e-9)
            A3=(x+a.p)[None]/a.B3
            z,info=p.preview({3:A3})
            assert info['budget']
            fits[str(s)]=dict(s=s,hash=info['hash'],r3=info['r3'],raw=info['raw'],
                words=info['changed'],lam=lam,mu=mu0,fit=p.error(z,p.fit),dev=p.error(z,p.dev))
        pick=min(fits,key=lambda k:(fits[k]['dev'][-1],float(k)))
        # Recompute choices with an independent fixed-lambda dense solve, float64
        # tolerances only. Use the first exact emission for scoring.
        report[name]=dict(arm=fits,choice=pick)
    # Reconstruct nominated weights using original deterministic solver and confirm hash.
    for key,trial in report.items():
        if key=='published_moments':N0,G0=N,G
        elif key=='centered':N0,G0=new.T@new/len(new),guard.T@guard/len(guard)
        else:N0,G0=data(p.fit)
        for s in S:
            row=trial['arm'][str(s)]
            M=N0+s*G0+row['mu']*np.eye(768)
            b=N0@D
            x,lam=solve_ball(M,b,r-1e-9)
            ref=np.linalg.solve(M+lam*np.eye(768),b)
            assert norm(x-ref)<1e-9
            z,info=p.preview({3:(x+a.p)[None]/a.B3})
            assert info['hash']==row['hash'] and info['budget']
            row.update(p.evaluate(z))
    # Hindsight: best possible source matching over ANY real last row.
    N1,G1=data(p.test)
    M=N1+G1
    b=N1@D
    x,lam=solve_ball(M,b,r)
    assert lam>0.
    U=lambda u: float(u@(G1@u)+(u-D)@(N1@(u-D)))
    lower=U(x)+lam*(x@x-r*r)-norm(M@x-b+lam*x)**2/lam
    assert abs(lower-U(x))<1.e-8
    w=x*(1.-1.e-9/r)
    z,info=p.preview({3:(w+a.p)[None]/a.B3})
    assert info['budget']
    ev=p.evaluate(z)
    assert abs(lower-ev['test'][-1])<1e-6
    report['oracle']=dict(only_for_hindsight=True,lower=float(lower),lambda_optimal=lam,
             readback=ev,hash=info['hash'],radius=info['r3'],raw=info['raw'])
    report['raw_bound']=raw
    report['restored']=p.undone
    return report
if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    print(json.dumps(study(Path(sys.argv[1])),indent=1,allow_nan=False))
