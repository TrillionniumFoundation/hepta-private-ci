"""Independent Newton reference for the logistic benchmark with a one-hot design."""
from pathlib import Path
import sys
import numpy as np
from lineage_source import check,wire,digest
from reg84_cases import data,counts,history,required,Q,PROJECTS
from reg84_calendar import read


def solve(n,y):
    # beta is the intercept. theta is penalized with unit precision.
    beta=np.zeros(len(n))
    theta=np.zeros_like(n)
    expit=lambda x:1/(1+np.exp(-x))
    for iteration in range(55):
        p=expit(beta[:,None]+theta)
        r=expit(beta)
        g=n*p-y
        gb=g.sum(axis=1)+2*r-1
        gt=g+theta
        peak=max(float(np.max(np.abs(gb))),float(np.max(np.abs(gt))))
        if peak<1e-10:
            return p,iteration,peak
        v=n*p*(1-p)
        w=v/(1+v)
        schur=2*r*(1-r)+w.sum(axis=1)
        check(np.all(schur>0))
        db=(gb-(w*gt).sum(axis=1))/schur
        dt=(gt-v*db[:,None])/(1+v)
        step=1/np.maximum(1,np.max(np.abs(db[:,None]+dt),axis=1))
        beta-=step*db
        theta-=step[:,None]*dt
    raise ArithmeticError("Newton residual")


def validate():
    observed=read("84_logit")
    rows=[]
    for index,cases in data():
        for stage,batch in enumerate(observed["values"][str(index)]):
            available=[(g,z) for b in cases[:stage] for g,t in b for z in t[:3]]
            for (g,s),score in zip(required(cases,stage),batch,strict=True):
                n=[sum(h==j for h,z in available)+3*(j==g) for j in range(len(PROJECTS))]
                u=[sum(z for h,z in available if h==j)+s*(j==g) for j in range(len(PROJECTS))]
                rows.append((n,u,g,score))
    check(len(rows)==observed["fits"])
    n,u,g,x=map(np.array,zip(*rows,strict=True))
    p,it,peak=solve(n.astype(float),u.astype(float))
    error=np.abs(p[np.arange(len(n)),g]-x/Q)
    check(float(error.max())<1.e-4)
    # On [0,1] Brier is 2-Lipschitz.
    return dict(checked=len(rows),artifact=digest(observed),steps=it,residual=peak,
                max_probability_error=float(error.max()),mean_error=float(error.mean()),
                max_brier_difference=2*float(error.max()))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(validate()))
