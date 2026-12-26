"""Keep the exact L triggers and methods. The known-first-method diagnostic is separate."""
from collections import Counter,defaultdict
from fractions import Fraction
from pathlib import Path
import sys

from batch_fit import COPY
from intent_fit import candidates,Pair
from repeat_view import direct
from repeat_fit import (observations,dictionary,expanded,decide,ballot,check,digest,encode,Vote,
                        key_inputs,repeatable,DOMAINS,HERE)
from site_data import read

COMMIT="5133dd5682221f8a34cab5bc4d2d19447b9cb74b"


def records(d,train,held,queries,spec,api):
    rows,recent,ctx,_=held
    table=dictionary(train,spec["view"])
    for i,method,old in queries:
        owner=rows[i].task
        t,u,prior=ctx[i]
        features=expanded(recent[i],t,u,spec["view"])
        votes,stats=ballot(table,owner,method,features)
        n=decide(api,votes,spec["k"],spec["kind"])
        bins=Counter(k for _,_,k in table.get(method,()))
        mode=min(bins,key=lambda k:(-bins[k],k)) if bins else 2
        pred=dict(learned=n,two=2,mode=mode)
        if old is not None:
            pred.update(original=old,direct=direct(d,method,prior,old))
        yield i,owner,method,features,pred,stats


def aggregate(rows,seq):
    totals=Counter()
    work=Counter()
    models=defaultdict(Counter)
    per=defaultdict(Counter)
    ceiling=defaultdict(Counter)
    support=Counter()
    stream=[]
    for i,owner,method,features,pred,cost in seq:
        y=rows[i].y
        valid=repeatable(y) and y[0]==method
        group=method,features
        work.update(cost)
        if valid:
            ceiling[group][len(y)]+=1
        support[owner]+=1
        single=len(set(y))==1
        totals.update(dict(rows=1,multiple=int(len(y)>1),same=int(single),mixed=int(not single),
                           available=int(valid),unavailable=int(not valid),first_needed=int(not rows[i].prior)))
        actual={k:(method,)*n==y for k,n in pred.items()}
        stream.append((i,method,pred,actual))
        for k,n in pred.items():
            hit=actual[k]
            per[k][owner]+=int(hit)
            models[k].update(dict(exact=int(hit),absolute=abs(len(y)-n),over=int(n>len(y)),
                           under=int(n<len(y)),first=int(hit and not rows[i].prior),
                           unsupported_hits=int(hit and cost["unsupported"]>0),
                           broken=int(not hit and actual.get("original",False)),
                           gained=int(hit and "original" in pred and not actual["original"])))
    for k,bins in per.items():
        ref=per.get("original",bins)
        models[k].update(dict(tasks=sum(v>0 for v in bins.values()),
                              task_up=sum(bins[t]>ref[t] for t in support),
                              task_down=sum(bins[t]<ref[t] for t in support)))
    result={k:dict(**v,macro=str(sum(Fraction(per[k][t],support[t]) for t in support)/len(support)))
            for k,v in models.items()}
    return dict(totals=dict(**totals,tasks=len(support)),cost=dict(work),models=result,
                ceiling=dict(known_groups=len(ceiling),conflicts=sum(len(c)>1 for c in ceiling.values()),
                             best=sum(max(c.values()) for c in ceiling.values())),
                digest=digest(encode(stream)))


def run(root,lib,lock):
    check(lock==read(HERE/"repeat_lock.json") and lock["inputs"]==key_inputs(lock["inputs"]),"lock")
    original=read(HERE/"intent_mismatch.json")
    t=read(HERE/"intent_lock.json")
    api=Vote(lib)
    pair=Pair(lib)
    result={}
    for d,name in enumerate(DOMAINS):
        spec=lock["domains"][name]["selected"]
        train=observations(root,d,True)
        held=observations(root,d,False)
        rows=held[0]
        check(not {r.task for r in train[0]}&{r.task for r in rows},"task split")
        options=candidates(d,train[0],rows,train[1],held[1],pair,False)[0]
        cut=t["domains"][name]["views"]["L"]["cut"]
        selected=[]
        for i,(score,templ) in enumerate(options):
            if score<=cut:
                continue
            guess=(d+5,)*rows[i].n if templ==COPY else templ
            check(repeatable(guess),"ineligible L proposal")
            selected.append((i,guess[0],len(guess)))
        proposals=list(records(d,train,held,selected,spec,api))
        strict=aggregate(rows,proposals)
        known=original[name]
        check(strict["models"]["original"]["exact"]==known["exact"] and
              len(selected)==known["declared"] and strict["totals"]["tasks"]==known["distinct_tasks"]
              and strict["totals"]["multiple"]==known["detected"],"original proposal totals")
        # Privileged analysis after evaluating ALL fixed decisions.
        diagnostic=[(i,r.y[0],None) for i,r in enumerate(rows) if len(r.y)>1]
        cond=list(records(d,train,held,diagnostic,spec,api))
        same=[x for x in cond if len(set(rows[x[0]].y))==1]
        mixed=[x for x in cond if len(set(rows[x[0]].y))>1]
        result[name]=dict(proposals=strict,known_method=dict(all=aggregate(rows,cond),
                          same=aggregate(rows,same),mixed=aggregate(rows,mixed)),steps=len(rows))
    return dict(domains=result,counts=api.stats(),pair=pair.report(),commit=COMMIT,
                lock=digest((HERE/"repeat_lock.json").read_bytes()))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(*map(Path,sys.argv[1:]),read(HERE/"repeat_lock.json"))))
