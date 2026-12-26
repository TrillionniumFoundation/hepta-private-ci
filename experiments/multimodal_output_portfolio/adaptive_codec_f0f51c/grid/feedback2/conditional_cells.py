"""Extract enough statistics for the five prefix-dependent D/S decisions."""
import argparse
import os

import numpy as np

import alt_joint
import holdout as h
import last_fit as fit
import last_grade as grade
import ramp_fit as ramp
import study as s
import tariff


REPORT="87ba86152e818a12d24591f434ce97cdf188345d1873ceb902d7afc6fae8de24"


def extract(name):
    plans,_=fit.sealed(ramp.ORIGINAL)
    if name=="calibration":
        loader=fit.history
        source=[fit.guard.ESTIMATE,fit.HISTORY]
    elif name=="remaining":
        raw=h.read(grade.REPORT)
        if (s.sha(grade.REPORT)!=REPORT or raw["source"]!=s.sha(grade.__file__)
            or raw["plans"]!=ramp.ORIGINAL):
            raise ValueError("evaluation source")
        def loader(k):
            data,stamp=grade.load(k,raw["plans"],raw["admission"])
            if stamp!=raw["references"][k]:
                raise ValueError("grade reference")
            return data
        source=[REPORT]
    else:
        raise ValueError("panel")
    base=loader("reference")
    group=np.asarray([fit.last.PEOPLE.index(a) for a in base["actor"]])
    z=base["signal"]
    root=base["root"]==0
    def agg(x):
        return np.bincount(4*group[root]+z[root],weights=x[root],minlength=48).reshape(12,4)
    cells=agg(np.ones(len(root))).astype(int)
    by_actor=np.bincount(group)
    original=[]
    increments=[]
    detail=[]
    diff=[]
    for seed in fit.SEEDS:
        arm=loader(seed)
        rules=plans[seed]
        take=tariff.shape(base,rules)
        old,bad,good=tariff.terms(base,arm,take)
        value=bad*.125+good*.875
        original.append(agg(old).tolist())
        actual={}
        for mode,expected in (("S",old),("D",value)):
            x=alt_joint.direct(base,arm,rules[mode])
            diff.append(float(abs(expected[root]-x[root,0]).max()))
            actual[mode]=x
        for band in np.unique(base["band"][take]):
            mask=root&(base["band"]==band)
            if not np.all(take[mask]):
                raise ArithmeticError("prefix switch")
            increments.append(agg((value-old)*mask).tolist())
            literal=(actual["D"]-actual["S"])[mask]
            q=literal.sum(0)
            if (not np.allclose(literal[:,6],.875,rtol=0,atol=1.e-14)
                or not np.all(literal[:,7]==1)):
                raise ArithmeticError("budget")
            detail.append(dict(seed=seed,band=int(band),size=len(literal),
                               word=float(q[1]),audio=float(q[3]),net=float(q[5]),paid=float(q[6])))
    if (max(diff)>1.e-13 or len(detail)!=5
        or [x["band"] for x in detail]!=[0,1,0,1,0]):
        raise ArithmeticError("event reconstruction")
    data=dict(name=name,source=source,code=s.sha(__file__),plans=ramp.ORIGINAL,check=max(diff),
              requests=by_actor.tolist(),counts=cells.tolist(),original=original,change=increments,
              detail=detail,seeds=list(fit.SEEDS))
    print(h.save(fit.last.OUT/("conditional_"+name+".json"),data))


if __name__=="__main__":
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument("panel",choices=("calibration","remaining"))
    extract(p.parse_args().panel)
