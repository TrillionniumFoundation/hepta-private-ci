"""Independently verify the selected brackets without packed polynomial products."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

from ..student_teacher_adaptive import verify as a

HERE=Path(__file__).parent
G,K,W,S,check=a.G,a.K,a.W,a.S,a.check
r,v=a.r,a.v


def verify_gate(table,cols,loss,gates,q):
    # With nested tests every later continuation is bounded by the current gate.
    check(all(u[0]>=w[0] and u[1]>=w[1] for u,w in zip(gates,gates[1:])))
    m=len(gates)
    prior=[int(x==2)*gates[-1][0] for x in table[m*W:(m+1)*W]]
    check(max(prior)==gates[-1][0])
    for j in range(m-1,-1,-1):
        high=gates[j][0]
        check(max(prior)<=high)
        next_=[]
        for i,mode in enumerate(table[j*W:(j+1)*W]):
            if mode==1:
                check(0<i<2*K)
                best=max(v.value(side[i],prior,high) for side in cols)
                next_.append((q*high+(v.D-q)*best)//v.D)
            else:
                check(mode in (0,2))
                next_.append(gates[j-1][0] if mode==2 and j>0 else 0)
        prior=next_
    slack=max(b-a for a,b in gates)
    lo=max(0,Q(prior[K],G)-m*v.E)
    hi=min(1,Q(prior[K]+2*m+slack,G)+m*v.E+Q(m*loss,S))
    return r.span((lo,hi))


def verify_life(cols,loss,n,q):
    width=len(cols[0])
    previous=[0]*width
    for _ in range(n):
        step=[]
        for j in range(width):
            best=max(v.value(side[j],previous,previous[0]) for side in cols)
            step.append(S+(q*previous[0]+(v.D-q)*best)//v.D)
        check(max(step)==step[0])
        previous=step
    return r.span(r.interval(previous[0],n,loss,True))


def bracket(result,limit,fn):
    lower=result["pass_at"]
    upper=result["fail_at"]
    check(0<=lower<upper<=v.D and upper-lower-1==result["open_points"])
    check(result["level"]==limit)
    values={q:fn(q) for q in sorted({lower,upper,lower+1,upper-1})}
    check(values[lower]==result["passed"] and values[upper]==result["failed"])
    check(values[lower][1]<=limit<values[upper][0])
    check(values[lower+1][1]>limit>=values[upper-1][0])
    return values


def run(raw,packet):
    lookup=json.loads((HERE/"results.json").read_bytes())
    check(lookup["grid"]==G and lookup["denominator"]==v.D and lookup["level"]==r.MAIN)
    check(all(sha256((HERE/name).read_bytes()).hexdigest()==h for name,h in lookup["files"].items()))
    dual=json.loads((HERE/"../student_teacher_duo/selection.json").read_bytes())
    check(sha256(packet).hexdigest()==dual["packet"]["digest"])
    moves=list(struct.unpack_from("<"+"h"*v.KEYS,packet))
    check(min(moves)>=-2*K and max(moves)==2*K)
    table=packet[2*v.KEYS:]
    check(table[K]==1 and table[W*2-1]==2 and len(table)==17*W)
    rows=v.read_laws(raw,moves)
    counts=r.masses(raw,moves)
    loss=S-min(map(sum,rows))
    cols=[v.columns(row,W,False) for row in rows]
    recovered={}
    for tag in ("adaptive","discrete"):
        candidate=lookup["records"][tag]
        original=json.loads((HERE/("../student_teacher_"+tag)/"selection.json").read_bytes())
        rule=original["best" if tag=="discrete" else "selected"]["rule"]
        check(rule==candidate["rule"] and candidate["horizon"]==62 and candidate["width"]==550)
        check(all(x in moves for x in rule))
        rates=[r.gate(counts,h) for h in rule]
        def check_q(q):
            return verify_gate(table,cols,loss,[r.adverse(z,q) for z in rates],q)
        recovered[tag]=bracket(candidate["risk"],G//20,check_q)
        print(tag,recovered[tag],file=sys.stderr,flush=True)
    del cols
    future=[v.columns(row,550,True) for row in rows]
    durations={}
    for n in (62,63):
        mark=lookup["duration"]["550_"+str(n)]
        durations[n]=bracket(mark,8*G,lambda q:verify_life(future,loss,n,q))
        print(n,durations[n],file=sys.stderr,flush=True)
    return dict(grid=G,denominator=v.D,verified=recovered,durations=durations,
                digest=sha256((HERE/"results.json").read_bytes()).hexdigest())


if __name__=="__main__":
    print(json.dumps(run(*(Path(v).read_bytes() for v in sys.argv[1:3])),sort_keys=True,indent=2))
