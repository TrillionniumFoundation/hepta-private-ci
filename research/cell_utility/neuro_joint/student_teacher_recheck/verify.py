"""Cross-check the fixed 1 percent policy with scalar integer sums and no native code."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

from ..student_teacher_pollution import verify as v

HERE=Path(__file__).parent
G=10**12
MAIN=v.D//100
S,K,check=v.S,v.K,v.check


def span(interval):
    return [int(interval[0]*G),-((-interval[1]*G)//1)]


def interval(x,n,lost,duration):
    unit=v.E*n
    width=1
    arithmetic=2*n+lost*n
    if duration:
        width=n
        arithmetic=2*n+lost*n*(n-1)//2
        unit*=n
    return max(Q(0),Q(x,S)-unit),min(Q(width),Q(x+arithmetic,S)+unit)


def trigger(policy,cols,limit,q,loss):
    check(1<=limit<=16)
    n=2*K+1
    previous=[int(x==2)*S for x in policy[n*limit:n*(limit+1)]]
    for t in range(limit-1,-1,-1):
        state=[]
        for j,act in enumerate(policy[n*t:n*(t+1)]):
            if act==1:
                best=max(v.value(kernel[j],previous,S) for kernel in cols)
                state.append((best*(v.D-q)+q*S)//v.D)
            else:
                check(act in (0,2))
                state.append(S*int(act==2))
        previous=state
    return interval(previous[K],16,loss,False)


def duration(rows,width,q,loss):
    columns=[v.columns(row,width,True) for row in rows]
    prior=[0]*width
    for _ in range(63):
        later=[]
        for j in range(width):
            best=max(v.value(kernel[j],prior,prior[0]) for kernel in columns)
            later.append(S+(best*(v.D-q)+q*prior[0])//v.D)
        check(max(later)==later[0])
        prior=later
    return interval(prior[0],63,loss,True)


def masses(raw,moves):
    entries=[]
    for i in range(4):
        buckets=[0]*(4*K+1)
        for j,step in enumerate(moves):
            left=(v.KEYS*i+j)*360
            buckets[step+2*K]+=int.from_bytes(raw[left:left+360],"little")
        check(sum(buckets)==v.DEN)
        entries.append(buckets)
    return entries


def gate(rows,h):
    if h is None:
        return [[G,G]]*4
    results=[]
    for row in rows:
        rate=Q(sum(row[h+2*K:]),v.DEN)
        results.append(span((max(Q(0),rate-v.E),min(Q(1),rate+v.E))))
    return results


def adverse(gates,q):
    lower,upper=[max(rows[j] for rows in gates[2:]) for j in range(2)]
    return [(lower*(v.D-q)+G*q)//v.D,-((-(upper*(v.D-q)+G*q))//v.D)]


def combined(a,b):
    return [a[0]*b[0]//G,-((-a[1]*b[1])//G)]


def run(raw,packet):
    fit=json.loads((HERE/"selection.json").read_bytes())
    check(all(sha256((HERE/name).read_bytes()).hexdigest()==h for name,h in fit["files"].items()))
    check(fit["main"]==MAIN and fit["grid"]==G and fit["denominator"]==v.D)
    dual=json.loads((HERE/"../student_teacher_duo/selection.json").read_bytes())
    check(sha256(packet).hexdigest()==dual["packet"]["digest"])
    moves=list(struct.unpack_from("<"+"h"*v.KEYS,packet))
    policy=packet[2*v.KEYS:]
    check(max(moves)==2*K and min(moves)>=-2*K and policy[K]==1)
    rows=v.read_laws(raw,moves)
    counts=masses(raw,moves)
    loss=S-min(map(sum,rows))
    columns=[v.columns(row,2*K+1,False) for row in rows]
    chosen=fit["results"][str(MAIN)]
    possible=sorted(set(moves))
    check(len(possible)==fit["thresholds"])
    cap=chosen["threshold"]
    # Independent controller branch checks for both winning primary methods.
    risks={}
    for tag in ("direct","check"):
        proposal=chosen["methods"][tag]["winner"]
        cutoff=proposal["timeout"]
        h=proposal["threshold"]
        check(1<=cutoff<=16-int(tag=="check") and (h is None)==(tag=="direct"))
        opening=span(trigger(policy,columns,cutoff,MAIN,loss))
        check(opening==proposal["trigger"])
        rates=gate(counts,h)
        check(rates==[proposal["validation"][name] for name in ("hidden","one","independent","sizes")])
        risk=combined(opening,adverse(rates,MAIN))
        check(risk==proposal["risk"] and risk[1]*20<=G)
        if tag=="check":
            nearby=possible[possible.index(h)-1]
            check(nearby<h)
            next_=combined(opening,adverse(gate(counts,nearby),MAIN))
        else:
            nearby=cutoff+1
            next_=span(trigger(policy,columns,nearby,MAIN,loss))
        risks[tag]=dict(current=risk,less_strict=nearby,changed=next_,fails=next_[0]*20>G)
    del columns
    sensitivity={}
    for name,report in fit["sensitivity"].items():
        q=int(name)
        result=span(duration(rows,cap,q,loss))
        check(result==report["duration"])
        sensitivity[name]=result
        print(q,result,file=sys.stderr,flush=True)
    adjacent=span(duration(rows,cap+1,MAIN,loss))
    check(adjacent==chosen["next_duration"] and chosen["duration"]==sensitivity[str(MAIN)])
    return dict(grid=G,risks=risks,durations=sensitivity,next_lifetime=adjacent,violates=adjacent[0]>8*G)


if __name__=="__main__":
    print(json.dumps(run(*(Path(v).read_bytes() for v in sys.argv[1:3])),indent=2,sort_keys=True))
