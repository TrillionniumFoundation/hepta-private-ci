"""Use one common slope transform and both old and new valuations on the same outputs."""

import argparse
import os

import numpy as np

import alt_joint
import grade_joint as standard
import holdout as h
import independent
import last_fit as fit
import last_grade as grade
import menu
import outcome_table as risk
import ramp_fit as ramp
import study as s


PIN="4d6aa4a01510a3a1dc9597369e19949443f2ab0b146e58fb0478ad473c305c8a"


def response(x,a,b):
    z=np.clip(x-a,0,b-a)
    return x-.5*(z*z/(2*(b-a))+np.maximum(x-b,0))


def alternate(x,a,b):
    # Integrate the marginal function from the nearer knot.
    return np.where(x<=a,x,np.where(x>=b,.5*x+.25*(a+b),a+(x-a)*(4*b-3*a-x)/(4*(b-a))))


def summarize(byseed):
    v=np.mean(byseed,axis=0)
    q=np.quantile(v[1:-12],[.025,.975],method="linear")
    if (not np.isfinite(v).all() or max(abs(q[j]-independent.percentile(v[1:-12],p))
        for j,p in enumerate((.025,.975)))>1.e-13):
        raise ArithmeticError("quantiles")
    return dict(mean=float(v[0]),interval=q.tolist(),deleted=[float(v[-12:].min()),float(v[-12:].max())],
                seeds=[float(y[0]) for y in byseed])


def compare(report):
    meta=h.read(grade.REPORT)
    if (s.sha(grade.REPORT)!=report or meta["plans"]!=ramp.ORIGINAL
        or meta["source"]!=s.sha(grade.__file__)):
        raise ValueError("base outcome table")
    plans,_=fit.sealed(ramp.ORIGINAL)
    modified=ramp.read(PIN)
    a,b=(float(ramp.cp.ratio(modified["inputs"][k])) for k in ("left","right"))
    refs=ramp.ORIGINAL,meta["admission"]
    base,_=grade.load("reference",*refs)
    people=np.array([fit.last.PEOPLE.index(v) for v in base["actor"]])
    index=people*16+base["root"]*4+base["signal"]
    n=np.bincount(index,minlength=192).reshape(12,16)
    multi=np.vstack([np.ones(12,dtype=int),risk.resamples(12,32768,815321),1-np.eye(12,dtype=int)])
    freq=multi@n
    count=freq.sum(1)
    support=0
    deviations=[]
    rows={}
    stats={m:{k:[] for k in ("F","J","paid")} for m in fit.KINDS}
    for seed in fit.SEEDS:
        arm,_=grade.load(seed,*refs)
        _,_,u=menu.delivered(base["quality"][:,:,:4],arm["quality"][:,:,:4])
        rows[seed]={}
        def evaluate(rule):
            p,_=standard.event_weights(base,rule)
            raw=(p*u).sum(1)
            cash=p@menu.CASH
            totals,whole=risk.aggregate(base["actor"],base["root"],base["signal"],
                                        raw,fit.last.PEOPLE)
            J=risk.draw(totals,whole,multi)
            cell=(multi@whole.reshape(12,16))/np.maximum(freq,1)
            f=(freq*response(cell,a,b)).sum(1)/count
            cost=(multi@np.bincount(people,weights=cash,minlength=12))/count
            literal=alt_joint.direct(base,arm,rule)
            mass=np.bincount(index,weights=literal[:,0],minlength=192).reshape(12,16)
            again=independent.recompute(mass,n,multi)
            check=np.zeros(len(multi))
            for slot in range(16):
                w=multi@n[:,slot]
                x=(multi@mass[:,slot])/np.maximum(1,w)
                check+=w*alternate(x,a,b)
            due=multi@np.bincount(people,weights=literal[:,6],minlength=12)/count
            for one,two in ((raw,literal[:,0]),(J,again),(f,check/count),(cost,due)):
                deviations.append(float(abs(one-two).max()))
            return dict(F=f,J=J,paid=cost),p
        for m in fit.KINDS:
            old,prior=evaluate(plans[seed][m])
            new,current=evaluate(modified["rows"][seed]["rules"][m])
            known=meta["values"][seed][m]
            if max(abs(old[k][0]-known[k]) for k in ("J","paid"))>1.e-13:
                raise ArithmeticError("main comparison")
            changed=np.any(prior!=current,axis=1)
            expected=(base["root"]==2)&(base["band"]==2)&(seed=="71HS")
            if not np.array_equal(changed,expected):
                raise ArithmeticError("switch support")
            support+=int(changed.sum())
            for key in old:
                stats[m][key].append(new[key]-old[key])
            rows[seed][m]=dict(first={k:float(v[0]) for k,v in old.items()},
                               second={k:float(v[0]) for k,v in new.items()},changed=int(changed.sum()))
    if not np.isfinite(deviations).all() or max(deviations)>2.e-12:
        raise ArithmeticError(max(deviations))
    effects={m:{k:summarize(v) for k,v in t.items()} for m,t in stats.items()}
    payload=dict(source=s.sha(__file__),plans=PIN,report=report,values=rows,effects=effects,
                 support=support,check=max(deviations),valuations=len(multi)*12)
    print(h.save(fit.last.OUT/"switch.json",payload),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report")
    os.umask(0o077)
    compare(p.parse_args().report)
