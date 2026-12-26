"""Optimistic envelopes under an I-conditioned cap at every future state."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import choose as c

HERE,S,d,t,check=c.HERE,c.S,c.d,c.t,c.check
EPS,N,M=c.EPS,c.N,c.M
FILES=("PLAN.md","bound.py","test_bound.py","choose.py","selection.json",
       "../student_teacher_likelihood/grid.py","../student_teacher_likelihood/dynamic.py")
BASES=(32,64)


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def split(h,i,base):
    # Ratio I/H. The active grid runs from g^(-2K) to g^(K-1), plus 0.
    k,points=t.g.lattice(base)
    size=3*k
    total=sum(h)
    check(min(h)>0 and min(i)>0 and total==sum(i))
    grouped={n:[0,0] for n in range(-size-1,size+1)}
    for a,b in zip(h,i,strict=True):
        x,y=-size-1,size+1
        while y-x>1:
            m=(x+y)//2
            p=points[m]
            if a*p.numerator<=b*p.denominator:
                x=m
            else:
                y=m
        grouped[x][0]+=a
        grouped[x][1]+=b
    weights=[Q(0)]*(2*size+1)
    for j in range(-size,size):
        a,b=grouped[j]
        power=points[j]
        share=(b-power*a)/(points[j+1]-power)
        check(0<=share<=a)
        weights[j+size]+=a-share
        weights[j+size+1]+=share
    lo,hi=grouped[-size-1],grouped[size]
    check(sum(weights)+lo[0]+hi[0]==total)
    check(sum(v*points[j-size] for j,v in enumerate(weights))+lo[1]+hi[1]==total)
    check(hi[1]>=hi[0]*points[size] and lo[1]<=lo[0]*points[-size])
    q=[t.g.ceil(w*S/total) for w in weights]
    low=t.g.ceil(Q(S*lo[0],total))
    high=t.g.ceil(Q(S*hi[0],total))
    check(S<=sum(q)+low+high<=S+len(q)+2)
    # For row index r, shifts below -r all use the value at ratio zero.
    tails=[]
    prefix=low
    for u in q[:size]:
        prefix+=u
        tails.append(prefix)
    columns=[Q(0)]+[points[j] for j in range(-2*k,k)]
    check(columns[1+2*k]==1 and points[k]>=N)
    return dict(k=k,points=columns,cut=points[k],kernel=q[::-1],tail=tails[::-1],excess=sum(q)+low+high-S)


def average(model,values):
    # Dot products are exact. Child arguments at least g^K are worth zero.
    size=3*model["k"]
    check(len(values)==size+1 and min(values)>=0)
    out=d.mul(values[1:],model["kernel"])
    return [values[0]]+[(v+values[0]*extra+S-1)//S
                        for v,extra in zip(out[size:2*size],model["tail"],strict=True)]


def dual(unrestricted,down,up):
    check(len(unrestricted)==len(down)==len(up)-1)
    lowest=up[-1]  # The unrestricted value at the high endpoint is zero.
    constrained=[]
    for j in range(len(down)-1,-1,-1):
        # Either keep w=z exactly, or pay the outward rounded dual slack.
        constrained.append(min(unrestricted[j],lowest-down[j]))
        lowest=min(lowest,up[j]+unrestricted[j])
    return constrained[::-1]


def ceiling(model,budget,eps):
    points=model["points"]
    cap=budget+N*N*eps
    down=lambda q:(q.numerator*S)//q.denominator
    prices=list(map(down,points))
    cap_low=[down(z*cap) for z in points]
    cap_high=[t.g.ceil(z*cap*S) for z in points+[model["cut"]]]
    active=[0]*len(points)
    pilot=None
    focus=1+2*model["k"]
    answers={}
    for n in range(1,N+1):
        offer=[max(0,S-pay+w) for pay,w in zip(prices,average(model,active),strict=True)]
        active=dual(offer,cap_low,cap_high)
        check(min(active)>=0 and max(active)<=n*S)
        if n in (N//2-M,N-M):
            pilot=active
        elif pilot is not None:
            pilot=[max(a,b-pay) for a,b,pay in zip(active,average(model,pilot),prices,strict=True)]
        if n in (N//2,N):
            repeats=N//n
            check(pilot is not None and 0<=pilot[focus]<=n*S)
            answers[repeats]=repeats*(Q(pilot[focus],S)+2*n*n*eps)
            pilot=None
    return answers


def run(raw):
    files=identity()
    selection=json.loads((HERE/"selection.json").read_bytes())
    check(selection["files"]==c.identity())
    rows=t.previous.load(raw)
    clock={}
    records={}
    best={}
    for base in BASES:
        mark=t.start()
        model=split(rows[0],rows[2],base)
        timing=dict(build=t.elapsed(mark))
        upper={}
        for B in c.BUDGETS:
            mark=t.start()
            values=ceiling(model,Q(B),EPS)
            timing[str(B)]=t.elapsed(mark)
            upper[B]={}
            for repeats,value in values.items():
                entry=selection["intervals"][str(repeats)]["budgets"][str(B)]
                low=entry["watch"]["resource"][0]
                hard=entry["hard"]["resource"][0]
                check(t.hi(value)>=max(low,hard))
                upper[B][repeats]=dict(ceiling=t.hi(value),gap=t.hi(value)-low)
                stored=best.setdefault(B,{})
                stored[repeats]=min(t.hi(value),stored.get(repeats,N*t.GRID))
            print(base,B,upper[B],file=sys.stderr,flush=True)
        records[base]=dict(radius=model["k"],width=len(model["points"]),extra=model["excess"],bounds=upper)
        clock[base]=timing
    check(files==identity())
    return dict(files=files,scale=t.GRID,relaxation=str(N*N*EPS),intervals=records,best=best),clock


if __name__=="__main__":
    result,duration=run(Path(sys.argv[2]).read_bytes())
    with Path(sys.argv[1]).open("x") as target:
        print(json.dumps(duration,indent=2,sort_keys=True),file=target)
    print(json.dumps(result,indent=2,sort_keys=True))
