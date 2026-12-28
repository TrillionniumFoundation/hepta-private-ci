"""All nonnegative past multipliers at the second generation. Includes ties and station-specific choices."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

from lineage_rule import D,GRID
from lineage_source import check,digest,wire
from metro_mix import SUPPORT
from reg50_score import PEERS,readlock
from reg50_source import SITES,sample
from nyc_update import session

K=len(GRID)
T=1024


def dot(u,v):
    return sum(x*y for x,y in zip(u,v,strict=True))


def spec(rows,base,goal):
    a=[K*dot(p,goal)-dot(p,base) for p,y in rows]
    b=[T*(dot(p,base)-K*D*y) for p,y in rows]
    return dot(a,a),2*dot(a,b),dot(b,b)


def lines(current,past,base,ids):
    seq=[]
    for j in ids:
        a,b,c=spec(current,base,GRID[j])
        d,e,f=spec(past,base,GRID[j])
        for t in range(T+1):
            seq.append(((d*t+e)*t+f,(a*t+b)*t+c,j,t))
    return seq


def envelope(items):
    # Descending slope. Keep all ties, including actions attained only at a crossing point.
    buckets={}
    for slope,b,j,t in items:
        if slope not in buckets or b<buckets[slope][0]:
            buckets[slope]=(b,[])
        if b==buckets[slope][0]:
            buckets[slope][1].append((j,t))
    hull=[]
    for slope,(b,choices) in sorted(buckets.items(),reverse=True):
        start=None
        while hull:
            s,c,order,begin=hull[-1]
            start=Fraction(b-c,s-slope)
            if begin is None or start>=begin:
                break
            hull.pop()
        hull.append((slope,b,choices,start))
    def scale(x):
        return [x.numerator,x.denominator] if x is not None else None
    intervals=[]
    for i,(m,b,choices,start) in enumerate(hull):
        stop=hull[i+1][-1] if i+1<len(hull) else None
        if stop is not None and stop<0:
            continue
        lo=max(Fraction(0),start or 0)
        check(stop is None or lo<=stop)
        intervals.append((scale(lo),scale(stop),choices))
    check(intervals[0][0]==[0,1] and intervals[-1][1] is None)
    return intervals


def rows_for(folder,c,s,r):
    phase,_=sample(folder,s,r["g"],c if r["g"]==2 else None)
    before={k:phase[k] for k in "AB"}
    check(digest(before)==r["ab"])
    model,groups,case=session(before)
    check(not case["empty"] and digest(case["used"].tolist())==r["audit"]["actions"])
    return sum(groups[6:],[]),phase.get("C"),case["used"].tolist(),model


def evaluate(ab,c,s,table,ans):
    from lineage_rule import predict
    past=rows_for(ab,c,s,table[s,1])[0]
    now,obs,path,model=rows_for(ab,c,s,table[s,2])
    base=tuple(sum(GRID[j][i] for j in path) for i in range(6))
    ids=sorted(set(path))
    pack=lines(now,past,base,ids)
    r=table[s,2]
    check(min(m+b for m,b,j,t in pack)==r["proposals"]["new"]["score"])
    check(min(b for m,b,j,t in pack)==r["proposals"]["reset"]["score"])
    zone=envelope(pack)
    n=Counter(tuple(row) for day in obs for row in day)
    heads=[(predict(model,k),n[k+(0,)],n[k+(1,)]) for k in SUPPORT]
    status={}
    for low,high,choices in zone:
        for j,t in choices:
            w=tuple((T-t)*a+t*K*b for a,b in zip(base,GRID[j],strict=True))
            if w not in status:
                output=[(dot(p,w)+K*T//2)//(K*T) for p,a,b in heads]
                cost=sum(a*x*x+b*(D-x)**2 for x,(p,a,b) in zip(output,heads,strict=True))
                status[w]=(cost,j,t,low,high,digest(output))
    costs=ans["loss"]
    check(any(q[0]==costs["reset"] and q[-1]==r["maps"]["reset"] for q in status.values()))
    check(any(q[0]==costs["new"] and q[-1]==r["maps"]["new"] for q in status.values()))
    best=min(status.values(),key=lambda x:x[0])
    return dict(actions=len(ids),points=len(pack),faces=len(zone),weights=len(status),hull=digest(zone),
                distinct=len(set(v[-1] for v in status.values())),best=best,
                reset=costs["reset"],gain=costs["reset"]-best[0],worst=costs["reset"]-max(v[0] for v in status.values()))


def run(ab,c,folder,score):
    raw=score.read_bytes()
    check(sha256(raw).hexdigest()=="6a8a81f0bd42bb12cc3640a1159c5b93a6410e5b3093ed47f29d409573e687fc")
    answers={r["site"]:r for r in json.loads(raw) if r["g"]==2}
    _,items=readlock(folder)
    records={s:evaluate(ab,c,s,items,answers[s]) for s in SITES}
    def bounds(sites):
        gain=[records[s]["gain"] for s in sites]
        check(min(gain)>=0)
        return dict(sum=sum(gain),leave=sum(gain)-max(gain),support=sum(v>0 for v in gain))
    return dict(rows=records,six=bounds(list(SITES)),four=bounds(PEERS))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
