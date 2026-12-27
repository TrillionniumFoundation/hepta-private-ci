"""Three estimators for the same distributed regularized nonlinear score objective."""
import csv
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from scipy.linalg import hadamard
from entropy.study import features
from flow.paired import load
from implicit.cell import R0, step, vjp
from distributed.fit import N, LAMBDA, ALPHA

ROOT=Path(__file__).resolve().parent
TAU=.000259432
REPS=11


def gains():
    # First reverse the two actual rested cells through 120 steps.
    s,h=np.zeros(2),np.full(2,R0)
    history=[]
    for i in range(120):
        u=np.array([0.,-.5]) if not i else np.zeros(2)
        s1,h1=step(s,h,u,.45,1.)
        history.append((s,h,u,.45,1.,s1,h1))
        s,h=s1,h1
    a=.04235048770716011
    l,p=1/-.362498667478041,1/.001970726794512018
    x,y=s,s-a
    t=x**4+y**4
    grad=(y**4*l+x**4*p)/t+4*(x**3*y**4-x**4*y**3)/t**2*(-.5+p*y-l*x)
    slow=np.zeros(2)
    for row in history[::-1]:
        grad,slow,du,_,_=vjp(*row,grad,slow)
    assert np.max(abs(du-1))<1e-9
    # Column i enters just after station i. Share suffix adjoints across the batch.
    d=np.ones(N)
    for i in range(N-2,-1,-1):
        d[i]=d[i+1]*du[(i+1)%2]
    return d


def estimate(f,y,h,d,cov,method):
    a=f.T@f/len(f)
    b=f.T@y/len(f)
    if method=="direct":
        a.flat[::len(a)+1]+=LAMBDA
        return h.T@np.linalg.solve(a,b)
    if method=="adjoint_gn":
        normal=a@cov
        normal.flat[::len(normal)+1]+=LAMBDA
        return d[:,None]*(h.T@np.linalg.solve(normal,b))
    if method=="adjoint_line":
        direction=d[:,None]*(h.T@b)
        t=h@(d[:,None]*direction)
        p=np.sum(direction**2)
        step_size=p/(np.sum(t*(a@t))+LAMBDA*p)
        return step_size*direction
    raise ValueError(method)


def study(root):
    out=[]
    start=perf_counter()
    d=gains()
    shared_ms=1e3*(perf_counter()-start)
    for name in ("av","har","digits"):
        x,y,_,n,t=load(root,name,13)
        b=y[:n]
        methods=("direct","adjoint_gn","adjoint_line")
        samples={m:[] for m in methods}
        feature_ms=[]
        for j in range(-1,REPS):
            start=perf_counter()
            f=features(x[:n],n,name)
            if j>=0:
                feature_ms.append(1e3*(perf_counter()-start))
        h=hadamard(N,dtype=float)[:f.shape[1]]/32
        start=perf_counter()
        cov=(h*(d*d))@h.T
        cov_ms=1e3*(perf_counter()-start)
        fits={}
        for j in range(-2,REPS):
            for k in range(3):
                method=methods[(k+j)%3]
                start=perf_counter()
                fits[method]=estimate(f,b,h,d,cov,method)
                elapsed=1e3*(perf_counter()-start)
                if j>=0:
                    samples[method].append(elapsed)
        z=f@h
        full=features(x,n,name)
        np.testing.assert_allclose(f,full[:n],atol=1e-12)
        val=full[t:]@h
        for method,w in fits.items():
            norm=np.linalg.norm(w)
            assert norm<=1/np.sqrt(LAMBDA)
            r=z@w-b
            residual=np.linalg.norm(z.T@r/n+LAMBDA*w)
            upper=(TAU*norm)**2+(TAU*np.linalg.norm(r)/np.sqrt(n)+residual)**2/LAMBDA
            if method=="adjoint_gn":
                rr=z@(d[:,None]*w)-b
                assert np.linalg.norm(d[:,None]*(z.T@rr/n)+LAMBDA*w)<1e-10
            # Independent lower bound against the known feasible directly written network.
            v=fits["direct"]
            cand=max(0.,np.linalg.norm(r)/np.sqrt(n)-TAU*norm)**2+LAMBDA*norm**2
            best=(np.linalg.norm(z@v-b)/np.sqrt(n)+TAU*np.linalg.norm(v))**2+LAMBDA*np.linalg.norm(v)**2
            lower=max(0.,cand-best)
            assert 0<=lower<upper
            test=val@w
            bound=TAU*(abs(val)@abs(w))
            idx=test.argmax(1)
            row=np.arange(len(idx))
            runner=test+bound
            runner[row,idx]=-np.inf
            ok=(test-bound)[row,idx]>runner.max(1)
            right=idx==y[t:].argmax(1)
            total=np.asarray(samples[method])+feature_ms
            out.append(dict(task=name,method=method,columns=len(h),runs=REPS,shared_adjoint_ms=shared_ms,
                covariance_ms=cov_ms if method=="adjoint_gn" else 0.,fit_ms=np.median(samples[method]),
                feature_ms=np.median(feature_ms),combined_ms=np.median(total),
                suffix_deviation=float(np.max(abs(d-1))),linear_stationarity=residual,
                gap_lower=lower,gap_upper=upper,safe_correct=int((ok&right).sum()),
                possible_correct=int((ok&right).sum()+(~ok).sum()),test_rows=len(idx)))
    return out


def check(records):
    assert len(records)==9
    for r in records:
        assert int(r["runs"])==REPS and float(r["fit_ms"])>0.
        if r["method"]=="adjoint_line":
            assert float(r["gap_lower"])>.001
        else:
            assert float(r["gap_upper"])<.000068


if __name__=="__main__":
    assert __debug__
    file=ROOT/"compare.csv"
    if len(sys.argv)>1:
        rows=study(sys.argv[1])
        for r in rows:
            print(*(r[k] for k in ("task","method","fit_ms","combined_ms","gap_lower","gap_upper")))
        check(rows)
        if "--write" in sys.argv:
            with file.open("w") as f:
                writer=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
                writer.writeheader()
                writer.writerows(rows)
    with file.open() as f:
        saved=list(csv.DictReader(f))
    check(saved)
    if len(sys.argv)>1:
        for a,b in zip(rows,saved,strict=True):
            for k in ("task","method","safe_correct","possible_correct","test_rows"):
                assert str(a[k])==b[k]
            for k in ("gap_lower","gap_upper"):
                assert abs(a[k]-float(b[k]))<1e-10
