"""Break-even fees for two frozen deployment rules, integrating receipt failures first."""

import argparse
import math
import os
from pathlib import Path

import numpy as np

import alt_joint
import grade_joint as grade
import holdout as h
import last_fit as fit
import last_grade
import menu
import outcome_table as risk
import ramp_fit
import study as s


PLAN=Path(__file__).resolve().with_name("TARIFF_PLAN_ZH.md")
FEE=1/128
FAILURES=(0.,.125,.25,.5,1.)


def shape(base,plans):
    direct=plans["S"]
    changed=plans["D"]
    for j in (1,2,3):
        if direct[j]["support"]!=changed[j]["support"]:
            raise ValueError("other groups must cancel")
    b=base["root"]==0
    take=np.zeros(len(b),dtype=bool)
    for k in ("S","D"):
        support=plans[k][0]["support"]
        if len(support)!=1 or support[0]["tickets"]!=1<<48:
            raise ValueError("single option required")
        for j,rule in enumerate(support[0]["actions"]):
            if k=="D" and rule==[1,4,4,1,1]:
                take[b&(base["band"]==j)]=True
            elif rule!=[0,4]:
                raise ValueError("different tariff program")
    return take


def terms(base,arm,take):
    _,_,v=menu.delivered(base["quality"][:,:,:4],arm["quality"][:,:,:4])
    pick=lambda event:v[:,menu.EVENTS.index(event)]
    voice=pick((0,4,0))
    missing=pick((0,0,1))
    success=np.where((base["disagree"]&1)!=0,pick((1,1,1)),pick((1,4,1)))
    return voice,np.where(take,missing,voice),np.where(take,success,voice)


def T(x):
    return x*(1-x)


def prepare(base,multi):
    keep=base["root"]==0
    k=np.array([fit.last.PEOPLE.index(a) for a in base["actor"]])
    idx=(k*4+base["signal"])[keep]
    def total(v):
        return multi@np.bincount(idx,weights=v[keep],minlength=48).reshape(12,4)
    n=total(np.ones(len(k)))
    root=n.sum(1)
    all_n=multi@np.bincount(k,minlength=12)
    if (root<=0).any() or (all_n<root).any():
        raise ValueError("zero-root demand")
    return total,n,root,root/all_n


def coefficients(prepared,values,take,failure):
    total,n,root,ratio=prepared
    voice,missing,success=values
    current=missing*failure+success*(1-failure)
    y=total(voice)/np.maximum(n,1)
    inner=(n*T(y)).sum(1)/root
    m=total(current-voice)
    b=total(np.where(take,current-.25,0))
    inv=1/np.maximum(1,n)
    c0=(m*(1-2*y-m*inv)).sum(1)/root
    c1=(b*(1-2*y-2*m*inv)).sum(1)/root
    c2=-(b*b*inv).sum(1)/root
    return np.stack([ratio*c0*(1-2*inner-c0),ratio*c1*(1-2*inner-2*c0),
                     ratio*(c2*(1-2*inner-2*c0)-c1*c1),-2*ratio*c1*c2,-ratio*c2*c2])


def value(c,fee):
    v=math.expm1(4*(fee-FEE))
    return ((((c[4]*v+c[3])*v+c[2])*v+c[1])*v+c[0])


def endpoint(fn):
    lo,hi=0.,.25
    if fn(lo)<=0:
        return dict(status="empty")
    if fn(hi)>0:
        return dict(status="capped",lo=hi)
    for _ in range(44):
        mid=(lo+hi)/2
        if fn(mid)>0:
            lo=mid
        else:
            hi=mid
    if not (fn(lo)>0 and fn(hi)<=0 and hi-lo<2.e-14):
        raise ArithmeticError("fee bracket")
    return dict(status="cross",lo=lo,hi=hi)


def explicit(base,arm,take):
    # Independently score the three realized paths using literal file selection.
    ids=np.flatnonzero(base["root"]==0)
    signal=base["signal"][ids]
    z=np.bincount(signal,minlength=4)
    old=np.zeros(len(ids))
    net=np.zeros((len(ids),2))
    for j,i in enumerate(ids):
        old[j]=alt_joint.path_metrics(base,arm,i,0,4,0)[0]
        net[j,0]=alt_joint.path_metrics(base,arm,i,0,0,1)[5]
        edit=1 if base["disagree"][i]&1 else 4
        net[j,1]=alt_joint.path_metrics(base,arm,i,1,edit,1)[5]
    def eval_one(failure,fee):
        utility=-np.expm1(-4*(net+(FEE-fee)))*.25
        actual=np.where(take[ids],failure*utility[:,0]+(1-failure)*utility[:,1],old)
        def score(v):
            mean=np.bincount(signal,weights=v,minlength=4)/np.maximum(z,1)
            return T(np.average(T(mean),weights=z))
        return float((score(actual)-score(old))*len(ids)/len(take))
    return eval_one


def run(report):
    plans,_=fit.sealed(ramp_fit.ORIGINAL)
    if report=="history":
        loader=fit.history
        expected=None
    else:
        r=h.read(last_grade.REPORT)
        if (s.sha(last_grade.REPORT)!=report or r["plans"]!=ramp_fit.ORIGINAL
            or r["source"]!=s.sha(last_grade.__file__)):
            raise ValueError("test score pin")
        loader=lambda name:last_grade.load(name,r["plans"],r["admission"])[0]
        expected=r["contrasts"]["D-S"]
    base=loader("reference")
    multi=np.vstack([np.ones(12,dtype=int),risk.resamples(12,32768,fit.BOOT)])
    prep=prepare(base,multi)
    checks=[]
    switched={}
    polynomials={f:[] for f in FAILURES}
    for seed in fit.SEEDS:
        arm=loader(seed)
        take=shape(base,plans[seed])
        switched[seed]=int(take.sum())
        values=terms(base,arm,take)
        literal=explicit(base,arm,take)
        for f in FAILURES:
            c=coefficients(prep,values,take,f)
            polynomials[f].append(c)
            for fee in (0.,FEE,FEE*2,.05,.25):
                checks.append(abs(value(c,fee)[0]-literal(f,fee)))
    results=[]
    for f in FAILURES:
        c=np.mean(polynomials[f],axis=0)
        def average(q):
            return float(value(c,q)[0])
        def lower(q):
            return float(np.quantile(value(c,q)[1:],.05,method="linear"))
        if (not np.isfinite(c).all() or not np.all(value(c,0.)>=value(c,FEE))
            or not np.all(value(c,FEE)>=value(c,.25))):
            raise ArithmeticError("monotonicity")
        rows=[dict(price=q,delta=average(q),q05=lower(q)) for q in (0.,FEE,2*FEE)]
        seeds=[float(v[0,0]) for v in polynomials[f]]
        results.append(dict(failure=f,coefficients=c[:,0].tolist(),seeds=seeds,prices=rows,
                            mean=endpoint(average),lower=endpoint(lower)))
        if expected is not None and f==1/8:
            checks.extend([abs(average(FEE)-expected["delta"]),abs(lower(FEE)-expected["lower"]),
                           float(np.max(np.abs(np.array(seeds)-expected["seeds"])))])
    if not np.isfinite(checks).all() or max(checks)>2e-13:
        raise ArithmeticError("explicit path disagreement")
    out=dict(source=s.sha(__file__),plan=s.sha(PLAN),policies=ramp_fit.ORIGINAL,report=report,
             requests=len(base["root"]),boot=fit.BOOT,switched=switched,curves=results,
             checks=len(checks),max_error=float(max(checks)))
    path="history_fee.json" if expected is None else "delivery_fee.json"
    print(h.save(fit.last.OUT/path,out),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report")
    os.umask(0o077)
    run(p.parse_args().report)
