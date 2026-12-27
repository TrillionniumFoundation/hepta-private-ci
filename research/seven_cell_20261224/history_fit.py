"""Apply the cardinality state before ranking evidence from distinct training owners."""

from dataclasses import dataclass
from pathlib import Path
import json
import sys

from batch_view import (Sample,project,TEACHERS,DOMAINS,LISTS,panel)
from history_native import State,stream
from intent_fit import requests,Pair,Q,MISSING
from repeat_fit import key_inputs
from repeat_view import expanded,prefix
from room_data import check,digest,encode
from site_data import HERE,read

PLAN="a245447536777690fceec200147cdbdf61705682"


@dataclass
class Event:
    r:Sample
    recent:frozenset
    wide:frozenset
    fields:dict
    live:int


def events(folder,d,sources,training,api):
    files=read(HERE/"batch_inputs.json")
    domain=DOMAINS[d]
    result=[]
    roster=None
    for source in sources:
        name,=[k for k in files if k.startswith(source+"-") and "_"+domain+"_" in k]
        raw=(folder/name).read_bytes()
        check(len(raw)<=32*1024**2 and digest(raw)==files[name],"episode hash")
        sims=json.loads(raw)["simulations"]
        def task(ep):
            return digest(f"cell-v1/{domain}/{ep['task_id']}".encode())
        keys={(task(ep),ep["trial"]) for ep in sims}
        ids=sorted({t for t,_ in keys})
        check(len(keys)==len(sims)==len(ids)*4 and
              all(sum(int(t==owner) for t,j in keys)==4 for owner in ids),"task trials")
        split=len(ids)*2//3
        keep=set(ids[:split] if training else ids[split:])
        check(roster is None or roster==keep,"roster")
        roster=keep
        for ep in sims:
            if task(ep) not in keep or (training and ep["reward_info"]["reward"]!=1):
                continue
            messages=ep["messages"]
            rows=project(d,messages)[0]
            for data,(words,_),(t,u,prior),n in zip(rows,requests(messages),prefix(messages),
                                                       stream(api,d,messages),strict=True):
                r=Sample(*data,task(ep),source,ep["trial"])
                recent=frozenset({"s"+str(i) for i,b in enumerate(r.x) if b}|{"l"+w for w in words})
                wide=expanded(recent,t,u,"LT")
                check(not n or n==prior[LISTS[d]],"active matches history")
                result.append(Event(r,recent,wide,prior,n))
    if sources==TEACHERS:
        check([e.r for e in result]==panel(folder,d,training)[0],"same public records")
    return result,digest(encode(sorted(roster)))


def label(d,e):
    return bool(e.live and (d+5,)*e.live==e.r.y)


def library(d,records):
    ids={name:i for i,name in enumerate(sorted({e.r.task for e in records}))}
    check(len(ids)<128,"id capacity")
    return [(ids[e.r.task],e.r.task,e.wide,label(d,e)) for e in records if e.live]


def support(db,event,api):
    if not event.live:
        return MISSING,0,0
    yes={}
    no=-1
    work=0
    for j,key,feat,pos in db:
        if event.r.task==key:
            continue
        work+=1
        shared=len(event.wide&feat)
        union=len(feat)+len(event.wide)-shared
        sim=(2*shared*Q+union)//(2*union)
        if pos:
            yes[j]=max(sim,yes.get(j,-1))
        else:
            no=max(no,sim)
    if len(yes)<2 or no<0:
        return MISSING,work,len(yes)
    (a,i),(b,j)=sorted(((s,i) for i,s in yes.items()),key=lambda t:(-t[0],t[1]))[:2]
    return api.call(a,b,no,i,j),work,len(yes)


def training(d,records,db,api):
    rows=[]
    for e in records:
        if e.live:
            s,c,n=support(db,e,api)
            rows.append((s,c,n,label(d,e)))
    threshold=max([0]+[s for s,_,_,y in rows if not y])
    proposed=sum(s>threshold for s,_,_,y in rows)
    check(all(y for s,_,_,y in rows if s>threshold),"fit errors")
    return dict(total=len(records),eligible=len(rows),targets=sum(int(y) for *_,y in rows),
                positive_tasks=len({e.r.task for e in records if label(d,e)}),
                comparable=sum(s>MISSING for s,*_ in rows),work=sum(c for _,c,_,_ in rows),
                trace=digest(encode(rows)),threshold=threshold,proposed=proposed)


def fit(folder,lib):
    machine=State(lib)
    api=Pair(lib)
    result={}
    for d,domain in enumerate(DOMAINS):
        records,scope=events(folder,d,TEACHERS,True,machine)
        db=library(d,records)
        result[domain]=dict(**training(d,records,db,api),roster=scope)
    return dict(plan=PLAN,domains=result,life=machine.stats(),pair=api.report(),
            inputs=key_inputs(["history_fit.py","history_native.py","history_build.json","intent_lock.json",
                               "intent_fit.py","repeat_view.py","batch_inputs.json","batch_view.py"]))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(fit(*map(Path,sys.argv[1:]))))
