"""Independent event projector, ordinary maps and exact weighted score checks."""
from collections import defaultdict,Counter
from fractions import Fraction as F
from hashlib import sha256
from math import lcm
from pathlib import Path
from time import process_time_ns,perf_counter_ns
import json
import sys

import numpy as np
from ..student_teacher_crossstream.audit import source,positions,require,split,digest,TEACHERS

ROOT=Path(__file__).parent
PREV=ROOT.parent/"student_teacher_crossstream"
ARMS=("demand","matched")
PARTS=("prior","disjoint")


def le(x,n=2):
    return int(x).to_bytes(n,"little")


def token(key):
    return le(key) if isinstance(key,int) else le(len(key))+key


def inventory(history,signature,p,trace):
    lanes=[[],[],[]]
    for sign,archive in history:
        require(sign!=signature)
        if p and signature & sign:
            continue
        for t,lane in enumerate(archive):
            lanes[t].extend(lane)
    ready=all(len(row)>=24 for row in lanes)
    costs={}
    lookup={}
    for j in range(2):
        if not ready:
            break
        for t,records in enumerate(lanes):
            latest={point[j]:(serial,y) for serial,point,y in records}
            lookup[j,t]=latest
            keys=sorted(latest,key=token)
            data=[token(x)+le(latest[x][0]) for x in keys]
            pointers=[]
            if j:
                off=4*(1+len(keys))
                for row in data:
                    pointers.append(le(off,4))
                    off+=len(row)
            frame=le(len(keys),4)+b"".join(pointers+data)
            trace.update(frame)
            costs[j,t]=Counter(index_count=1,headers=4,offsets=4*len(pointers),keys=len(keys),
                               identifiers=len(records),bytes=len(frame),
                               scan=sum(2+len(token(x[j])) for _,x,_ in records))
    return lanes if ready else None,lookup,costs


def shadow(history,sig,p,trace,observations,aggregate,selected,known):
    lanes,index,fee=inventory(history,sig,p,trace)
    fee_ok=lanes is not None
    n=len(observations)
    acts=np.zeros((2,n,28),dtype=np.uint8)
    seen=np.zeros((2,n,14),dtype=np.uint8)
    for j,label in enumerate(("H","R")):
        for mask in range(1,8):
            tag=PARTS[p]+"/"+label+"/"+str(mask)
            sub=sha256()
            laneids=[t for t in range(3) if mask & (1<<t)] if fee_ok else []
            place=j*7+mask-1
            budget=24//mask.bit_count()
            amount=Counter()
            bill=Counter()
            stats=aggregate[tag]
            for t in laneids:
                bill.update(fee[j,t])
            stats.update(bill)
            for field in ("scan","keys","bytes","identifiers"):
                k="peak_"+field
                stats[k]=max(stats[k],bill[field])
            stats.update(blocks=1,active=int(fee_ok),cap=24*int(fee_ok))
            sent=set()
            pool=[defaultdict(list),defaultdict(list)]
            for i,point in enumerate(observations):
                k=point[j]
                if k not in sent:
                    for t in laneids:
                        if amount[t]>=budget:
                            continue
                        sent.add(k)
                        sub.update(bytes([t,j])+token(k))
                        stats.update(calls=1,requests=1+len(token(k)))
                        if k not in index[j,t]:
                            sub.update(bytes(2))
                            stats.update(empty=1,demand=1,matched=1)
                            continue
                        serial,y=index[j,t][k]
                        bank=lanes[t]
                        offset=int(F(2*amount[t]+1,2*budget)*len(bank))
                        seq,x,b=bank[offset]
                        other=x[j]
                        amount[t]+=1
                        known[tag,0].add(serial)
                        known[tag,1].add(seq)
                        pool[0][k].append(y)
                        pool[1][other].append(b)
                        sub.update(bytes([1+y])+le(serial)+b"\1"+le(seq)+bytes([b])+token(other))
                        stats.update(labels=1,demand=3,matched=4+len(token(other)))
                        stats[f"lane{t}"]+=1
                for a,samples in enumerate(pool):
                    bits=samples.get(k,())
                    if bits:
                        seen[a,i,place]=1
                        acts[a,i,2*place]=all(bits)
                        acts[a,i,2*place+1]=5*sum(bits)>len(bits)
            stats.update(unused=24*int(fee_ok)-sum(amount.values()),distinct_requests=len(sent))
            for a,k in enumerate(ARMS):
                stats["unique_"+k]=len(known[tag,a])
            selected.update(sub.digest())
    return int(fee_ok),acts,seen


def replay(repo,lock):
    teachers,splits=source(repo)
    parsed=[positions(teachers[k]) for k in TEACHERS]
    tapes=[sha256(b"CST1") for _ in ARMS]
    rows=defaultdict(list)
    for mode in ("service_lookup","lookup"):
        for rank,step in (("forward",1),("reverse",-1)):
            for intent in split.INTENTS:
                ref=lock["results"][mode+"/"+rank+"/"+intent]
                ix=sha256()
                tx=sha256()
                all_stats=defaultdict(Counter)
                ids=defaultdict(set)
                past=[]
                clock=[0]*3
                for tasks,sig in splits[intent][::step]:
                    h=[[],[],[]]
                    points=[]
                    targets=[]
                    for uid in tasks:
                        for t,name in enumerate(TEACHERS):
                            batch=parsed[t][mode,uid]
                            labels=np.asarray([y for _,y in batch])
                            targets.append((name,len(points),labels))
                            for item,y in batch:
                                points.append(item)
                                h[t].append((clock[t]+16384*t,item,int(y>=2)))
                                clock[t]+=1
                    runs=[shadow(past,sig,p,ix,points,all_stats,tx,ids) for p in (0,1)]
                    flags=runs[0][0]+2*runs[1][0]
                    for a,record in enumerate(tapes):
                        record.update(bytes([flags]))
                        parts=[]
                        for _,acts,covered in runs:
                            parts.append(np.concatenate([
                                np.packbits(arr[a],axis=1,bitorder="little") for arr in (acts,covered)
                            ],axis=1))
                        record.update(np.concatenate(parts,axis=1).tobytes())
                        for i,(opened,acts,covered) in enumerate(runs):
                            for teacher,start,y in targets:
                                block=acts[a,start:start+len(y)]
                                counts=np.asarray([block[y==k].sum(axis=0) for k in range(4)],dtype=np.int64)
                                coverage=covered[a,start:start+len(y)].sum(axis=0).astype(np.int64)
                                key=(mode+"/"+rank+"/"+PARTS[i],a,intent,teacher)
                                rows[key].append((opened,len(y),np.bincount(y,minlength=4),counts,coverage))
                    past.append((sig,h))
                require(ref["indices"]==ix.hexdigest() and ref["messages"]==tx.hexdigest())
                require(clock==ref["completed"])
                require(all(v==Counter(ref["students"][k]) for k,v in all_stats.items()))
                require(len(all_stats)==len(ref["students"])==28)
    require(all(row.hexdigest()==lock["tapes"][a] for row,a in zip(tapes,ARMS)))
    return rows


def dec(x):
    return round(float(x),10)


def independent(panel,cost,cell):
    den=[v[1] for v in panel]
    ls=lcm(*den)
    weight=np.asarray([ls//n for n in den],dtype=object)
    N=len(panel)
    active=sum(v[0] for v in panel)
    warm=sum(v[0]*v[1] for v in panel)
    require([cell[k] for k in ("tasks","steps","active","eligible")]==[N,sum(den),active,warm])
    issued=np.stack([v[3] for v in panel])
    total=issued.sum(axis=0)
    truth=sum(v[2] for v in panel)
    normalized=weight@np.stack([v[4] for v in panel]).astype(object)
    alerts=weight@issued.sum(axis=1).astype(object)
    grid=4*issued[:,2:].sum(axis=1)-issued[:,:2].sum(axis=1)
    value=weight@grid.astype(object)
    result=[]
    for i,v in enumerate(value):
        gain=F(v,N*ls)
        result.append(gain)
        nums=total[:,i]
        raw=int(grid[:,i].sum())
        fee,wire,_,idx,*_=cost[i//2]
        ratio=[F(int(x),d) for x,d in zip(grid[:,i],den)]
        expected=[dec(gain),dec(F(v,active*ls)) if active else None,dec(F(normalized[i//2],N*ls)),
                  dec(F(alerts[i],N*ls)),*nums[2:],sum(nums[:2]),
                  *[dec(F(int(nums[z]),int(truth[z]))) if truth[z] else None for z in (2,3)],
                  int((grid[:,i]>0).sum()),int((grid[:,i]<0).sum()),dec(min(ratio)),dec(max(ratio)),
                  dec(F(v,alerts[i])) if gain>0 else None,dec(gain*sum(den)/fee) if gain>0 else None,
                  dec(F(raw,fee)) if raw>0 else None,raw,dec(F(raw,wire)) if raw>0 else None,
                  dec(F(raw,idx)) if raw>0 else None]
        require(expected==cell["metrics"][i])
    return result,grid[:,26]


def compute_bill(pack,items,part,arm):
    estimates=[]
    for lvl in ("H","R"):
        for mask in range(1,8):
            fees=[pack[k]["students"][part+"/"+lvl+"/"+str(mask)] for k in items]
            total=Counter()
            for row in fees:
                total.update(row)
            estimates.append([total["labels"],total["requests"]+total[arm],total["scan"],total["bytes"],
                              max(r["peak_bytes"] for r in fees),total["calls"],total["empty"]])
    return estimates


def verify(repo):
    from ..student_teacher_crossstream.audit import replay as prior_replay
    lock=json.loads((ROOT/"actions.json").read_bytes())
    records=replay(repo,lock)
    old=json.loads((PREV/"actions.json").read_bytes())
    passive=prior_replay(repo,old)
    sheets=[json.loads((ROOT/(a+".json")).read_bytes()) for a in ARMS]
    for data in sheets:
        for filename,stamp in data["files"].items():
            require(digest(ROOT/filename)==stamp)
    n=0
    changes={}
    for desc,case in sheets[0]["groups"].items():
        mode,order,part=desc.split("/")
        sid=PARTS.index(part)
        totals=Counter()
        comparison={}
        for key in case["cells"]:
            teacher,intent=key.split("/")
            t=TEACHERS.index(teacher)
            domains=[k for k in split.INTENTS if intent in (k,"all")]
            schedules=[mode+"/"+order+"/"+d for d in domains]
            prior=[z for d in domains for z in passive[mode,order,d,teacher]]
            prior_raw=[int(y[3][sid,2:,26].sum()*4-y[3][sid,:2,26].sum()) for y in prior]
            prev=sum(F(x,z[1]) for x,z in zip(prior_raw,prior))/len(prior_raw)
            boards=[]
            details=[]
            for j,report in enumerate(sheets):
                panel=[v for d in domains for v in records[desc,j,d,teacher]]
                cards=report["groups"][desc]
                bill=compute_bill(lock["results"],schedules,part,ARMS[j])
                require(cards["load"][intent]==bill)
                cell=cards["cells"][key]
                require(dec(prev)==cell["full24"])
                values,delta=independent(panel,bill,cell)
                boards.append(values)
                details.append(delta)
                n+=len(values)
            winner=boards[0][26]
            scores=boards[0]
            single=max(scores[i] for i in (14,16,20))
            double=max(scores[i] for i in (18,22,24))
            matched=boards[1][26]
            good=bool((details[0]>=0).all())
            check=[winner>0,winner>scores[12+2*(1<<t)],winner>scores[12+2*(7^(1<<t))],
                   winner>single,winner>double,winner>max(scores[:26]+scores[27:]),
                   good,winner>prev,winner>matched,
                   good and winner>max(0,single,double,prev,matched)]
            require(check==case["cells"][key]["tests"])
            if intent!="all":
                totals.update({k:int(v) for k,v in zip(sheets[0]["gates"],check,strict=True)})
            comparison[key]={}
            for tag,line in (("matched",details[1]),("prior",prior_raw)):
                by_task=details[0]-line
                comparison[key][tag]=[int((by_task>0).sum()),int((by_task<0).sum()),int(by_task.sum()),
                                      str(winner-(matched if tag=="matched" else prev))]
        require(dict(totals)==case["passed"])
        changes[desc]=comparison
    require(n==5376)
    return dict(files={name:digest(ROOT/name) for name in ("audit.py","actions.json","demand.json","matched.json")},
                verified=n,actions=lock["tapes"],difference=["better","worse","raw","macro_exact"],paired=changes)


if __name__=="__main__":
    require(len(sys.argv)==3)
    cpu,wall=process_time_ns(),perf_counter_ns()
    output=verify(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(total=[process_time_ns()-cpu,perf_counter_ns()-wall])),file=out)
    print(json.dumps(output,sort_keys=True,indent=2))
