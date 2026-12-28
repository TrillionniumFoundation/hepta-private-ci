"""Review the two raw intervals, recompute every center by direct prediction, verify all maps."""
from collections import Counter,defaultdict
from datetime import datetime,timedelta
from fractions import Fraction
import json
from pathlib import Path
import sys

import numpy as np

from lineage_review import GRID,NAMES,S,SPACE,check,evaluate,predictions,value,wire

LOCK="2f5c10a3fda3477ecf337c62e4f18de86ff89c5f8dbc4539f5fcae2136fd934b"
SITES=("100009425","100009427","100010017","100010018","100010019","100010022")
DIST=S*S*((SPACE[:,None]-SPACE[None,:])**2).sum(2)
ALL=tuple(range(462))
P=461
BASE=286


def samples(ab,c,s,g,refs):
    start=datetime(2026,1,5)+timedelta(weeks=11*(g-1))
    byhour={}
    counts=[]
    for folder,kind,lo,hi in ((ab,"AB",0,1344),(c,"C",1344,1848)):
        fn=f"{s}-{g}-{kind}.json"
        history=json.loads((folder/fn).read_bytes())
        trace=[]
        material=[]
        buckets=defaultdict(list)
        for item in history:
            body=item.pop("body")
            trace.append(item)
            check(value(body.encode())==item["sha256"])
            for obj in json.loads(body):
                t=datetime.fromisoformat(obj["timestamp"])
                sec=(t-start).total_seconds()
                index=int(sec//3600)
                check(lo<=index<hi)
                y=Fraction(str(obj.get("counts",-1)))
                x=int(y) if y.denominator==1 and y>=0 else -1
                buckets[index].append((sec%3600,x))
                material.append((t.isoformat(),x))
        kept={}
        for i,v in buckets.items():
            if sorted(k for k,_ in v)==[0,900,1800,2700] and min(x for _,x in v)>=0:
                n=sum(x for _,x in v)
                if n<=1000000:
                    kept[i]=n
        check(refs[fn]==dict(records=len(material),hours=len(kept),pages=len(history),
                            source=value(wire(trace)),normalized=value(wire(sorted(material)))))
        byhour.update(kept)
        counts.append([len(kept),sum(k==0 for k in kept.values()),max(kept.values(),default=None)])
    signs={i:int(abs(v-byhour[i-168])>20) for i,v in byhour.items() if i-168 in byhour}
    rows=[(i//24,(i%24,int(i//24%7>4),signs[i-336],signs[i-168]),signs[i])
          for i in sorted(signs) if i-336 in signs and i-168 in signs]
    return rows,counts


def direct(row,rows,p):
    parts=[[(p[k],y) for day,k,y in rows if 35+21*j//10<=day<35+21*(j+1)//10]
           for j in range(10)]
    lengths=list(map(len,parts))
    check(row["blocks"]==lengths and row["empty"]==(min(lengths)==0))
    fixed={key:GRID.index([6*int(k==key) for k in NAMES]) for key in NAMES}
    if min(lengths)==0:
        check(not row["questions"] and row["actual"] is None)
        check(row["paid"]==dict(external=[0,0],new=[0,0],within=False))
        fixed.update(E=P,R=P,pure=P)
        return [P]*462,np.zeros(462,dtype=np.int64),np.zeros(462,dtype=np.int64),fixed
    errors=[np.array([a for a,_ in part],dtype=np.int64).T-S*np.array([y for _,y in part])
            for part in parts]
    q=[(z*z).sum(1).tolist() for z in errors]
    check(row["questions"]==[[i,k,m] for i,vals in enumerate(q) for k,m in enumerate(vals)])
    actual=row["actual"]
    used=[]
    for tag,idx,vals in actual["trace"]:
        check(vals==[q[i][NAMES.index(tag)] for i in idx])
        used.extend(idx)
    check(row["paid"]["external"]==[len(used),sum(lengths[i] for i in used)])
    check(row["paid"]["new"]==[60,sum(lengths)*6])
    def pay(k,begin,end):
        return sum(q[j][NAMES.index(k)] for j in range(begin,end))
    order=["cache"]
    for par,candidate in actual["moves"]:
        check(par in order)
        if pay(candidate,0,6)<pay(par,0,6):
            order.append(candidate)
    winner=min(order,key=lambda k:pay(k,6,10))
    check(order==actual["accepted"] and winner==actual["external"])
    fixed.update(E=fixed[winner],R=fixed[min(order,key=lambda k:pay(k,0,10))])
    v=np.stack([((SPACE@z)**2).sum(1) for z in errors])
    t=v[:6].sum(0)
    valid=v[6:].sum(0)
    def take(i):
        return int(i) if valid[i]<valid[P] else P
    fixed["pure"]=take(t.argmin())
    path=[take(j) for j in (t+DIST).argmin(1)]
    tests=[v[k:k+2].sum(0)[(DIST+v[:k].sum(0)).argmin(1)] for k in (2,4)]
    check([value(wire(u.tolist())) for u in tests]==row["folds"])
    return path,tests[0]+tests[1],t,fixed


def run(ab,c,path,scored):
    src=(path/"nyc_lock.json").read_bytes()
    check(value(src)==LOCK)
    lock=json.loads(src)
    result=json.loads(scored.read_bytes())
    check(result["lock"]==LOCK)
    refs={**lock["registry"],**result["calendar"]}
    answers={(r["site"],r["g"]):r for r in result["rows"]}
    check(len(answers)==len(result["rows"])==24)
    registry={}
    total=Counter()
    positive=0
    profiles={}
    constraints=0
    for s in SITES:
        f=f"nyc_{s}.json"
        body=(path/f).read_bytes()
        check(lock["files"][f]==[len(body),value(body)])
        records=json.loads(body)
        logs={k:[] for k in ("new","train","free")}
        history=[]
        profiles[s]=[]
        for g,row in enumerate(records,1):
            answer=answers[s,g]
            data,counts=samples(ab,c,s,g,refs)
            p=predictions(data)
            for a,b,name in ((21,35,"A"),(35,56,"B"),(56,77,"C")):
                byday=Counter(day for day,k,y in data)
                ref=answer["per_day"] if name=="C" else row["daily"][name]
                check([byday[j] for j in range(a,b)]==ref)
            pathw,inner,t,choices=direct(row,data,p)
            history.append((pathw,inner,t))
            for arm,successors in logs.items():
                prior=[BASE,*successors]
                main=row["bank"][arm]
                j=prior[-1] if prior else BASE
                previous=prior[-2] if len(prior)>1 else BASE
                check(main["center"]==j and main["previous"]==previous)
                choices[arm]=pathw[j]
                allowed=[u for u in ALL if arm=="free" or all(past[u]==past[k]
                         for (past,_,_),k in zip(history,prior,strict=True))]
                bits=int.from_bytes(bytes.fromhex(main["mask"]),"little")
                check(sum(1<<k for k in allowed)==bits and len(allowed)==main["allowed"])
                key=2 if arm=="train" else 1
                paid=DIST[BASE]+sum(r[key] for r in history)
                leader=min(allowed,key=lambda k:paid[k])
                check(main["next"]==leader and main["selected"]==pathw[j])
                online=sum(int(r[key][k]) for r,k in zip(history,prior,strict=True))
                stable=online-sum(int(r[key][k]) for r,k in zip(history,prior[1:]+[leader],strict=True))
                check((online,stable)==(main["online"],main["stability"]))
                low=min(int(paid[k])+stable-online for k in allowed)
                check(low==main["low"] and low>=0)
                check(main["old"]==[past[leader]==past[k] for (past,_,_),k
                                    in zip(history,prior,strict=True)])
                if arm=="new":
                    constraints+=len(allowed)
                    rotated=GRID.index(GRID[j][1:]+GRID[j][:1])
                    choices.update(previous=pathw[previous],reset=pathw[BASE],shuffle=pathw[rotated])
                successors.append(leader)
            check(row["choice"]==choices)
            weights={k:GRID[ix] for k,ix in choices.items()}
            total.update(evaluate(p,data,weights,row["maps"],answer))
            scored_rows=[(key,y) for day,key,y in data if day>=56]
            positive+=sum(y for _,y in scored_rows)
            profiles[s].append(dict(g=g,hours_zero_max=counts,positive=sum(y for _,y in scored_rows),
                                    n=len(scored_rows),active=row["bank"]["new"]["allowed"]))
            registry[s+str(g)]=[value(wire([[day-56,*key,sum(u*v for u,v in
                                        zip(weights[tag],p[key],strict=True))] for day,key,_ in data if day>=56]))
                                for tag in ("E","new","reset")]
    check(total==result["all"]["full"]["loss"])
    return dict(lock=LOCK,scores=value(scored.read_bytes()),positive=positive,profiles=profiles,
                checks=constraints,output=registry,loss=total)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
