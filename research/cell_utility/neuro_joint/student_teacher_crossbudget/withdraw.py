"""Verify whole-source deletion as a member of the menu, and account for all retained subsets."""
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path
from hashlib import sha256
import sys
import json
import gzip

import numpy as np
from .replay import (HERE,LEGACY,INTENTS,TEACHERS,RANK,PARTS,MODES,WIDTH,clock,key,charges,
                     hash_file,require)
from .score import ORDER,NAMES,MINOR,rebuild
from ..student_teacher_crossstream.audit import source,positions
from ..student_teacher_crossshare.removal import FIXED,shapley

INDICES={x:i for i,x in enumerate(ORDER)}


def variants(subject):
    arm,lvl,parts,rule=key(subject)
    require(all(parts))
    return [INDICES[(arm,lvl,tuple(x if m&(1<<t) else 0 for t,x in enumerate(parts)),rule)]
            for m in range(1,8)]


def requests(prices):
    for case,answer in prices.items():
        mode,history,order,domain=case.split("/")
        axes=list(product(INTENTS if domain=="each" else (domain,),RANK if order=="both" else (order,)))
        for style in ("any","strict"):
            item=answer[style]
            if item:
                yield case+"/"+style,[(mode,o,history,d) for d,o in axes],item["index"],item["price"],F(item["margin"])
    for mode,order,hist,domain in product(MODES,RANK,PARTS,FIXED):
        cfg,price=FIXED[domain]
        yield "/".join((mode,hist,order,domain,"prior-example")),[(mode,order,hist,domain)],INDICES[cfg],price,None


def extraction(repo,path,columns):
    model,order=source(repo)
    labels=[positions(model[t]) for t in TEACHERS]
    entries=sorted(columns)
    addr=np.asarray(entries,dtype=np.intp)//8
    offsets=np.asarray(entries,dtype=np.intp)%8
    members={idx:t for t,idx in enumerate(entries)}
    triplets={x:[members[x],*[members[variants(x)[m-1]] for m in (6,5,3)]] for x in columns if all(key(x)[2])}
    candidates=sorted(triplets)
    full=np.array([triplets[t][0] for t in candidates])
    minus=np.array([triplets[t][1:] for t in candidates])
    data={}
    digest=sha256(b"CBU1")
    with gzip.open(path,"rb") as tape:
        require(tape.read(4)==b"CBU1")
        for mode in MODES:
            for direction in RANK:
                for domain in INTENTS:
                    counter=np.zeros((2,4,len(entries)),dtype=np.int64)
                    joint=np.zeros((2,4,len(candidates),3),dtype=np.int64)
                    for uids,_ in order[domain][::1 if direction=="forward" else -1]:
                        digest.update(tape.read(1))
                        y=np.array([action for uid in uids for lane in labels for _,action in lane[mode,uid]])
                        raw=tape.read(len(y)*WIDTH*2)
                        digest.update(raw)
                        chunk=np.frombuffer(raw,dtype=np.uint8).reshape(len(y),2,WIDTH)
                        chosen=((chunk[:,:,addr]>>offsets)&1).astype(np.uint8)
                        for k in range(4):
                            batch=chosen[y==k]
                            if len(batch):
                                counter[:,k]+=batch.sum(axis=0,dtype=np.int64)
                                both=batch[:,:,full,None]&batch[:,:,minus]
                                joint[:,k]+=both.sum(axis=0,dtype=np.int64)
                    for j,part in enumerate(PARTS):
                        data[mode,direction,part,domain]=counter[j],joint[j]
                for part in PARTS:
                    data[mode,direction,part,"all"]=tuple(sum(data[mode,direction,part,d][j] for d in INTENTS)
                                                            for j in (0,1))
        require(not tape.read(1))
    require(digest.hexdigest()==json.loads((HERE/"actions.json").read_bytes())["digest"])
    return members,{x:t for t,x in enumerate(candidates)},data


def menus():
    prior=json.loads((LEGACY/"actions.json").read_bytes())["entries"]
    score=json.loads((HERE/"ledger.json").read_bytes())["groups"]
    data={}
    for m,o,s in product(MODES,RANK,PARTS):
        for d in INTENTS:
            gained,harm=rebuild(score["/".join((m,o,s,d))])
            cost=charges(prior["/".join((m,o,d))],s)
            data[m,o,s,d]=np.column_stack((gained,cost[:,:4],harm))
        data[m,o,s,"all"]=sum(data[m,o,s,d] for d in INTENTS)
    return data


def compare(full,table,pos,mult):
    gross=table[pos,0]
    own=F(int(gross))-sum(x*int(y) for x,y in zip(mult,table[pos,1:5]))
    den,fee=full
    rival=table[MINOR,0].astype(object)*den-table[MINOR,1:5]@fee
    winner=int(np.argmax(rival))
    return own-max(F(0),F(int(rival[winner]),den)),NAMES[MINOR[winner]] if rival[winner]>0 else "silent"


def inspect(table,prices,subject,data,schedule):
    from math import lcm
    p=list(map(F,prices))
    den=lcm(*(x.denominator for x in p))
    fee=np.asarray([int(x*den) for x in p],dtype=object)
    gap,rival=compare((den,fee),table,subject,p)
    selected=variants(subject)
    ix,refs,decisions=data
    totals,together=decisions[schedule]
    ids=[ix[q] for q in selected]
    counters=totals[:,ids]
    overlap=together[:,refs[subject]]
    group=table[selected]
    require(np.all(group[:,0]==4*counters[2:].sum(axis=0)-counters[:2].sum(axis=0)))
    invoice=np.vstack([np.zeros(4,dtype=np.int64),group[:,1:5]])
    value=[0,*map(int,group[:,0])]
    net=[F(x)-sum(F(int(a))*b for a,b in zip(row,p)) for x,row in zip(value,invoice)]
    extra=[]
    for t,missing in enumerate((6,5,3)):
        add=counters[:,6]-overlap[:,t]
        suppress=counters[:,missing-1]-overlap[:,t]
        require(min(add)>=0 and min(suppress)>=0)
        increment=add-suppress
        require(value[7]-value[missing]==4*sum(increment[2:])-sum(increment[:2]))
        require(np.all(invoice[7]>=invoice[missing]))
        require(value[7]-value[missing]>=net[7]-net[missing]>=gap)
        extra.append(dict(gained=add.tolist(),suppressed=suppress.tolist(),gross=value[7]-value[missing],
                          net=str(net[7]-net[missing])))
    return dict(gap=str(gap),baseline=rival,gross=value,net=list(map(str,net)),loads=invoice.tolist(),
                gross_shapley=shapley(value),net_shapley=shapley(net),deletion=extra,
                harm=int(group[-1,5]))


def run(repo,tape):
    answers=json.loads((HERE/"prices.json").read_bytes())["groups"]
    plans=list(requests(answers))
    columns={i for _,_,subject,_,_ in plans for i in variants(subject)}
    audit=extraction(repo,tape,columns)
    matrices=menus()
    output={}
    stats=Counter()
    for title,steps,subject,tariff,claimed in plans:
        scenes={}
        for schedule in steps:
            record=inspect(matrices[schedule],tariff,subject,audit,schedule)
            scenes["/".join(schedule)]=record
        margin=min(F(entry["gap"]) for entry in scenes.values())
        require(claimed is None or claimed==margin)
        if claimed is not None and margin>0:
            require(all(min(F(r["net"]) for r in entry["deletion"])>0 for entry in scenes.values()))
            stats["positive"]+=1
            stats["harm_free"]+=int(all(entry["harm"]==0 for entry in scenes.values()))
            stats["nonpositive_mean"]+=int(any(min(map(F,entry["net_shapley"]))<=0 for entry in scenes.values()))
        output[title]=dict(margin=str(margin),model=NAMES[subject],prices=list(map(str,tariff)),parts=scenes)
    return dict(portfolios=len(plans),distinct_columns=len(columns),counts=stats,results=output,
                hashes={f:hash_file(HERE/f) for f in ("ledger.json","prices.json","withdraw.py","test_withdraw.py")})


if __name__=="__main__":
    require(len(sys.argv)==4)
    before=clock()
    out=run(Path(sys.argv[2]),Path(sys.argv[3]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(dict(ns=[u-v for u,v in zip(clock(),before)])),file=f)
    print(json.dumps(out,sort_keys=True,separators=(",",":")))
