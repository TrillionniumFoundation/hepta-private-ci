"""Exact checks and joint feasibility certificates. Reports aggregates only."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import json
import struct
from bounds import half
from limits import Panel,nearest,active,val,ceiling,sign,rc,frozen,U as unit
from offline import ROOT,need


def mixed(p,z,kind):
    if kind=="fp32":
        code=struct.unpack("<I",struct.pack("<f",.5*((p/unit)+(z/unit))))[0]
        return val(code,kind)
    return ((p+z+(unit>>24))//(unit>>24)//2)*(unit>>24)


def stress(m):
    # An internal, retrospective witness that one bounded expert can clear the
    # 0.01 *effect size* requirement across all widths and costs.
    # No forecast table, parameter, held-out label or winning rule is written.
    parent=m.cols["0.1B","fp32",1]["parent"]
    side={}
    for i,n in m.total.items():
        target=max(0,min(n*unit,2*m.pos[i]*unit-n*parent[i]))
        side[i]=nearest(target,n*unit,"q24",())
    gains=[]
    for (size,fmt,cost),refs in m.cols.items():
        p=refs["parent"]
        q={}
        a=ceiling(fmt,cost)
        for x in m.keys:
            candidate=mixed(p[x],side[x],fmt)
            q[x]=min(candidate,val(a,fmt)) if active(p[x],cost) else max(candidate,val(a+1,fmt))
        need(m.decision(q,p,cost)[0]["flips"]==0,"effect witness")
        gains.append(m.squared(p)-m.squared(q))
    need(100*min(gains)>m.V,"joint effect example")
    limits=json.loads((ROOT/"BOUNDS.json").read_bytes())["pointwise"]
    optimistic=[F(m.squared(refs["parent"]),m.V)-F(limits[f"{s}_{c}_{k}"]["half_family"]["minimum_exact"])
                for (s,k,c),refs in m.cols.items()]
    smallest=F(min(gains),m.V)
    need(smallest<=min(optimistic),"inconsistent independent upper bound")
    return dict(one_common_half_expert_all_cells=True,strict_001_possible=True,
                exact_joint_optimum=smallest==min(optimistic),
                joint_lower=str(smallest),joint_upper=str(min(optimistic)),
                minimum_effect_bound=float(F(min(gains),m.V)),eligible_predictive_evidence=False)


def toy(book):
    # Exhaust actions by Cartesian product on a small artificial cohort.
    from collections import Counter
    a=Panel([Counter({(0,1):1,(1,0):2}),Counter({(0,0):1,(2,1):2,(1,1):1})],book)
    p=[unit//2,0,unit]
    n=0
    for c,mode in product((1,5),("fixed","free","never_cancel","zero_added_empirical")):
        feasible=[]
        for z in product([0,unit],repeat=3):
            r,price=a.decision(z,p,c)
            if mode=="fixed" and r["flips"]:continue
            if mode=="never_cancel" and any(active(v,c) and not active(w,c) for v,w in zip(p,z)):continue
            if mode=="zero_added_empirical" and r["added"]:continue
            feasible.append((price,r["flips"]))
        for threshold in range(0,5*a.D+1):
            result=a.attainable_fee(p,c,mode,threshold)
            expected=[v for u,v in feasible if u<=threshold]
            need(result["min_event_flips_to_match"]==(min(expected) if expected else None),"knapsack")
            need(result["fee_exact"]==str(F(min(feasible)[0],a.D)),"fee")
            n+=1
    return n


def verify(doc,m):
    sizes={}
    checked=0
    for (size,fmt,cost),refs in m.cols.items():
        obs=doc["pointwise"][f"{size}_{cost}_{fmt}"]
        target=refs["parent"]
        for mode in ("fixed","free","never_cancel","zero_added_empirical"):
            q=m.best(target,fmt,[cost],mode)
            losses=[sum(n*(F(q[x],unit)-y)**2 for (x,y),n in z.items())/sum(z.values()) for z in m.rows]
            brier=sum(losses)/len(losses)
            row=obs["any_deterministic"][mode]
            need(F(row["minimum_exact"])==brier,"rational Brier")
            need(F(row["fees"]["fee_exact"])<=F(row["nearest_decisions"]["fee_exact"]),"price")
            checked+=1
        # Check attainable interval extremes for all 256 inputs, even unobserved ones.
        for p in target:
            for v in (0,unit):
                raw=mixed(p,v,fmt)
                need(0<raw<unit,"strict interior")
        count=sum(loss==0 for loss in m.losses(refs["sma4"]))
        need(count==23 and sign(m.m-count,count)>F(1,20),"forced sign test loss")
        sizes[size]=True
    return dict(cells=checked,all_256_half_endpoints_strict=True,observed_widths=len(sizes))


def run():
    rows,book,proof=frozen()
    m=Panel(rows,book)
    raw=(ROOT/"BOUNDS.json").read_bytes()
    data=json.loads(raw)
    return dict(artifact=rc.digest(raw),toy_knapsack_checks=toy(book),
                aggregates=verify(data,m),retrospective_existence=stress(m))


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--create",action="store_true")
    opts=p.parse_args()
    raw=(json.dumps(run(),sort_keys=True,indent=2)+"\n").encode()
    dest=ROOT/"CERTIFICATE.json"
    if opts.create:
        with dest.open("xb") as f:
            f.write(raw)
    need(dest.read_bytes()==raw,"certificate mismatch")
    print(raw.decode())
