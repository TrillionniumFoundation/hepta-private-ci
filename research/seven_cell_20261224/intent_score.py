"""Publish aggregate held-task performance only. Verify no raw prompts leave the runner."""
from collections import Counter,defaultdict
from pathlib import Path
import sys
import numpy as np

from batch_fit import COPY,fit as base_fit
from batch_native import Expand
from batch_score import LOCK as PRIOR,metrics
from intent_fit import PLAN,DOMAINS,TEACHERS,MISSING,VIEWS,Pair,data,fit,candidates
from room_data import check,digest,encode
from site_data import HERE,read

LOCK="7d140f7b658df7d6e4428a9730106234cea145f6960009bfb35f59fa3eb9c2e6"
RULES=("strict","zero","always","one","reuse")


def ordinary(rows,model):
    names,w=model["shape"]
    idx=[i for i,t in enumerate(names) if len(t)<=1]
    scores=np.array([r.x for r in rows],dtype=np.int64)@w[:,idx]
    return [names[idx[int(s.argmax())]] if (s==s.max()).sum()==1 else None for s in scores]


def deliver(d,rows,support,gate,base,api):
    out=[]
    for row,(score,key),fallback in zip(rows,support,base,strict=True):
        if score<=gate:
            out.append(fallback)
        else:
            y=api.expand(d,row.n) if key==COPY else key
            check(len(y)>1,"legal proposal")
            out.append(y)
    return out


def ceilings(rows,features,proposals):
    grouped=defaultdict(Counter)
    for s,x in zip(rows,features,strict=True):
        grouped[x][s.y,s.prior]+=1
    out={}
    for name,phase in (("first",0),("later",1)):
        total=0
        for counts in grouped.values():
            if any(len(y)<=1 for y,p in counts):
                continue
            total+=max((n for (y,p),n in counts.items() if p==phase),default=0)
        out[name]=total
    # Use the same unique winning multi-call templates, learning no new order.
    threshold=max([MISSING]+[v for (v,k),s in zip(proposals,rows,strict=True) if len(s.y)<2])
    out["held_negative_max"]=threshold
    return out


def assess(d,train,model,record,root,api,expand):
    name=DOMAINS[d]
    train_rows,train_views=train
    rows,views,meta=data(root,d,False)
    base=ordinary(rows,model)
    seen=set(model["shape"][0])
    single=metrics(rows,base,seen)
    check(single==read(HERE/"batch_scores.json")["domains"][name]["pooled"]["single"],"same fallback")
    result={}
    for key in VIEWS:
        props,one,_,size=candidates(d,train_rows,rows,train_views[key],views[key],api,False)
        cfg=record["views"][key]
        controls=dict(strict=(props,cfg["cut"]),zero=(props,0),always=(props,MISSING),
                      one=(one,0),reuse=(props,cfg["reuse"]))
        check(tuple(controls)==RULES,"all rules")
        table={}
        for rule,(choices,gate) in controls.items():
            decisions=deliver(d,rows,choices,gate,base,expand)
            table[rule]=metrics(rows,decisions,seen)
        bound=ceilings(rows,views[key],props)
        oracle=deliver(d,rows,props,bound["held_negative_max"],base,expand)
        diag=metrics(rows,oracle,seen)
        check(diag["false"]==0,"strict comparison")
        bound.update(threshold_first=diag["first_hit"],threshold_later=diag["later_hit"])
        result[key]=dict(diagnostics=bound,arms=table,comparisons=size["comparisons"])
    return dict(held=meta,views=result)


def run(root,libs):
    base,prior=base_fit(root)
    trained,lock=fit(root,libs)
    check(digest(encode(prior))==PRIOR and digest(encode(lock))==LOCK and
          lock==read(HERE/"intent_lock.json"),"frozen archive and calibration")
    api=Pair(libs)
    expand=Expand(libs)
    tests={name:assess(d,trained[d],base[name],lock["domains"][name],root,api,expand)
           for d,name in enumerate(DOMAINS)}
    return dict(plan=PLAN,lock=LOCK,domains=tests,native=api.report(),expand=expand.report())


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(*map(Path,sys.argv[1:]))))
