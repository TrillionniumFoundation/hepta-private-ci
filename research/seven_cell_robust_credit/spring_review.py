"""Replay a fixed probability comparison by direct calendar membership and exact sums."""
from collections import Counter
from datetime import date
from itertools import chain
from pathlib import Path
import sys

from delay_review import IMAGE, NAMES, check, fingerprint, inspect, model, read, wire

DECK=((28,16),None,(14,16),(14,4),(56,4),(56,16))
S=1<<16
FIXED=("4qej-qvrz","u38e-ybnc","t8i6-tipf","m2yw-err8")


def table(train):
    groups=model(train)
    return [S*(1+sum(abs(x-y)>20 for x,y in groups[i]))//(2+len(groups[i])) for i in range(48)]


def calendar(prior,stream):
    known={(date.fromisoformat(d).toordinal(),g):x for d,rows in stream for _,g,x,_ in rows}
    vectors={n:[] for n in NAMES}
    labels=[]
    for day,rows in stream:
        end=date.fromisoformat(day).toordinal()
        daily={n:[] for n in NAMES}
        for h,g,x,y in rows:
            check(x==known[end,g])
            p=prior[g]
            for n,cfg in zip(NAMES,DECK,strict=True):
                q=p
                if cfg:
                    width,mass=cfg
                    events=[int(abs(known[t,g]-known[t-7,g])>20) for t in range(end-width+1,end+1)
                            if (t,g) in known and (t-7,g) in known]
                    q=(p*mass+sum(events)*S)//(mass+len(events))
                daily[n].append(q)
        for name in NAMES:
            vectors[name].append(daily[name])
        labels.append([int(abs(x-y)>20)*S for h,g,x,y in rows])
    return vectors,labels


def partition(series):
    return [list(chain.from_iterable(series[len(series)*i//10:len(series)*(i+1)//10]))
            for i in range(10)]


def error(a,b):
    return sum((x-y)**2 for x,y in zip(a,b,strict=True))


def audit(row,start,features,target):
    log=row["trace"]
    costs={n:[error(x,y)//4096 for x,y in zip(v,target,strict=True)] for n,v in features.items()}
    it=iter(log["trace"])
    charges=[]
    def replay(name,front):
        label,indices,values=next(it)
        check(label==name and sorted(indices)==(list(range(6)) if front else list(range(6,10))))
        check(values==[costs[name][i] for i in indices])
        charges.extend(len(target[i]) for i in indices)
        return sum(values)
    accepted=[start]
    used={start}
    replay(start,False)
    for parent,alternative in log["moves"]:
        check(parent in accepted and alternative not in used)
        prefix=costs[parent][:6]
        step=1 if sum(prefix[::2])>=sum(prefix[1::2]) else -1
        n=NAMES.index(parent)
        while NAMES[n] in used:
            n=(n+step)%len(NAMES)
        check(alternative==NAMES[n])
        used.add(alternative)
        base=replay(parent,True)
        if replay(alternative,True)<base:
            accepted.append(alternative)
            replay(alternative,False)
    check(log["accepted"]==accepted and log["start"]==start and used==set(NAMES))
    check(next(it,None) is None and row["calls"]==len(charges)==60+4*len(accepted))
    check(sum(charges)==row["repeated"] and sum(map(len,target))==row["unique"])
    check(log["panel"]=={k:costs[k] for k in accepted})
    e=min(accepted,key=lambda k:sum(costs[k][6:]))
    check(log["external"]==e==row["H"]["E"])
    check(row["H"]["R"]==min(accepted,key=lambda k:sum(costs[k])))
    best={False:(0,[e,0]),True:(0,[e,0])}
    cases=0
    for j in accepted:
        if j==e:
            continue
        for u in range(1,17):
            bounds=[]
            for i,(p,q,y) in enumerate(zip(features[e],features[j],target,strict=True)):
                dist=error(p,q)
                check(row["H"]["distances"][j][i]==dist)
                exact=256*error(p,y)-sum(((16-u)*x+u*z-16*t)**2
                                         for x,z,t in zip(p,q,y,strict=True))
                gain=16*u*(4096*costs[e][i]-4096*costs[j][i]-4095)+dist*u*(16-u)
                check(0<=exact-gain<=16*u*8190)
                bounds.append(gain)
                cases+=1
            score=min(sum(g for i,g in enumerate(bounds) if i!=drop) for drop in range(-1,10))
            for discrete in ([False,True] if u==16 else [False]):
                if score>best[discrete][0]:
                    best[discrete]=(score,[j,u])
    check(best[False]==(row["H"]["lower"],row["H"]["pair"]))
    check(best[True]==(row["J_lower"],row["J"]))
    return dict(calls=len(charges),labels=sum(charges),fits=cases)


def review(history,source):
    old=read("delay_c.json")
    files=read("spring_pre.json")
    saved=read("spring_lock.json")
    check(saved["gepa"]==IMAGE and tuple(saved["names"])==NAMES and set(saved["sites"])==set(FIXED))
    check(saved["config"]==[list(x) if x else None for x in DECK])
    total=Counter()
    sites={}
    for s in FIXED:
        a_key=s+"-2025C"
        b_key=s+"-202601.csv"
        entry=saved["sites"][s]
        a=inspect(history/(a_key+".csv"),2025,"C",old[a_key],entry["a"])
        b=inspect(source/b_key,2026,"A",files[b_key],entry["b"])
        check(entry["eligible"]==(entry["a"]["complete"] and entry["b"]["complete"]))
        if entry["eligible"]:
            prior,post=table(a),table(a+b)
            check(entry["fit"]==fingerprint([prior,post]))
            p,labels=calendar(prior,b)
            vectors={k:partition(v) for k,v in p.items()}
            check(fingerprint(vectors)==entry["pre"])
            check(set(entry["starts"])==set(NAMES[:2]))
            cases={}
            for name,row in entry["starts"].items():
                r=audit(row,name,vectors,partition(labels))
                total.update(r)
                cases[name]=r
            sites[s]=cases
    return dict(sites=sites,total=total,lock=fingerprint(saved))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(review(*map(Path,sys.argv[1:]))))
