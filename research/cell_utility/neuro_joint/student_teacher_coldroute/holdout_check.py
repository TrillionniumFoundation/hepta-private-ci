"""Independent full replay of prefix accounting, train cut sets, gates and score receipts."""
from collections import Counter,defaultdict
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from random import Random
from struct import pack
from time import perf_counter_ns,process_time_ns
import json
import sys

from .commit import elapsed
from .judge import restore
from .native import executable,native
from .orders import draws,seed_for
from .routes import HERE,CASES,SIZES,valid,encode

FIELDS=("reads","packets","bindings","updates","writes","persistent")
MODES=("Z","Z+at","Z+past")


def rows(history,ids,case,name,heads,plans,index,native_masks):
    """No development reader or selector. Rebuild packed weights from unique purchases."""
    if heads==[-1,-1]:
        for idx,events in zip(ids,history,strict=True):
            yield (idx,0,-1,(),b"",(0,)*6,len(events),0,0)
        return
    prior=[[],[],[]]
    seen,roles,pool,split=set(),set(),set(),set()
    n=link=ready=reads=0
    side=None
    for position,(idx,events) in enumerate(zip(ids,history,strict=True)):
        count=len(events)
        if min(map(len,prior))<24:
            for h,t,_,y in events:
                prior[t].append((h,y,None))
            n+=count
            yield idx,0,-1,(),bytes(count),(0,2+position,0,0,0,0),count,0,0
            continue
        if side is None:
            mode,limit=CASES[case][5:7]
            left={"count":n>limit,"long":position>limit,"short":position<=limit}[mode]
            side=int(not left) if name=="old" else 0
            if name=="old":
                valid(side==plans[case]["sides"][index])
            q,k=divmod(heads[side],12)
            kind=k//2
        bins=defaultdict(lambda:[0]*6)
        z,base=0,1
        for t,size in enumerate(SIZES[q]):
            for p in range(1,2*size,2):
                j=p*len(prior[t])//(2*size)
                h,y,context=prior[t][j]
                bins[h][2*t+1-y]+=1
                z+=base*y
                reads+=1
                if (t,j) not in seen:
                    seen.add((t,j))
                    roles.add(h)
                    if context is not None:
                        link+=1
                        pool.add((h,sum(context[::2]),sum(context[1::2])))
                        split.add((h,context))
            base*=size+1
        for h,t,_,y in events:
            prior[t].append((h,y,tuple(bins[h])))
        ready+=count
        updates=(len(seen) if kind in (1,4,5) else 0)+(link if kind>=2 else 0)
        size=6144*int(kind>0)
        if kind in (1,4,5):
            size+=6*len(roles)
        if kind in (2,4,5):
            size+=7*len(pool)
        if kind in (3,5):
            size+=9*len(split)
        if kind>=2:
            size+=(7 if kind in (3,5) else 5)*ready
        units=(reads,position+2+5*reads,2*ready if kind>=2 else 0,updates,
               len(seen)*int(kind>0)+ready*int(kind>=2),size)
        bits=((native_masks[q][n:n+count]>>k)&1).astype("uint8").tobytes()
        profit=Counter()
        for b,(_,_,unit,y) in zip(bits,events,strict=True):
            if b:
                profit[unit]+=5*y-1
        loc=bits.find(b"\x01")
        prefix=tuple(h for h,*_ in events[:loc+1])
        yield idx,side,z,prefix,bits,units,count,sum(profit.values()),sum(x<0 for x in profit.values())
        n+=count


def key(record,mode):
    _,side,z,prefix,*_=record
    if mode=="Z":
        return side,z,()
    return side,z,prefix[-1:] if mode=="Z+at" else prefix


def packed(model,case,method,allowed):
    if model==[-1,-1] or method=="silent":
        return b""
    stat,limit=CASES[case][5:7]
    flag={"short":0,"long":1,"count":2}[stat]
    head=pack("<BBhhB",flag,limit,*model,0)
    if method=="all":
        return head+b"\xff"
    if not allowed:
        return head+b"\x00"
    out=head+bytes([{"Z":1,"Z+at":3,"Z+past":4}[method]])
    for side,choice in enumerate(model):
        section=sorted((z,q) for i,z,q in allowed if i==side)
        if method=="Z":
            if choice>=0:
                x,y,w=SIZES[choice//12]
                length=((x+1)*(y+1)*(w+1)+7)//8
                out+=sum(1<<z for z,_ in section).to_bytes(length,"little")
        else:
            out+=pack("<H",len(section))
            for z,q in section:
                out+=bytes([z])
                if method=="Z+past":
                    out+=pack("<H",len(q))
                out+=pack("<"+"H"*len(q),*q)
    return out


def pool_for(data,g,parity,mode,cost):
    items=[]
    for i,trace in enumerate(data):
        if i%2==parity:
            continue
        ranks=[r[0] for r in trace]
        j=ranks.index(g)
        selected=[k for k in range(len(ranks)) if k<j]
        if mode=="replace" and j:
            selected[-1]=j
        if mode=="repeat":
            selected=list(range(len(ranks)))
        if selected:
            cost.update(dict(zip(FIELDS,trace[selected[-1]][5],strict=True)))
        for k in selected:
            event=trace[k]
            if mode in ("strict","shuffle","seen"):
                valid(g not in ranks[:k+1])
            cost["groups"]+=1
            cost["query_rows"]+=event[6]
            if event[3]:
                items.append(event)
                if mode!="seen":
                    cost["supervised_rows"]+=event[6]
    cost["proposing"]+=len(items)
    labels=[(1,0) if mode=="seen" else row[7:9] for row in items]
    if mode=="shuffle":
        Random(0).shuffle(labels)
    return items,labels


def assess_inputs(items,labels,method):
    reward=Counter()
    unsafe=set()
    for row,(gross,neg) in zip(items,labels,strict=True):
        k=key(row,method)
        reward[k]+=gross
        if neg:
            unsafe.add(k)
    return {k for k,v in reward.items() if v>0}-unsafe,set(reward)


def verify(case,trace,recipe,expect):
    digest=sha256()
    receipts=defaultdict(Counter)
    prices=defaultdict(Counter)
    training=defaultdict(Counter)
    for parity in (0,1):
        for g in range(len(trace[0])):
            digest.update(bytes([parity,g]))
            queries=[]
            for records in trace[parity::2]:
                r=next(r for r in records if r[0]==g)
                _,side,z,prefix,y,bill,*_=r
                digest.update(pack("<BhH",side,z,len(prefix))+pack("<6I",*bill))
                digest.update(pack("<"+"H"*len(prefix),*prefix))
                digest.update(pack("<H",len(y))+y)
                queries.append(r)
            for mode in ("silent","all","strict","seen","shuffle","replace","repeat"):
                learned=mode not in ("silent","all")
                if learned:
                    items,labels=pool_for(trace,g,parity,mode,training[mode])
                for method in MODES if learned else [mode]:
                    tag=mode+"/"+method if learned else mode
                    legal,seen=assess_inputs(items,labels,method) if learned else (set(),set())
                    code=packed(recipe["heads"],case,method,legal)
                    digest.update(pack("<I",len(code))+code)
                    price=prices[tag]
                    if learned:
                        price["entries"]+=len(legal)
                    price["table_bytes"]+=len(code)
                    for r in queries:
                        _,_,_,prefix,ys,bill,_,reward,lost=r
                        if mode!="silent":
                            price.update(dict(zip(FIELDS,bill,strict=True)))
                            price["loaded"]+=len(code)
                        allow=covered=False
                        if prefix:
                            if learned:
                                signature=key(r,method)
                                allow,covered=signature in legal,signature in seen
                            else:
                                allow=covered=mode=="all"
                        digest.update(bytes([allow+2*covered]))
                        notified=ys.count(1) if allow else 0
                        hit=(notified+reward)//5 if allow else 0
                        price.update(tests=1,proposals=int(bool(prefix)),covered=int(covered),
                                     shown=int(allow),alerts=notified)
                        receipts[tag].update(groups=1,damage=lost*allow,harmed=int(lost>0 and allow),
                            gross=reward*allow,positive=int(reward>0 and allow),
                            hits=hit,errors=notified-hit)
    valid(digest.hexdigest()==recipe["actions"])
    valid(dict(prices)==recipe["fees"] and dict(training)==recipe["support"])
    _,_,col,p,s,*_=CASES[case]
    for tag,t in receipts.items():
        b=prices[tag]
        units=b["reads"] if col==2 else b["persistent"]+b["loaded"]
        ticks=s*t["gross"]-p*units
        t["ticks"]=ticks
        t["net"]=str(Fraction(ticks,s))
    valid(dict(receipts)==expect)
    return len(receipts)


def run(repo,out):
    binary=out/"holdout_verify"
    executable(binary)
    summary=(HERE/"holdout_score.json").read_bytes()
    scores=json.loads(summary)
    raw=(HERE/"holdout_actions.json").read_bytes()
    valid(scores["source"]==sha256(raw).hexdigest())
    first=json.loads(raw)
    valid(all(sha256((HERE/k).read_bytes()).hexdigest()==v for k,v in first["files"].items()))
    fixed=json.loads((HERE/"adjacent_heads.json").read_bytes())["cases"]
    original=json.loads((HERE/"fresh_actions.json").read_bytes())["cases"]
    counts=Counter()
    for topic,groups in restore(repo).items():
        cases=[name for name,x in CASES.items() if topic==x[0]]
        data=defaultdict(list)
        orders=draws(len(groups),topic,"fresh",seed_for("fresh"))
        for index,((ids,r),old) in enumerate(zip(orders,original[topic][1],strict=True)):
            history=[groups[q] for q in ids]
            digest,array=native(binary,history)
            valid([sha256(bytes(ids)).hexdigest(),r,digest]==old[:3])
            counts["orders"]+=1
            for case in cases:
                for name in ["old",*map(str,range(1,8))]:
                    arms=first["cases"][case][name]["heads"]
                    if name=="old":
                        valid(arms==fixed[case]["heads"])
                    else:
                        q,k=divmod(arms[0],12)
                        subset={j for j in range(3) if int(name)&(1<<j)}
                        valid(k==1 and arms[1]==-1)
                        valid(all(v==(12//len(subset) if j in subset else 0)
                                  for j,v in enumerate(SIZES[q])))
                    series=list(rows(history,ids,case,name,arms,fixed,index,array["mask"]))
                    data[case,name].append(series)
        for (case,name),panels in data.items():
            recipe=first["cases"][case][name]
            answer=scores["cases"][case][name]
            counts["policies"]+=verify(case,panels,recipe,answer)
            counts["streams"]+=len(panels)
            counts["holdouts"]+=len(panels)*len(groups)
            print(topic,case,name,flush=True)
    for case in CASES:
        for key_ in MODES:
            control=[scores["cases"][case][str(i)]["strict/"+key_] for i in range(1,8)]
            gross=control[-1]["gross"]-max([0]+[r["gross"] for r in control[:-1]])
            delta=control[-1]["ticks"]-max([0]+[r["ticks"] for r in control[:-1]])
            valid(scores["margins"][case][key_]==dict(difference=gross,net_ticks=delta,
                  eligible=gross>0 and control[-1]["damage"]==0))
    return dict(source=sha256(summary).hexdigest(),verified=counts)


if __name__=="__main__":
    start,cpu=perf_counter_ns(),process_time_ns()
    directory=Path(sys.argv[2])
    result=run(Path(sys.argv[1]),directory)
    for suffix,value in (("",result),("_time",elapsed(start,cpu))):
        with (directory/("holdout_check"+suffix+".json")).open("xb") as f:
            f.write(encode(value))
