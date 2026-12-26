"""Exact attribution of the joint vs disagreement difference to feedback branches."""

import argparse
import os

import numpy as np

import fit_policy as fp
import grade_joint as g
import holdout as h
import menu
import study as s


def component(base,out,plans,dev):
    n=len(base["root"])
    b=base["root"]
    z=base["signal"]
    d=base["disagree"]
    a=base["band"]
    _,_,u=menu.delivered(base["quality"][:,:,:4],out["quality"][:,:,:4])
    p,gain,inner={}, {}, {}
    key=4*b+z
    total=np.bincount(key,minlength=16).reshape(4,4)
    groups=total.sum(1)
    factor=32 if dev else 1
    kappa=int(dev)
    count=factor*total+kappa*groups[:,None]
    if count.min()<1:
        raise ValueError("positive law")
    law=count/count.sum(1)[:,None]
    macro={}
    for mode in ("D","J2"):
        if any(len(r["support"])!=1 for r in plans[mode]):
            raise ValueError("requires a pure policy")
        p[mode]=g.event_weights(base,plans[mode])[0]
        values=(p[mode]*u).sum(1)
        mass=np.bincount(key,weights=values,minlength=16).reshape(4,4)
        y=(factor*mass+kappa*mass.sum(1)[:,None])/count
        x=(law*y*(1-y)).sum(1)
        macro[mode]=float(groups@(x*(1-x))/n)
        gain[mode]=y
        inner[mode]=x
    slope=1-gain["D"]-gain["J2"]
    scale=1-inner["D"]-inner["J2"]
    price=scale[b]*(factor*slope[b,z]+kappa*slope[b].sum(1))/(factor+4*kappa)/n
    diff=p["J2"]-p["D"]
    moves=(diff*u).sum(1)
    weight=moves*price
    ledger={}
    covered=np.zeros(n,dtype=bool)
    for i in range(4):
        for j in range(4):
            left,right=(plans[m][i]["support"][0]["actions"][j] for m in ("J2","D"))
            if left==right:
                continue
            if left[0]!=1 or right[0]!=1:
                raise ValueError("different purchase")
            for v in range(4):
                x,y=left[1+v],right[1+v]
                if x==y:
                    continue
                take=(b==i)&(a==j)&((z&1)+2*(d&1)==v)
                title=f"b{i}/a{j}/ed{v}/from{y}/to{x}"
                if np.any(covered&take):
                    raise ArithmeticError("multiple attribution")
                covered|=take
                ledger[title]=dict(
                    count=int(take.sum()),speakers=len(set(base["actor"][take].tolist())),
                    delta=float(weight[take].sum()),
                    expected_paid=float((diff[take]@menu.CASH).sum()/n),
                    expected_edits=(diff[take]@menu.SELECT).sum(0).tolist(),
                )
    if (
        np.any(diff[~covered]) or np.any(np.abs(diff[covered]).sum(1)!=1.75)
        or abs(weight.sum()-(macro["J2"]-macro["D"]))>1e-13
    ):
        raise ArithmeticError("attribution")
    return dict(methods=macro,changed=int(covered.sum()),branches=ledger)


def run(report):
    if s.sha(g.REPORT)!=report:
        raise ValueError("report")
    spec=h.read(g.REPORT)
    args=tuple(spec[k] for k in ("pricing","support","admission"))
    plans=g.confirm(*args[:2])
    _,dev,ref=fp.dev()
    if ref!=plans["dev"]:
        raise ValueError("context")
    base=g.load("reference",*args)[0]
    result={}
    for seed in fp.PARENTS:
        record=plans["rows"][seed]
        trained=h.bundle(fp.OUT/"dev"/(seed+".npz"),record["cache"])
        actual=g.load(seed,*args)[0]
        prior=component(dev,trained,record["policies"],True)
        test=component(base,actual,record["policies"],False)
        for mode in ("J2","D"):
            dev_weights=np.bincount(dev["root"])
            optimum=np.average([v["realized"] for v in record["policies"][mode]],weights=dev_weights)
            if (
                abs(test["methods"][mode]-spec["values"][seed][mode]["J"])>1e-13
                or abs(prior["methods"][mode]-optimum)>1e-13
            ):
                raise ArithmeticError("method level")
        result[seed]=dict(development=prior,held=test)
    print(h.save(fp.OUT/"branches.json",dict(estimate=report,results=result,program=s.sha(__file__))),
          flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report")
    os.umask(0o077)
    run(p.parse_args().report)
