"""Fit and freeze all C maps using the exact released GEPA trace. Never opens C."""
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
import sys

from fremont_daily import NAMES,IMAGE,engine,optimize,recover
from lineage_rule import BASE,EMPTY,blocks,center,choose,fit,inputs,output,predict,table,update
from lineage_source import GEN,SITES,check,digest,events,show,wire

HERE=Path(__file__).resolve().parent


def coverage(part):
    return {p:[len(r) for r in days] for p,days in part.items()}


def good(card):
    return all(min(x)>0 and sum(x)>=(252 if k=="A" else 378) for k,x in card.items())


def complete(model,sets):
    keys=product(range(24),range(2),range(2),range(2))
    data={n:[] for n in [*sets,"hard","Jeffreys"]}
    for v in keys:
        for key,val in output(predict(model,v),v[2],v[3],sets).items():
            data[key].append(val)
    return {n:digest(q) for n,q in data.items()}


def trace_cost(blocks,trace):
    visits=Counter(i for _,idx,_ in trace for i in idx)
    sizes=[len(b) for b in blocks]
    check(set(visits)==set(range(10)))
    return dict(calls=sum(visits.values()),labels=sum(sizes),
                reads=sum(n*visits[i] for i,n in enumerate(sizes)),
                counts=[visits[i] for i in range(10)],sizes=sizes)


def fit_case(module,phases,prior,state,first):
    card=coverage(phases)
    check(list(card)==["A","B"])
    common=dict(counts=card,complete=good(card),input=digest(phases))
    model=fit(phases["A"])
    queries=blocks(inputs(model,phases["B"]))
    if not all(queries):
        return dict(**common,empty=True),first,state
    names=tuple(NAMES)
    def measure(name,i):
        j=names.index(name)
        return sum((p[j]-1024*y)**2 for p,y in queries[i])
    chosen,actual=optimize(module,2026,names[0],measure,"E")
    check(chosen==actual["external"])
    order,panel=recover(names[0],actual["trace"],actual["moves"])
    check(order==actual["accepted"] and panel==actual["panel"])
    check(all(measure(k,i)==q for k,ix,row in actual["trace"] for i,q in zip(ix,row,strict=True)))
    train,valid=table(actual,queries,names)
    selection=update(state,prior,train,valid,actual,names)
    maps=complete(model,selection["used"])
    if first is None:
        first=(model,train,valid)
    recall=None
    if first is not None:
        old,a,b=first
        cases={k:choose(a,b,v) for k,v in (("new",selection["center"]),("previous",prior))}
        restore={k:x["used"] for k,x in cases.items()}
        recall=dict(arms=cases,used=restore,maps=complete(old,restore))
    return dict(**common,empty=False,gepa=actual,paid=trace_cost(queries,actual["trace"]),
                train=train,valid=valid,selection=selection,maps=maps,retention=recall),first,selection["state"]


def freeze(folder,wheel):
    data=show(folder,"AB")
    module=engine(wheel)
    track={}
    for site in SITES:
        track[site]=[]
        state=EMPTY
        prior=BASE
        first=None
        for g in GEN:
            phases=events(folder,site,g)
            item,anchor,after=fit_case(module,phases,prior,state,first)
            if g==1:
                first=anchor
            if g!=1 and first is None:
                item["retention"]=None
            prior=center(state)
            state=after
            track[site].append(item)
    pins={p:sha256((HERE/(p+".py")).read_bytes()).hexdigest() for p in
          ("lineage_source","lineage_rule","lineage_lock","fremont_daily","fremont_reference")}
    return dict(modules=pins,wheel=IMAGE,names=NAMES,manifest=data,track=track)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(freeze(*map(Path,sys.argv[1:]))))
