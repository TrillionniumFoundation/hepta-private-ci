"""Modify a continuation only with support and simultaneous secant bounds."""

import copy
import math
import os

import numpy as np

import alt_joint
import check_prices
import fit_policy as fp
import grade_joint as grade
import holdout as h
import hull
import menu
import outcome_table
import panel
import repeat_panel as rp
import study as s


ESTIMATE="0acfd9041e2a55fbfaacbf30ee9f2841ca664eaa14555798f086a6009d508767"
BOUND={"17HS":"344b7fafb78af1a3f158907d3c78fb6cd14a7b406427e2368b14a9eb8947884b","71HS":"ce142b186d8d509bc4d3fcbb0f3c419223d5e998b4f02337a63ba1e596af9667","131HS":"88d279cafb53a75348411230aaf2be065f4ed1161fec66c1b316d1280f6213e8"}
LOCK=rp.OUT/"policies.json"
MULTI=np.vstack([np.ones(12,dtype=int),1-np.eye(12,dtype=int)])
E=math.expm1(1/16)/4
MIN_SLOPE=.5*(1-2*.25*(1-.25))
MAX_SLOPE=(1+2*E)*(1+2*E*(1+E))


def actor_index(base):
    return np.array([panel.PEOPLE.index(a) for a in base["actor"]],dtype=np.int64)


def limits(base,ids):
    raw=np.bincount(actor_index(base)[ids],minlength=12)
    return MULTI@raw


def certify(base,ids,delta):
    # All deltas are conditional on first-purchase success. The joint
    # contribution to the population includes the probability 7/8 once.
    code=4*actor_index(base)[ids]+base["signal"][ids]
    total=np.bincount(code,weights=delta,minlength=48).reshape(12,4)
    signed=MULTI@total
    priced=np.where(signed>=0,MIN_SLOPE,MAX_SLOPE)*signed
    count=MULTI@np.bincount(actor_index(base),minlength=12)
    return .875*priced.sum(1)/count


def continuation(u,ids,f,m):
    if m==menu.MORE:
        first=u[ids,menu.EVENTS.index((f,0,2))]
        both=u[ids,menu.EVENTS.index((3,0,2))]
        return (first+7*both)/8
    return u[ids,menu.EVENTS.index((f,m,1))]


def build(base,actual,disagreement):
    if any(len(p["support"])!=1 or p["support"][0]["tickets"]!=2**48 for p in disagreement):
        raise ValueError("requires a pure baseline")
    plans=[dict(mode="G",support=copy.deepcopy(o["support"])) for o in disagreement]
    _,_,u=menu.delivered(base["quality"][:,:,:4],actual["quality"][:,:,:4])
    notes=[]
    total=np.zeros(13,dtype=float)
    touched=np.zeros(len(base["root"]),dtype=bool)
    for b,inside in enumerate(plans):
        for a,r in enumerate(inside["support"][0]["actions"]):
            f=r[0]
            if not f:
                continue
            if f not in (1,2) or r[1]!=r[2] or r[3]!=r[4]:
                raise ValueError("baseline depends on the second bit")
            cases=((base["signal"]&f)!=0).astype(int)+2*((base["disagree"]&f)!=0).astype(int)
            for bit in range(4):
                mask=(base["root"]==b)&(base["band"]==a)&(cases==bit)
                ids=np.flatnonzero(mask)
                actors=len(set(base["actor"][ids].tolist()))
                old=r[bit+1]
                evidence=dict(group=[b,a,bit],requests=len(ids),actors=actors,old=old,new=old)
                if actors>=4:
                    prior=continuation(u,ids,f,old)
                    budget={}
                    for m in (0,1,2,4,8,16):
                        budget[m]=certify(base,ids,continuation(u,ids,f,m)-prior)
                    best=max(budget,key=lambda m:float(budget[m].min()))
                    floor=float(budget[best].min())
                    evidence.update(best=best,worst=floor)
                    if floor>1.e-12:
                        if touched[ids].any():
                            raise ArithmeticError("overlapping histories")
                        touched[ids]=True
                        r[1+bit]=best
                        total+=budget[best]
                        evidence.update(new=best,optimistic=float(budget[best].max()))
                notes.append(evidence)
    _,values,_=grade.estimates(base,actual,{"D":disagreement,"G":plans},MULTI)
    change=values["G"]-values["D"]
    if (
        not np.isfinite(change).all() or (change<total-1.e-13).any()
        or np.nonzero(touched)[0].size!=sum(t["requests"] for t in notes if t["old"]!=t["new"])
    ):
        raise ArithmeticError("secant lower bound")
    # Independent literal delivery calculation and conditional totals.
    direct={k:alt_joint.direct(base,actual,v) for k,v in [("G",plans),("D",disagreement)]}
    y={}
    for k,v in direct.items():
        n,t=outcome_table.aggregate(base["actor"],base["root"],base["signal"],v[:,0],panel.PEOPLE)
        y[k]=outcome_table.draw(n,t,MULTI)
    if abs(change-(y["G"]-y["D"])).max()>1.e-13:
        raise ArithmeticError("branches")
    summary=dict(cases=notes,altered=int(touched.sum()),worst=float(total.min()),
                 lower=float(total[0]),actual=float(change[0]),
                 deletion=[float(change[1:].min()),float(change[1:].max())])
    return plans,summary


def context():
    if s.sha(grade.REPORT)!=ESTIMATE or rp.choice()!=h.read(rp.SCHEDULE):
        raise ValueError("cohort")
    return dict(prior=ESTIMATE,prices=BOUND,selection=s.sha(rp.SCHEDULE),plan=s.sha(rp.PLAN),
                slopes=[MIN_SLOPE,MAX_SLOPE],success=7/8,minimum_actors=4,
                bootstrap=815081,level=1/60,threshold=1.e-12,
                modules={m.__name__:s.sha(m.__file__) for m in (
                    fp,grade,alt_joint,check_prices,hull,menu,outcome_table,rp
                )},source=s.sha(__file__))


def fit():
    if (rp.OUT/"graded").exists():
        raise FileExistsError("already tested")
    meta=context()
    prior=h.read(grade.REPORT)
    args=tuple(prior[k] for k in ("pricing","support","admission"))
    grade.confirm(*args[:2])
    base,_=grade.load("reference",*args)
    records={}
    for seed in fp.PARENTS:
        path=panel.OUT/("bound_"+seed+".json")
        old=h.read(path)
        if (
            s.sha(path)!=BOUND[seed] or old["report"]!=ESTIMATE or old["seed"]!=seed
            or old["source"]!=s.sha(alt_joint.__file__)
        ):
            raise ValueError("calibration")
        actual,_=grade.load(seed,*args)
        policies=old["policies"]
        if check_prices.check_model(base,actual,policies,prior=False).keys()!=policies.keys():
            raise ArithmeticError("price verification")
        guarded,notes=build(base,actual,policies["D"])
        records[seed]=dict(guarded=guarded,certificate=notes)
    print(h.save(LOCK,dict(inputs=meta,rows=records)),flush=True)


def sealed(version):
    lock=h.read(LOCK)
    if s.sha(LOCK)!=version or lock["inputs"]!=context():
        raise ValueError("frozen rule")
    prior=h.read(grade.REPORT)
    dev=grade.confirm(prior["pricing"],prior["support"])
    policies={}
    for seed,record in lock["rows"].items():
        price=panel.OUT/("bound_"+seed+".json")
        if s.sha(price)!=BOUND[seed]:
            raise ValueError("prior policy")
        rules={**h.read(price)["policies"],"G":record["guarded"]}
        for k,r in dev["rows"][seed]["policies"].items():
            rules["initial_"+k]=r
        policies[seed]=rules
    return policies,dev


if __name__=="__main__":
    os.umask(0o077)
    fit()
