"""Bounds for the selection quantile under clustered missing recordings.

Post-selection diagnostics only. A witness assigns the same latent scores to a
missing recording in every draw where its speaker appears. No re-training.
"""

import argparse
import math
import os

import numpy as np

import adjudicate
import cohorts
import evaluate as ev
import grading
import holdout as h
import independent
import missing_words as mw
import outcome_table as risk
import omission
import paired_loss
import study as s


E=math.expm1(1/32)/4
I=1+2*E
O=1+2*E*(1+E)
RIN=.25+E
ROUT=.25+.5*E+E**2+E*(1+E)
X=(1/(mw.P*mw.BETA))**(1/(mw.P-1))
Z=(X-mw.BETA*X**mw.P)/4
F=np.exp(np.array([0.,1.])/32)


def phi(a,n):
    return a-a*a/n.clip(min=1)


def quantile(x):
    return float(np.quantile(x[1:],s.LEVEL,method="linear"))


def stats(mass,n):
    y=phi(mass,n)
    b=y.sum(2)
    return y,b,phi(b,n.sum(2))


def bounds(m,n,left,right,margin):
    # A recording adds one request to each of the two prompt groups.
    # s is the number of additional requests *per prompt* in this draw.
    s0=m[:,None,None]
    old=n.sum((1,2))
    root=n.sum(2,keepdims=True)
    den=old+2*m
    ds=2*RIN*s0/(n+s0).clip(min=1)
    dt=2*ROUT*s0/(root+s0).clip(min=1)
    # Products of the two old secant slopes change. Ignore cells with
    # zero old signed mass. No choice of confidence/signal is assumed.
    wobble=(np.abs(left-right)*np.minimum(I*O,ds*O+dt*I)).sum((1,2))
    hit=m*(I*O*Z*F.sum())
    return (margin-wobble-hit)/den,(margin+wobble+hit)/den


def single(m,raw,n,history,correct):
    # Increment only one child and its corresponding root per prompt.
    # Enumerate all four signals and both independent confidence splits.
    child,root,done=history
    best=[]
    for cue in range(2):
        idx=slice(2*cue,2*cue+2)
        k=m[:,None,None]
        z=(1-F[cue]*(mw.BETA*X**mw.P if correct else X))/4
        cell=phi(raw[:,idx]+k*z,n[:,idx]+k)
        updated=root[:,idx,None]+cell-child[:,idx]
        totals=n[:,idx].sum(2,keepdims=True)+k
        best.append(phi(updated,totals)-done[:,idx,None])
    return best


def witness(m,left,right,n,hl,hr,margin,advantage):
    a=single(m,left,n,hl,advantage)
    b=single(m,right,n,hr,not advantage)
    den=n.sum((1,2))+2*m
    ranks=[]
    for p in (0,1):
        for q in (0,1):
            values=(margin[:,None]+a[0][:,p]-b[0][:,p]+a[1][:,q]-b[1][:,q])/den[:,None]
            lo=np.quantile(values[1:],s.LEVEL,axis=0,method="linear")
            for j in range(4):
                ranks.append((float(lo[j]),float(values[0,j]),[p,q,j]))
    best=max(ranks) if advantage else min(ranks)
    return dict(lower=best[0],point=best[1],cells=best[2])


def direct_check(n,left,right,m,record,win):
    p,q,j=record["cells"]
    a=left.copy()
    b=right.copy()
    d=n.copy()
    # Evaluate media quality and net cost directly, independent of the
    # formulas for the increment and the child/parent update.
    t=-2*math.log(X)/3
    for cue,r in enumerate((p,q+2)):
        cost=cue/128
        d[:,r,j]+=m
        for v,correct in [(a,win),(b,not win)]:
            g=(int(correct)+3*t)/8+min(int(correct),t)/2
            v[:,r,j]+=m*(-math.expm1(-4*(g-cost))/4)
    x=[risk.risk(d.reshape(len(m),16),v.reshape(len(m),16)) for v in (a,b)]
    y=x[0]-x[1]
    return max(abs(quantile(y)-record["lower"]),abs(y[0]-record["point"]))


def comparison(counts,a,b,draws,count,missing,target):
    n=(draws@counts).reshape(-1,4,4)
    l=(draws@a).reshape(-1,4,4)
    r=(draws@b).reshape(-1,4,4)
    xl=stats(l,n)
    xr=stats(r,n)
    margin=(xl[2]-xr[2]).sum(1)
    base=margin/n.sum((1,2))
    maximum=max(abs(base[0]-target["change"]),abs(quantile(base)-target["lower"]))
    upper=[]
    lower=[]
    for k in range(missing+1):
        lo,hi=bounds(k*count,n,l,r,margin)
        lower.append(quantile(lo))
        upper.append(quantile(hi))
    # Smallest equal-score, one-cell example that flips the frozen sign.
    side=target["lower"]<=0
    first=None
    worst=None
    best=None
    for k in range(1,missing+1):
        if k<missing and (first or (upper[k]<=0 if side else lower[k]>0)):
            continue
        for flip in ((False,True) if k==missing else (side,)):
            w=witness(k*count,l,r,n,xl,xr,margin,flip)
            if not lower[k]-1e-13<=w["lower"]<=upper[k]+1e-13:
                raise ArithmeticError("witness outside bound")
            err=direct_check(n,l,r,k*count,w,flip)
            maximum=max(err,maximum)
            if k==missing:
                if flip:
                    best=w
                else:
                    worst=w
            if flip==side and (w["lower"]>0)==flip and first is None:
                first=dict(added=k,**w)
    if maximum>1e-13:
        raise ArithmeticError("quantile check")
    certain=[k for k in range(missing+1) if (upper[k]<=0 if side else lower[k]>0)]
    return dict(original=target["lower"],enclosure=[lower[-1],upper[-1]],
                certified_same=certain,low=worst,high=best,first_example=first,
                maximum=float(maximum),
                nonpositive_unaffected=int(((count[1:]==0)&(base[1:]<=0)).sum()),
                point_enclosure=[float(lo[0]),float(hi[0])])


def point(counts,u,v,grid,items,lookup):
    # Optimize all common-signal histograms for a single seed.
    n=counts.sum(0).reshape(4,4)
    a=u.sum(0).reshape(4,4)
    b=v.sum(0).reshape(4,4)
    full=[]
    for x,y in ((b,a),(a,b)):
        curves=np.zeros((2,len(grid.cells),2))
        for j in range(4):
            z,gap,_=mw.upper(n[j],x[j],y[j],items,F[j//2])
            curves[j//2]+=np.stack([z,z+gap],axis=1)[lookup[:,j%2]]
        best=np.maximum.reduceat(curves,grid.begin,axis=1).sum(0).max(0)/(n.sum()+2*grid.extra)
        if not 0<=best[1]-best[0]<1.e-10:
            raise ArithmeticError("point support")
        full.append(best)
    return dict(feasible=[-float(full[0][0]),float(full[1][0])],
                bound=[-float(full[0][1]),float(full[1][1])])


def run(token,admission,exam,report,proof):
    policy=s.approved(token)
    panel,_=adjudicate.signed_result(token,admission,exam,report)
    base=ev.dataset(admission)
    people=h.rg.c.GROUPS["final"]
    weights=np.vstack([np.ones(len(people),dtype=np.int64),
                       risk.resamples(len(people),32768,s.BOOT)])
    raw=cohorts.open_bank(s.DATA,s.OUT,"B",admission)
    deficit=128-np.array([np.count_nonzero(raw["actor"]==j) for j in people])
    if len(people)!=12 or len(np.flatnonzero(deficit))!=1 or np.min(deficit)<0:
        raise ValueError("requires one incomplete speaker")
    missing=int(deficit.sum())
    count=weights[:,np.argmax(deficit)]
    grid=omission.layout(missing)
    items,lookup=paired_loss.compress(grid)
    checks={}
    curvature=None
    for seed in s.PARENTS:
        tables,manifest=ev.table(seed,exam)
        if manifest!=panel["receipts"][seed]:
            raise ValueError("outcomes")
        mass={}
        for k,model in tables.items():
            req=base["request"]
            q=grading.gross(model["quality"])-(req%2)/128
            u=np.bincount(req,weights=base["prob"]*(-np.expm1(-4*q)/4))
            n,mass[k]=risk.aggregate(base["actor"],base["root"],base["signal"],u,people)
            if k!="B" and not np.array_equal(model["quality"][:,1:],tables["B"]["quality"][:,1:]):
                raise ArithmeticError("media changed")
        curvature=mw.concavity(n.sum(0).reshape(4,4),missing)
        pairs={}
        for a,b in ev.PAIRS:
            key=a+"_"+b
            rec=comparison(n,mass[a],mass[b],weights,count,missing,
                           panel["results"][seed]["pairs"][key])
            rec["point"]=point(n,mass[a],mass[b],grid,items,lookup)
            for side in ("low","high"):
                y=rec[side]["point"]
                if not rec["point"]["bound"][0]-1.e-13<=y<=rec["point"]["bound"][1]+1.e-13:
                    raise ArithmeticError("inconsistent point")
            pairs[key]=rec
            print(seed,key,rec["enclosure"],rec["low"]["lower"],rec["high"]["lower"],flush=True)
        for kind in ("S","W"):
            verdict=adjudicate.verdict(seed+"_"+kind,token,admission,exam,report,proof)
            if any(abs(verdict["tests"][k]-pairs[k]["original"])>1.e-13 for k in pairs):
                raise ArithmeticError("different base case")
        checks[seed]=pairs
    result=dict(profile=token,outcomes=report,proof=proof,level=policy["level"],missing=missing,
                draws=32768,actors=len(people),omitted_clusters=1,unaffected=int((count[1:]==0).sum()),
                counts=np.bincount(count[1:]).tolist(),coefficient=[I,O,RIN,ROUT],x=X,
                quality=-2*math.log(X)/3,sharp_gap=Z,curvature=curvature,methods=checks,
                sources={f.__name__:s.sha(f.__file__) for f in (mw,omission,paired_loss,risk)},
                source=s.sha(__file__))
    print(h.save(s.OUT/"sensitivity.json",result),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("pins",nargs=5)
    os.umask(0o077)
    run(*p.parse_args().pins)
