"""Measure incremental reach and the exact attainable frontier for list-backed ACT proposals."""
from collections import Counter,defaultdict
from pathlib import Path
import sys

from batch_fit import COPY
from history_fit import (State,Pair,TEACHERS,events,DOMAINS,LISTS,MISSING,key_inputs,library,support,
                         check,digest,encode,HERE,read)
from intent_fit import candidates
from repeat_fit import repeatable
from repeat_view import direct


def existing(d,train,held,api):
    locked=read(HERE/"intent_lock.json")["domains"][DOMAINS[d]]["views"]["L"]["cut"]
    args=([e.r for e in train],[e.r for e in held],[e.recent for e in train],[e.recent for e in held])
    pairs=candidates(d,*args,api,False)[0]
    preds=[]
    for e,(score,templ) in zip(held,pairs,strict=True):
        guess=()
        if score>locked:
            guess=(d+5,)*e.r.n if templ==COPY else templ
            if repeatable(guess):
                guess=(guess[0],)*direct(d,guess[0],e.fields,len(guess))
            check(len(guess)>=2,"existing")
        preds.append(guess)
    return preds


def frontier(scores):
    groups=defaultdict(Counter)
    for s,ok in scores:
        if s!=MISSING:
            groups[s][ok]+=1
    result={}
    for budget in (0,1):
        errors=hits=0
        for s in sorted(groups,reverse=True):
            if errors+groups[s][False]>budget:
                break
            hits+=groups[s][True]
            errors+=groups[s][False]
        result[str(budget)]=dict(hits=hits,errors=errors)
        ordered=sorted((s for s,k in scores if not k and s!=MISSING),reverse=True)
        cut=ordered[budget] if len(ordered)>budget else MISSING
        check(hits==sum(ok and s>cut for s,ok in scores),"order statistic")
    return result


def metrics(seq,idx):
    hist=Counter()
    owners=set()
    wins=set()
    faults=set()
    for i in idx:
        e,pred,_=seq[i]
        if not pred:
            continue
        check(len(pred)>=2,"only multiple")
        r=e.r
        ok=pred==r.y
        hist.update(dict(proposed=1,hits=int(ok),errors=int(not ok),false=int(len(r.y)<2),
                         incorrect_multi=int(not ok and len(r.y)>1),first=int(ok and not r.prior)))
        owners.add(r.task)
        (wins if ok else faults).add(r.task)
    return dict(**{k:hist[k] for k in ("proposed","hits","errors","false","incorrect_multi","first")},
                owners=len(owners),winners=len(wins),losers=len(faults))


def section(records,idx):
    def arm(key):
        return metrics([(e,m[key],s) for e,m,s in records],idx)
    def ceiling(added):
        return frontier([(s,m["live"]==e.r.y) for i in idx for e,m,s in [records[i]]
                         if e.live and (not added or not m["existing"])])
    overlap=Counter()
    for i in idx:
        e,m,s=records[i]
        if m["existing"] and m["trained"]:
            overlap.update(dict(total=1,conflict=int(m["trained"]!=m["existing"]),
                                training_wrong=int(m["trained"]!=e.r.y)))
    stats={name:arm(name) for name in records[0][1]}
    for label in ("proposed","hits","errors","first","false","incorrect_multi"):
        check(stats["combined"][label]==stats["existing"][label]+stats["additional"][label],
              "disjoint additions")
    return dict(steps=len(idx),multi=sum(len(records[i][0].r.y)>1 for i in idx),
                owners=len({records[i][0].r.task for i in idx}),arms=stats,overlap=dict(overlap),
                all_frontier=ceiling(False),delta_frontier=ceiling(True))


def compare(d,domain,held,old,db,api,threshold,sources):
    def copy(n):
        return (d+5,)*n if 2<=n<=12 else ()
    seq=[]
    work=0
    for e,prev in zip(held,old,strict=True):
        score,steps,_=support(db,e,api)
        work+=steps
        live=copy(e.live)
        vote=live if score>threshold else ()
        arms=dict(existing=prev,trained=vote,additional=() if prev else vote,combined=prev or vote,
                  zero=live if score>0 else (),supported=live if score>MISSING else (),
                  live=live,any_history=copy(e.fields.get(LISTS[d],0)),immediate=copy(e.r.n))
        seq.append((e,arms,score))
    per_source={s:section(seq,[i for i,e in enumerate(held) if e.r.source==s]) for s in sources}
    total=section(seq,list(range(len(held))))
    if sources==TEACHERS:
        control=read(HERE/"repeat_scores.json")["domains"][domain]["proposals"]["models"]["direct"]
        check(total["arms"]["existing"]["hits"]==control["exact"] and
              total["arms"]["existing"]["errors"]==0,"preserve observed L")
    return dict(total=total,sources=per_source,work=work,
                trace=digest(encode([(m,s) for e,m,s in seq])))


def run(folder,other,lib):
    lock=read(HERE/"history_lock.json")
    check(lock["inputs"]==key_inputs(lock["inputs"]),"fit source")
    state=State(lib)
    margins=Pair(lib)
    previous=Pair(lib)
    result={}
    for d,name in enumerate(DOMAINS):
        train,scope=events(folder,d,TEACHERS,True,state)
        fit=lock["domains"][name]
        check(scope==fit["roster"],"training")
        db=library(d,train)
        panels={}
        for label,files,teachers in (("reference",folder,TEACHERS),("transfer",other,("o4",))):
            held,roster=events(files,d,teachers,False,state)
            check(roster==read(HERE/"intent_scores.json")["domains"][name]["held"]["roster"],
                  "third teacher same tasks")
            old=existing(d,train,held,previous)
            panels[label]=compare(d,name,held,old,db,margins,fit["threshold"],teachers)
        result[name]=panels
    return dict(fit="d5932ac3d6d7c8104bc52d7a356490f09c1324e9",domains=result,
                previous=previous.report(),pair=margins.report(),life=state.stats(),
                lock=digest((HERE/"history_lock.json").read_bytes()))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(*map(Path,sys.argv[1:]))))
