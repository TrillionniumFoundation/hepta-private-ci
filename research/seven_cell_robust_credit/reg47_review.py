"""Recompute raw quarter-hour calendars, every B candidate, unconstrained losses and C positions."""
from collections import Counter,defaultdict
from datetime import datetime,timedelta
from fractions import Fraction
import json
from pathlib import Path
import sys

import numpy as np

from lineage_review import GRID,NAMES,S,SPACE,SUPPORT,check,predictions,value,wire

LOCK="02dc2bb7191d335ea8964a18d656a99465627fee64825f92aa74f4aa2e5d12ff"
SITES=["100009426","100009428","100047029","100057316","100057319","100057320"]
OLD=("100009425","100009427","100010017","100010018","100010019","100010022")
DIST=S*S*((SPACE[:,None]-SPACE[None,:])**2).sum(2)
ALL=tuple(range(462))
P=461
BASE=286


def samples(ab,c,s,g,refs,old=False):
    start=(datetime(2026,1,5) if old else datetime(2025,1,6))+timedelta(weeks=11*(g-1))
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
        check(refs is None or refs[fn]==dict(records=len(material),hours=len(kept),pages=len(history),
                            source=value(wire(trace)),normalized=value(wire(sorted(material)))))
        byhour.update(kept)
        counts.append([len(kept),sum(k==0 for k in kept.values()),max(kept.values(),default=None)])
    return byhour,counts


def build(d,active,q):
    t={h:int(abs(d[h]-d[h-168])>q) for h in active if h-168 in active}
    return [(h//24,(h%24,int(h//24%7>=5),t[h-336],t[h-168]),t[h])
            for h in sorted(t) if h-336 in t and h-168 in t]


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


def audit_history(row,past,current,prev,pathw,data,p):
    scores=row["audit"]
    check(value(wire(pathw))==scores["actions"] and value(wire(current))==scores["center"])
    lookup=[GRID.index(q[1:]+q[:1]) for q in GRID]
    tables={}
    for arm,history in (("new",current),("reset",[0]*462),("previous",prev),("shuffle",current)):
        low=min(history)
        m=[int(Fraction(2**20*6144**2,6144**2+x-low)) for x in history]
        w=sum(m)
        matrix=SPACE[[pathw[i] for i in (lookup if arm=="shuffle" else ALL)]]
        coeff=(np.array(m,dtype=np.int64)@matrix).tolist()
        check(row["mix"][arm]==[coeff,w])
        if arm=="new":
            check(scores["b"]==coeff and scores["w"]==w and scores["mass"]==value(wire(m)))
            check(scores["excess"]==sum((x-low)*t for x,t in zip(history,m,strict=True)))
            check(scores["upper"]==(462*2**20-w)*6144**2>=scores["excess"])
            if not row["empty"]:
                valid=[(key,y) for d,key,y in data if 47<=d<56]
                sq=parent=0
                for key,y in valid:
                    raw=sum(a*b for a,b in zip(coeff,p[key],strict=True))
                    sq+=(raw-y*6144*w)**2
                    parent+=((6*p[key][0]-y*6144)*w)**2
                check(sq==scores["validation"]<=scores["parent"]==parent)
        # Matrix multiply directly by 462 deployment rows, then average forecast columns.
        heads=np.array([p[q] for q in SUPPORT],dtype=np.int64)
        mixed=np.array(m,dtype=np.int64)@(matrix@heads.T)
        tables[arm]=[int(Fraction(x,w)+Fraction(1,2)) for x in mixed.tolist()]
    for j,name in enumerate(("strict","single")):
        r=row["bank"][("new","free")[j]]
        prior=DIST[BASE].copy()
        active=set(ALL)
        for old,inner,chosen in past:
            prior+=inner
            if not j:
                active={k for k in active if old[k]==chosen}
        want=min(active,key=lambda k:(prior[k],k))
        check(r["center"]==want and r["selected"]==pathw[want])
    return tables


def check_score(row,data,tables,answer):
    for k,v in tables.items():
        check(value(wire(v))==row["maps"][k] and min(v)>=0 and max(v)<=6144)
        buf=sum(x<<(13*i) for i,x in enumerate(v)).to_bytes(312,"little")
        check(value(buf)==row["roots"][k])
    check(tables.keys()==row["maps"].keys())
    frame={d*24+key[0]:(y,{a:v[SUPPORT.index(key)] for a,v in tables.items()})
           for d,key,y in data if d>=56}
    check(value(wire(frame))==answer["hash"] and len(frame)==answer["n"])
    check(sum(y for y,r in frame.values())==answer["positive"])
    loss={a:sum((r[a]-6144*y)**2 for y,r in frame.values()) for a in tables}
    check(loss==answer["loss"] or (not frame and not answer["loss"]))
    return frame


def run(ab,c,mask,path,scored,answers):
    src=(path/"reg47_lock.json").read_bytes()
    check(value(src)==LOCK)
    lock=json.loads(src)
    res=json.loads(scored.read_bytes())
    check(res["lock"]==LOCK)
    refs={**lock["registry"],**res["calendar"]}
    cases={}
    for n,(size,h) in res["files"].items():
        raw=(answers/n).read_bytes()
        check(len(raw)==size and value(raw)==h)
        cases[n.split("_")[1]]={(r["site"],r["g"]):r for r in json.loads(raw)}
    output={}
    archives={}
    profiles={}
    old_refs=None
    modes={"full":(0,0),"masked":(1,0),"fixed":(0,1),"both":(1,1)}
    check({k:tuple(v) for k,v in lock["sets"].items()}==modes)
    tally=Counter()
    for s,old in zip(SITES,OLD,strict=True):
        source={g:samples(ab,c,s,g,refs) for g in range(1,5)}
        masks={g:samples(mask/"AB",mask/"C",old,g,old_refs,True)[0] for g in range(1,5)}
        paired={}
        profiles[s]=[]
        for mode,(hide,fixed) in modes.items():
            fn=f"metro_{mode}_{s}.json"
            body=(path/fn).read_bytes()
            check(lock["files"][fn]==[len(body),value(body)])
            current=prev=[0]*462
            past=[]
            stored={n:[] for n in ("E","new","reset")}
            for g,row in enumerate(json.loads(body),1):
                byhour,counts=source[g]
                t=sorted(abs(byhour[k]-byhour[k-168]) for k in byhour if k<504 and k-168 in byhour)
                threshold=t[len(t)-(len(t)//4)-1]
                check(row["history"]==[len(t),threshold])
                active=byhour.keys()&masks[g].keys() if hide else byhour.keys()
                data=build(byhour,active,20 if fixed else threshold)
                p=predictions(data)
                pathw,inner,t,choices=direct(row,data,p)
                check(value(wire(inner.tolist()))==row["audit"]["charges"])
                tables=audit_history(row,past,current,prev,pathw,data,p)
                choices.update(strict=row["bank"]["new"]["selected"],single=row["bank"]["free"]["selected"])
                check(choices==row["choice"])
                past.append((pathw,inner,choices["strict"]))
                if not row["empty"]:
                    prev,current=current,[x+y for x,y in zip(current,inner.tolist(),strict=True)]
                check(value(wire(current))==row["audit"]["exit"])
                for name,i in choices.items():
                    tables[name]=[sum(x*y for x,y in zip(GRID[i],p[q],strict=True)) for q in SUPPORT]
                tables["hard"]=[[0,4608,4608,6144][2*x+z] for h,w,x,z in SUPPORT]
                tables["Jeffreys"]=[(1+2*(x+z))*1024 for h,w,x,z in SUPPORT]
                ans=cases[mode][s,g]
                stream=check_score(row,data,tables,ans)
                if hide:
                    full=paired[fixed,g]
                    check(stream.keys()<=full.keys())
                    for n,v in ans["paired"].items():
                        check(sum((full[j][1][n]-6144*stream[j][0])**2 for j in stream)==v)
                else:
                    paired[fixed,g]=stream
                tally[mode]+=len(stream)
                if mode=="full":
                    profiles[s].append([counts,threshold,ans["n"],ans["positive"]])
                    key=s+str(g)
                    output[key]=[]
                    archives[key]=[]
                    for name,values in stored.items():
                        values.append(tables[name])
                        archives[key].append(value(wire(values)))
                        output[key].append(value(wire([[d-56,*q,tables[name][SUPPORT.index(q)]]
                                                       for d,q,y in data if d>=56])))
    check(len(output)==24)
    return dict(lock=LOCK,scores=value(scored.read_bytes()),profiles=profiles,output=output,
                archives=archives,total=tally,positions=96*17*192)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
