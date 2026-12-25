"""Delayed write evidence, finite inherited update rule and A/B-only selection."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from event_data import sample,inputs
from event_fit import ident
from offspring_core import INPUTS,WAVES,category
from reactive_credit import prepare,indexed,replay
from replay import HERE,digest,read,same
from write_adjoint import forecast,sign

PRIOR=(F(1,8),F(1,2),F(2))
FIXED=[0,85,170,51,204,15,240,255]
FILES=["OFFSPRING_PLAN.md","offspring_inputs.json","offspring_core.py","offspring_kernel.json",
       "offspring_step.hepta","offspring_fit.py","offspring_rules.py","offspring_score.py",
       "offspring_base.json","offspring_masks.json","reactive_credit.py","write_adjoint.py"]


def pin():
    return {k:digest(HERE/k) for k in FILES}


def load_table(root,name,stage):
    p=root/(name+"_"+stage+".json")
    same(digest(p),read("offspring_"+stage+".json")[name],"A/B cache")
    return json.loads(p.read_bytes())


def credit(x,truth,info,plan):
    radius,tau=plan["option"][1:]
    task=prepare(x,truth,info["b"],info["n"]-4,info["a"],radius,tau,plan["weights"])
    ix=indexed(task)
    metric=task.metric
    table=[[0,0,0] for _ in range(8)]
    stamps=[]
    slots=0
    for i in task.positions:
        v=x[i]
        m,z=task.memory[i-1],task.trace[i-1]
        idx=category(v,m,z,x[i-1],radius)
        score,shift,bound,_=ix[i]
        if abs(score)<=bound<<shift:
            score=replay(task,i)[0]
            slots+=len(task.x)-i
        useful=sign(score)
        nxt=tau*z+m
        projected=sign(nxt)*(abs(nxt)//(tau+1))
        preds=forecast(v,m,projected,metric.weights)
        changed=metric.residual(i,preds)[0]
        original=task.residual[i][0]
        first=sign(metric.factor*(changed**2-original**2)-2*metric.unit)
        tally=table[idx]
        tally[0]+=1
        tally[1]+=useful
        tally[2]+=first
        stamps.append([i,idx,useful,first])
    return dict(votes=table,observations=len(stamps),feedback=ident(stamps),fallback=slots,
                first_agree=sum(a*b>0 for _,_,a,b in stamps),
                helpful=sum(a>0 for _,_,a,_ in stamps),
                actions=ident(task.calendar[info["b"]:]))


def original(root):
    observed=read("write_result.json")["sources"]
    sources={}
    for key in inputs():
        x,truth,info=sample(root,key,"test")
        plan=read("event_lock.json")["sources"][key]["choices"]["event"]
        record=credit(x,truth,info,plan)
        ref=observed[key]["reactive"]
        same((record["observations"],record["first_agree"],record["helpful"]),
             (ref["n"],ref["first_agree"],ref["useful"]),"registered diagnostic")
        sources[key]=record
    return dict(batch="D",sources=sources,code=pin())


def propose(feedback,h,early=False):
    sums=[[F(0),F(0)] for _ in range(8)]
    for entry in feedback:
        for evidence in entry.values():
            size=evidence["observations"] or 1
            for j,(n,v,first) in enumerate(evidence["votes"]):
                sums[j][0]+=F(n,size)
                sums[j][1]+=F(first if early else v,size)
    rank=[v/(count+PRIOR[h]) for count,v in sums]
    order=sorted(range(8),key=lambda k:(rank[k],k))
    masks=[0]+[sum(1<<i for i in order[:j]) for j in (1,2,3,4,5,6,8)]
    same(len(set(masks)),8,"eight distinct masks")
    return dict(masks=masks,order=order,h=str(PRIOR[h]),ratios=list(map(str,rank)))


def pick(records,masks):
    best=min(masks,key=lambda k:F(records[k]["bill"]))
    return best


def lock(root,batch):
    history=read("offspring_D.json")
    same(history["code"],pin(),"fixed calculation")
    seen=[history["sources"]]
    h=1
    for k in WAVES[:WAVES.index(batch)]:
        wave=read("offspring_"+k+"_score.json")
        same(wave["code"],pin(),"unmodified scoring")
        seen.append(wave["feedback"])
        h=wave["next"]
    rules=dict(inherit=propose(seen,h),fixed=dict(masks=FIXED),
               early=propose(seen,h,True),frozen=propose(seen,1),
               reset=propose(seen[-1:],1))
    neighbors=[h]+[j for j in range(3) if abs(j-h)==1]
    for j in neighbors:
        rules["prior"+str(j)]=propose(seen,j)
    previous=WAVES.index(batch)
    if previous:
        prior=read("offspring_"+WAVES[previous-1]+"_lock.json")
        rules["previous"]=prior["rules"]["inherit"]
    selections={}
    for name,meta in INPUTS.items():
        if meta["batch"]!=batch:
            continue
        fitted=load_table(root,name,"base")
        cache=load_table(root,name,"masks")
        table=cache["candidates"]
        same(cache["digest"],ident(table),"full search")
        same(table[0]["prefix"],fitted["baseline"]["event"]["prefix"],"parent")
        selected={key:pick(table,v["masks"]) for key,v in rules.items()}
        selected["grid"]=pick(table,range(256))
        same(selected["inherit"],selected["prior"+str(h)],"inherited update")
        marginal={label:float(F(table[m]["bill"])-F(table[0]["bill"])) for label,m in selected.items()}
        if max(marginal.values())>0:
            raise ValueError("selection cannot lose to retention on B")
        selections[name]=dict(masks=selected,B_delta=marginal,
                              states={str(m):table[m]["states"] for m in sorted(set(selected.values())|{0})},
                              attempts=fitted["counts"],mask_calls=cache["counts"])
    same(len(selections),6,"wave")
    return dict(batch=batch,initial=h,candidates=neighbors,sources=selections,rules=rules,code=pin(),
                evidence=ident(seen),past_observations=sum(d["observations"] for r in seen for d in r.values()))


if __name__=="__main__":
    batch=sys.argv[1]
    root=Path(sys.argv[2]).resolve()
    record=original(root) if batch=="D" else lock(root,batch)
    print(json.dumps(record,sort_keys=True,indent=2))
