"""Freeze all per-fold choices before repricing excluded list groups."""
import time
from pathlib import Path
import numpy as np
from origin_gate import prior,fit_gate,forecast,value,RULES,LABELS,require
from origin_population import read,population,take,sample,weights
from tree_policy import dump,digest,check_sources

FILES=("ORIGIN_GATE.md","origin_gate.py","origin_gate_eval.py","conditional-origin.json",
       "origin_population.py","origin_surface.py","origin_plans.py","origin-plans.json")


def rowdiff(pairs,tag):
    # Compare each arm against every named comparator and aggregate only by independent address.
    pos=LABELS.index(tag)
    x=pairs[:,pos,None]-pairs
    return dict(average=x.mean(0).tolist(),wins=(x>1.e-12).sum(0).tolist(),losses=(x< -1.e-12).sum(0).tolist(),
                worst=x.min(0).tolist(),best=x.max(0).tolist())


def train():
    dest=Path("origin-gates.json")
    require(not dest.exists(),"new")
    data=read("conditional-origin.json")
    check_sources(data)
    refs={k:digest(k)for k in FILES}
    start=time.monotonic()
    nets=prior()
    a,w,b,part,dev=population()
    gates=[]
    rows=[]
    for rec in data["folds"]:
        gate,r=fit_gate(a,w,b,part,rec,nets)
        gates.append(gate)
        rows.append(r)
        print("fit",r["fold"],[(s["protect"],s["average"])for s in r["choices"]],
              round(time.monotonic()-start,1),flush=True)
    require(all(digest(k)==v for k,v in refs.items()),"stable")
    dump(dest,dict(rules=RULES,sources=refs,selections=rows))
    print("frozen",digest(dest),flush=True)


def test():
    from origin_gate import Mixture
    start=time.monotonic()
    dest=Path("origin-gate-transfer.json")
    require(not dest.exists(),"new")
    data=read("conditional-origin.json")
    check_sources(data)
    locked=read("origin-gates.json")
    check_sources(locked)
    require(locked["rules"]==[list(x)for x in RULES],"menu")
    nets=prior()
    a,w,b,part,dev=population()
    panels={}
    groups=[None]*26
    shares=[None]*26
    for k,(rec,sol) in enumerate(zip(data["folds"],locked["selections"],strict=True)):
        require(rec["fold"]==k==sol["fold"],"address")
        idx,wt=sample(part,[j for j in range(26) if j%5!=k])
        gate=Mixture(a,w,take(b,idx),wt)
        require(gate.info==sol["classifier"],"same classifier")
        if k==5:
            break
        hold=[j for j in range(26) if j%5==k]
        ids,_=sample(part,hold)
        require(not np.intersect1d(idx,ids).size,"no learners on test")
        rank=np.full(len(b.rows.x),-1)
        rank[ids]=np.arange(len(ids))
        d=take(b,ids)
        results=forecast(d,nets,gate,rec,sol)
        for j in hold:
            person=[]
            address=[]
            for speaker in part[j]:
                out=[]
                qty=[]
                for u in speaker:
                    require(rank[u].min()>=0,"valid position")
                    v,g=value(d,results,rank[u],np.full(len(u),1./len(u)))
                    out.append(v)
                    qty.append(g)
                person.append(out)
                address.append(qty)
            groups[j]=np.mean(person,axis=0)
            shares[j]=np.mean(address,axis=0)
    z=np.stack(groups)
    require(z.shape==(26,4,3,len(LABELS)) and np.isfinite(z).all(),"full")
    panels["lists"]=dict(means=z.mean((0,1)).tolist(),views=z.mean((0,2)).tolist(),
         shares=np.mean(shares,axis=(0,1)).tolist(),groups=26,
         by_group={k:rowdiff(z.mean((1,2)),k)for k in ("protect","average","protect_paid","average_paid")})
    for key,(d,ids) in dev.items():
        results=forecast(d,nets,gate,rec,sol)
        full,persons=weights(ids)
        central,s=value(d,results,np.arange(len(ids)),full)
        each=[]
        for q in persons:
            idx=np.flatnonzero(q)
            each.append(value(d,results,idx,q[idx])[0].mean(0))
        panels[key]=dict(means=central.tolist(),shares=s.tolist(),groups=len(each),
              by_group={k:rowdiff(np.stack(each),k)for k in ("protect","average","protect_paid","average_paid")})
    gap=0.
    for key,v in panels.items():
        central=np.array(v["means"])
        old=np.array(data["prices"][key])
        gap=max(gap,float(abs(central[:,[0,1,10,11]]-old[:,[5,10,6,11]]).max()))
        print(key,np.round(central.mean(0),6),flush=True)
    require(gap<2.e-10,"historical anchors")
    dump(dest,dict(sources={k:digest(k)for k in FILES+("origin-gates.json",)},
             labels=LABELS,panels=panels,max_error=gap,exploratory=True,seconds=time.monotonic()-start))


if __name__=="__main__":
    import sys
    require(sys.argv[1:] in (["fit"],["test"]),"mode")
    (train if sys.argv[1]=="fit" else test)()
