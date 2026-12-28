"""Exact joint transfer test. Rebuild objectives from recorded moments and audit every line."""
from bisect import bisect_left,bisect_right
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

from lineage_rule import D,GRID,predict
from lineage_source import check,digest,wire
from metro_mix import SUPPORT
from nyc_update import session
from reg50_score import PEERS,SECONDARY,readlock
from reg50_source import SITES,manifest,sample
from reg50_step import K,T,loss,move,spread
from reg51_profile import envelope


def scaled(x):
    return [x.numerator,x.denominator] if x is not None else None


def certified(items):
    # Check the hull against all input lines at their closest possible gap.
    spans=envelope(items)
    lookup={(j,t):(a,b) for a,b,j,t in items}
    check(len(lookup)==len(items))
    knots=[]
    slopes=[]
    intercepts=[]
    options=[]
    for lo,hi,picks in spans:
        l=Fraction(*lo)
        check((not knots and l==0) or (knots and last==l))
        last=Fraction(*hi) if hi is not None else None
        a,b=lookup[picks[0]]
        check(picks==sorted(picks) and all(lookup[key]==(a,b) for key in picks))
        if knots:
            check(a<slopes[-1] and b-intercepts[-1]==l*(slopes[-1]-a))
        knots.append(l)
        slopes.append(a)
        intercepts.append(b)
        options.append(set(picks))
    check(last is None and min(slopes)>=0)
    # For any other slope a the difference has nondecreasing derivative a - hull_slope.
    # At an interior slope check one knot only. Strict slack excludes missing point ties.
    order=[-x for x in slopes]
    for a,b,j,t in items:
        i=bisect_left(order,-a)
        check(i<len(order))
        x=knots[i]
        gap=(a-slopes[i])*x.numerator+(b-intercepts[i])*x.denominator
        check(gap>=0 and (gap>0 or ((j,t) in options[i] and slopes[i]==a)))
    return knots,[v[-1] for v in spans],digest(spans)


def polynomial(v,b,j,turn):
    ends=tuple(x*K for x in GRID[j])
    if turn:
        b=b[1:]+b[:1]
        ends=ends[1:]+ends[:1]
    a=-spread(v,tuple(x-y for x,y in zip(ends,b,strict=True)))
    c=loss(v,b)
    e=loss(v,ends)
    check(a>=0)
    return a,T*(e-a-c),T*T*c


def lines(current,old,b,ids,turn):
    result=[]
    amount=max(1,len(old))
    for j in ids:
        a,h,c=(x*amount for x in polynomial(current,b,j,False))
        d,e,f=(sum(xs) for xs in zip(*[polynomial(v,b,j,turn) for v in old],strict=True)) if old else (0,0,0)
        for t in range(T+1):
            result.append(((d*t+e)*t+f,(a*t+h)*t+c,j,t))
    return result


def choose(keys):
    # Smallest action. Half-integral steps round upward, a flat objective returns zero.
    j=min(i for i,t in keys)
    ts=[t for i,t in keys if i==j]
    check(len(set(ts))==len(ts) and len(ts) in (1,2,T+1))
    return (j,0 if len(ts)==T+1 else max(ts))


class Profile:
    def __init__(self,raw,price):
        self.knots,groups,self.hull=certified(raw)
        self.segments=len(groups)
        self.count=len(raw)
        self.open=[]
        self.at={}
        self.earn=[]
        for i,group in enumerate(groups):
            s=self.knots[i]
            keys=self.at.setdefault(s,[])
            if not keys and i:
                keys.extend(groups[i-1])
            keys.extend(group)
            values=[price(*k) for k in group]
            self.open.append((price(*choose(group)),min(values),max(values)))
            self.earn.extend(values)
        for x,group in list(self.at.items()):
            values=[price(*k) for k in group]
            self.at[x]=(price(*choose(group)),min(values),max(values))

    def read(self,x):
        if x in self.at:
            return self.at[x]
        return self.open[bisect_right(self.knots,x)-1]

    def describe(self):
        return [self.count,self.segments,min(self.earn),max(self.earn),self.hull]


def station(ab,c,s,g,lock,result):
    from functools import lru_cache
    phase,_=sample(ab,s,g,c)
    r=lock[s,g]
    before={k:phase[k] for k in "AB"}
    check(digest(before)==r["ab"])
    model,groups,case=session(before)
    path=case["used"].tolist()
    check(digest(path)==r["audit"]["actions"])
    b=tuple(sum(GRID[j][i] for j in path) for i in range(6))
    ids=sorted(set(path))
    counter=Counter(tuple(row) for day in phase["C"] for row in day)
    heads=[(predict(model,k),counter[k+(0,)],counter[k+(1,)]) for k in SUPPORT]
    check(sum(z+o for p,z,o in heads)==result["n"])

    @lru_cache(None)
    def metric(w):
        return sum(z*x*x+o*(D-x)**2 for p,z,o in heads if z+o
                   for x in [(sum(u*v for u,v in zip(w,p,strict=True))+K*T//2)//(K*T)])

    def price(j,t):
        return metric(move(b,j,t))

    current=r["audit"]["last"]
    old=[lock[s,k]["audit"]["last"] for k in range(1,g)]
    bank={}
    for tag,past,turn in (("new",old,False),("shuffle",old,True),("previous",old[:-1],False)):
        raw=lines(current,past,b,ids,turn)
        prof=Profile(raw,price)
        check(prof.read(1)[0]==result["loss"][tag] and prof.read(0)[0]==result["loss"]["reset"])
        check(min(a+d for a,d,j,t in raw)==r["proposals"][tag]["score"])
        bank[tag]=prof
    return bank


def floors(delta):
    return sum(delta)-max(max(delta),0)


def partitions(profiles):
    knots=sorted({x for p in profiles for x in p.knots})
    check(knots[0]==0)
    for i,x in enumerate(knots):
        yield x,(scaled(x),scaled(x))
        y=knots[i+1] if i+1<len(knots) else None
        yield ((x+y)/2 if y is not None else x+1),(scaled(x),scaled(y))


def summarize(data,rows,sites,gens):
    best={}
    counts=Counter()
    points=0
    rows_at_one=None

    def compute(x):
        values={}
        for g in gens:
            graph=[data[s,g] for s in sites]
            score=[rows[s,g]["loss"] for s in sites]
            main=[d["new"].read(x) for d in graph]
            for name in SECONDARY:
                fixed=[v[name] for v in score]
                matched=[d[name].read(x) if name in d else [f]*3 for d,f in zip(graph,fixed,strict=True)]
                for key,mode in (("rule",0),("favorable",1),("fixed",2)):
                    margin=[(f if mode==2 else y[2 if mode==1 else 0])-z[min(mode,1)]
                            for f,y,z in zip(fixed,matched,main,strict=True)]
                    values[g,key,name]=floors(margin)
        return values

    for x,span in partitions(p for s in sites for g in gens for p in data[s,g].values()):
        v=compute(x)
        points+=1
        by={}
        for key in ("rule","favorable","fixed"):
            by[key]=min(v[g,key,t] for g in gens for t in SECONDARY)
            if len(gens)==1:
                for name in SECONDARY:
                    by[key+"_"+name]=v[gens[0],key,name]
        for key,y in by.items():
            counts[key]+=int(y>0)
            if key not in best or y>best[key][0]:
                best[key]=[y,span]
    one=compute(Fraction(1))
    rows_at_one={str(g):{t:one[g,"rule",t] for t in SECONDARY} for g in gens}
    return dict(points=points,best=best,positive=counts,one=rows_at_one)


def run(ab,c,folder,score):
    base=Path(__file__).resolve().parent
    prior=(base/"reg51_profile.json").read_bytes()
    check(sha256(prior).hexdigest()=="8680b8a3f853096762ba3d763ffe713a5a852e7ed375469a2d5654c8b2cca0b5")
    reference=json.loads(prior)["rows"]
    raw=(base/"reg50_results.json").read_bytes()
    check(sha256(raw).hexdigest()=="6f21426444b828b022d3f04cc788433ad1a3f323f51a886efd0abd57d0c5e73c")
    info=json.loads(raw)
    check(manifest(c,"C")==info["calendar"] and digest(json.loads(score.read_bytes()))==info["files"][score.name][1])
    rows={(r["site"],r["g"]):r for r in json.loads(score.read_bytes())}
    meta,lock=readlock(folder)
    check(manifest(ab,"AB")==meta["registry"])
    data={}
    for s in SITES:
        for g in (2,3,4):
            data[s,g]=station(ab,c,s,g,lock,rows[s,g])
        p=data[s,2]["new"]
        d=reference[s]
        check(p.describe()==[d["points"],d["faces"],d["best"][0],d["reset"]-d["worst"],d["hull"]])
    result=dict(certificates={s+str(g):{k:p.describe() for k,p in items.items()} for (s,g),items in data.items()})
    for name,sites in (("six",SITES),("four",PEERS)):
        result[name]={str(g):summarize(data,rows,sites,[g]) for g in (2,3,4)}
        result[name]["joint"]=summarize(data,rows,sites,[2,3,4])
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
