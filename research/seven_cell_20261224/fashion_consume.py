"""Separate C decision freeze, cold consumers and paired all-outcome evaluator."""
import json
import math
from pathlib import Path
import sys

import numpy as np

from fashion import Engine, chain, cutoff, features, load, original, pin, save, threshold
from writers import PRICE, ensure, identity

G2 = "439d71c69056868857639aeac7e4aa5332b2a214a576a49f7f909070072e68ce"
COUNT = 40000


def arms(root):
    one,_,_ = chain(root,1)
    two,key,records = chain(root,2)
    ensure(key==G2,"frozen pre-test state")
    x,y = [np.array(r["training_sums"]) for r in records]
    p1,p2 = [np.array(r["proposal"]) for r in records]
    ensure(identity(cutoff(x))==identity(p1),"G1 training")
    tables = dict(source=original(),g1=one,g2=two,proposal1=p1,proposal2=p2,
                  never=threshold([0]*4),always=threshold([7]*4),cutoff2=cutoff(y),
                  pooled2=cutoff(y,True),cumulative=cutoff(x+y))
    charges = {k:0 for k in tables}
    a,b = [r["execution"]["full"] for r in records]
    charges.update(g1=a,g2=a+b,proposal1=2048,proposal2=2048,cutoff2=2048,
                   pooled2=2048,cumulative=4096)
    return tables,charges


def take_actions(engine,images,tables,names):
    cheap = np.stack([engine.read(images,np.full(len(images),i)) for i in range(4)])
    view = np.broadcast_to(np.arange(4)[:,None],cheap.shape)
    top,labels = features(cheap)
    decisions = {k:engine.gate(tables[k],view.ravel(),top.ravel(),labels.ravel()).reshape(cheap.shape)
                 for k in names}
    return cheap,decisions


def freeze(data,libs,root):
    tables,charges = arms(root)
    engine = Engine(data,libs)
    images = load(data,"t10k-images-idx3",engine.digest)
    cheap,actions = take_actions(engine,images,tables,tables)
    ensure(engine.full==0 and engine.cheap==COUNT,"no paid C access")
    return dict(root=G2,inputs=engine.digest,cheap=identity(cheap),execution=engine.statistics(),
                fees_in_reads=charges,table={k:identity(v) for k,v in tables.items()},
                actions={k:identity(v) for k,v in actions.items()},
                planned_purchases={k:int((v>0).sum()) for k,v in actions.items()})


def begin(data,libs,root,key,serving):
    receipt = json.loads((root/"actions.json").read_bytes())
    tables,charges = arms(root)
    ensure(pin(receipt)==key and receipt["root"]==G2 and receipt["fees_in_reads"]==charges,"freeze pin")
    engine = Engine(data,libs)
    images = load(data,"t10k-images-idx3",engine.digest)
    ensure(engine.digest==receipt["inputs"],"inputs")
    names = ["g2"] if serving else tables.keys()
    cheap,actions = take_actions(engine,images,tables,names)
    ensure(identity(cheap)==receipt["cheap"],"cheap view")
    for k in names:
        ensure(identity(actions[k])==receipt["actions"][k] and identity(tables[k])==receipt["table"][k]
               and int((actions[k]>0).sum())==receipt["planned_purchases"][k],"frozen decisions")
    return engine,images,cheap,actions,charges


def serve(data,libs,root,key):
    engine,images,cheap,actions,_ = begin(data,libs,root,key,True)
    gate = actions["g2"]
    outgoing = cheap.copy()
    log = []
    for v,req in enumerate(gate):
        for start in range(0,len(req),4096):
            sub = req[start:start+4096]
            cursor = 0
            ids = []
            for i,r in enumerate(sub):
                previous = cursor
                cursor = engine.debit(previous,i,r,len(sub))
                if cursor-previous==8193:
                    ids.append(i+start)
            ensure(cursor==len(sub)*8192+len(ids),"page settlement")
            log.append([v,start,cursor])
            if ids:
                outgoing[v,ids] = engine.read(images[ids])
    ensure(engine.claims==COUNT and engine.full==int((gate>0).sum()),"actual purchases")
    y = load(data,"t10k-labels-idx1",engine.digest)
    billed = np.stack([engine.roles.score(o,y) for o in outgoing])+PRICE*(gate>0)
    return dict(root=G2,actions=key,page_digest=pin(log),outgoing=identity(outgoing),
                score_digest=identity(billed),sum_units=int(billed.sum()),execution=engine.statistics(),
                inputs=engine.digest)


def compare(bills,fees,new,old):
    gap = bills[new]-bills[old]
    clusters = gap.mean(axis=0)/98
    raw = float(clusters.mean())
    se = float(clusters.std(ddof=1)/math.sqrt(len(clusters)))
    overhead = PRICE*(fees[new]-fees[old])
    adjusted = raw+overhead/(98*COUNT)
    break_even = None
    if gap.sum()<0:
        break_even = max(0,(overhead*COUNT)//int(-gap.sum())+1)
    return dict(new=new,old=old,mean=raw,se=se,extra_units=overhead,charged_mean=adjusted,
                charged_upper=adjusted+3*se,charged_lower=adjusted-3*se,
                first_profitable_horizon_if_raw_better=break_even,
                wins=int((clusters<0).sum()),losses=int((clusters>0).sum()),
                ties=int((clusters==0).sum()))


def audit(data,libs,root,key):
    consumers = [json.loads((root/f"cold{i}.json").read_bytes()) for i in (1,2)]
    ensure(consumers[0]==consumers[1] and consumers[0]["actions"]==key,"cold replay")
    engine,images,cheap,gates,fees = begin(data,libs,root,key,False)
    full = engine.read(images)
    y = load(data,"t10k-labels-idx1",engine.digest)
    low = np.stack([engine.roles.score(o,y) for o in cheap])
    high = engine.roles.score(full,y)
    bills = {k:np.where(a>0,high+PRICE,low) for k,a in gates.items()}
    outgoing = np.where(gates["g2"]>0,full,cheap)
    cold = consumers[0]
    ensure(identity(outgoing)==cold["outgoing"] and identity(bills["g2"])==cold["score_digest"]
           and int(bills["g2"].sum())==cold["sum_units"] and cold["inputs"]==engine.digest,
           "audit actual purchases")
    primary = [compare(bills,fees,"g1","source"),compare(bills,fees,"g2","g1")]
    primary += [compare(bills,fees,"g2",arm) for arm in ("cutoff2","pooled2","cumulative")]
    secondary = [compare(bills,fees,"g2",arm) for arm in
                 ("source","proposal1","proposal2","always","never")]
    summary = {arm:dict(sum_units=int(value.sum()),mean=float(value.mean()/98),
                        charged=float((value.sum()+fees[arm]*PRICE)/(COUNT*98)),
                        by_view=(value.mean(axis=1)/98).tolist(),
                        purchases=int((gates[arm]>0).sum()),preparation_reads=fees[arm])
               for arm,value in bills.items()}
    return dict(primary=primary,secondary=secondary,scores=summary,root=G2,
                meets_rule=all(row["charged_upper"]<0 for row in primary),
                cold_pair=pin(cold),full_audit=engine.statistics(),examples=len(y),
                decisions=COUNT,inputs=engine.digest)


if __name__=="__main__":
    mode = sys.argv[1]
    args = tuple(map(Path,sys.argv[2:5]))
    if mode=="freeze":
        output = freeze(*args)
        name = "actions"
    else:
        ensure(mode in ("cold1","cold2","audit"),"mode")
        output = (audit if mode=="audit" else serve)(*args,sys.argv[5])
        name = mode
    save(args[2]/(name+".json"),output)
    print(name,pin(output))
