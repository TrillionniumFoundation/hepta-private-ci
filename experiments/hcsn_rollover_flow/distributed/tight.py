"""Uniform rational optimality bound plus a separate numerical localization."""
from fractions import Fraction as Q
import json
from math import sqrt
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import hadamard

from entropy.study import features
from flow.paired import load
from graded import bound as B
from graded.rails import refine
from graded.refine import weight_bounds, decimal

N=1024
LAMBDA=Q("0.001")
C=(Q("4.403"),Q("8.270"))
FLOOR=Q("3e-11")
R=Q("4e-8")
ALPHA=Q("2.4e-10")
ROOT=Path(__file__).resolve().parent


def proof():
    B.t.certificate()
    B.t.smooth()
    checks=[]
    for i,c in enumerate(B.CENTER):
        x,r,v,w,a,b=refine(c,B.R)
        _,_,va,wa=B.propagate(c,Q(0),120)
        d=abs(B.SLOPE[i])
        _,loss=weight_bounds(i,abs(x-B.ANCHOR[i])+r+B.EPS)
        err=(abs(va-B.SLOPE[i])+wa)/d+loss*(abs(v)+w)
        sec=(abs(a)+b)/d
        assert err<FLOOR and sec<C[i]
        checks.append(dict(center_loss=decimal(err),curvature=decimal(sec)))
    # After the first nonzero injection: high, low, high ... high.
    bounds=[FLOOR+c*R for c in C]
    tau=(1+bounds[0])**511*(1+bounds[1])**512-1
    assert tau<Q(".001")
    assert ALPHA**2*25*(1+tau)**2<R**2*LAMBDA
    gap=tau**2/LAMBDA
    assert gap<Q(".000068")
    return dict(uniform_gap=decimal(gap),uniform_tau=decimal(tau),bands=checks)


def radius_bound(r):
    d=np.asarray(C,dtype=float)*r+float(FLOOR)
    return float(np.expm1(511*np.log1p(d[0])+512*np.log1p(d[1])))


def local(root,task):
    x,y,_,n,_=load(root,task,13)
    f=features(x,n,task)[:n]
    y=y[:n]
    h=hadamard(N,dtype=float)[:f.shape[1]]/32
    l=float(LAMBDA)
    w=h.T@np.linalg.solve(f.T@f/n+l*np.eye(len(h)),f.T@y/n)
    z=f@h
    m=float(np.linalg.norm(z,axis=1).max())
    res=z@w-y
    e=float(np.linalg.norm(z.T@res/n+l*w))
    peak=0.
    # Compute the maximum linear prefix for every class on the training rows.
    for col in w.T:
        peak=max(peak,float(np.max(abs(np.cumsum(z*col,axis=1)))))
    assert m<=5 and np.sum(z*z)/n<=1+1e-13 and e<1e-10
    rnorm=float(np.linalg.norm(res)/sqrt(n))
    u=radius_bound(float(ALPHA)*1.001*peak)*float(np.linalg.norm(w))
    radius=float(R)
    trace=[]
    for i in range(6):
        tau=radius_bound(radius)
        b=(tau*rnorm+e)/sqrt(l)
        gap=b*b+u*u
        dist=(b+sqrt(gap))/sqrt(l)
        trace.append(dict(radius=radius,tau=tau,gap=gap,max_distance=dist))
        radius=min(radius,float(ALPHA)*1.001*(peak+m*dist))
    assert all(t['gap']<.000068 for t in trace)
    return dict(task=task,prefix=peak,w_norm=float(np.linalg.norm(w)),m=m,residual=rnorm,
                linear_stationarity=e,output_error_norm=u,iterations=trace)


if __name__=="__main__":
    assert __debug__
    p=ROOT/"tight.json"
    data=proof()
    print(data)
    if len(sys.argv)>1:
        values=[local(sys.argv[1],name) for name in ("av","har","digits")]
        if "--write" in sys.argv:
            p.write_text(json.dumps(dict(proof=data,estimates=values),indent=2)+"\n")
        for r in values:
            print(r["task"],r["prefix"],r["iterations"][-1])
    saved=json.loads(p.read_text())
    assert data==saved["proof"]
    if len(sys.argv)>1:
        for v,w in zip(values,saved["estimates"],strict=True):
            assert v["task"]==w["task"]
            for a,b in zip(v["iterations"],w["iterations"],strict=True):
                for k,z in a.items():
                    assert abs(z-b[k])<=1e-17+1e-5*abs(z)
