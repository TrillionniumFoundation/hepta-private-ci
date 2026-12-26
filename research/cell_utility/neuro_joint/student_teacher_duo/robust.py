"""Allow a predictable I or S choice at each future time, and exhibit a correlated violation."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import fit as f

s,t,d,l,N,M,S,HERE,check=f.s,f.t,f.d,f.l,f.N,f.M,f.S,f.HERE,f.check
FILES=("fit.py","selection.json","robust.py","test_robust.py")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def decision(policy,k,rows,eps):
    # Lower approximation of the optimal probability for a history-aware environment.
    future=None
    choices=[]
    for step in range(M,-1,-1):
        if future is not None:
            offers=[f.old.expected(row,k,future,S) for row in rows]
        values=[]
        counts=[0,0]
        for i in range(2*k+1):
            action=policy[step*(2*k+1)+i]
            if action==d.ASK:
                check(step<M)
                idx=int(offers[0][i]<offers[1][i])
                values.append(offers[idx][i])
                counts[idx]+=1
            else:
                check(action in (d.LOCAL,d.USE))
                values.append(int(action==d.USE)*S)
        future=values
        choices.append(counts)
    lost=max(S-sum(row) for row in rows)
    lower=Q(future[k],S)-M*eps
    upper=Q(future[k]+M*(1+lost),S)+M*eps
    return (max(Q(0),lower),min(Q(1),upper)),list(reversed(choices))


def duration(rows,width,n,eps):
    kernels=[l.tails(row,width) for row in rows]
    lost=max(S-sum(row) for row in rows)
    values=[0]*width
    choices=[]
    for _ in range(n):
        current=[]
        for p,r,above in kernels:
            raw=d.mul(values,p)
            current.append([S+(raw[r+y]+values[0]*above[y])//S for y in range(width)])
        values=[max(a,b) for a,b in zip(*current,strict=True)]
        check(max(values)==values[0] and all(v>=w for v,w in zip(values,values[1:])))
        right=sum(a<b for a,b in zip(*current,strict=True))
        choices.append([width-right,right])
    error=n+n*(n-1)*lost//2
    low=Q(values[0],S)-n*n*eps
    high=Q(values[0]+error,S)+n*n*eps
    return (max(Q(0),low),min(Q(n),high)),choices


def repeat_after_one(policy,k,whole,width):
    # An initial opening is reachable. Subsequent N-1 identical jumps retire
    # at ceil(width/(-j)) for j<0 and survive to the end otherwise.
    total=sum(whole)
    first=0
    reward=0
    for i,value in enumerate(whole):
        j=i-2*k
        if value:
            time,active=s.event(policy,k,j)
            first+=value*int(time==1 and active)
            duration=N-1 if j>=0 else min(N-1,(width-j-1)//-j)
            reward+=duration*value
    check(first>0)
    low=Q(reward,total)-(N-1)*f.EPS
    high=Q(reward,total)+(N-1)*f.EPS
    return dict(future=f.c.span((low,high)),first_reachable=True)


def analyze(weights,k,steps,policy,reference):
    data=f.movement(weights,k,steps)
    rows=[data[name]["row"] for name in f.c.CONDITIONS]
    risk,acts=decision(policy,k,rows,f.EPS)
    cap,delays=duration(rows,f.WIDTH,N-1,f.EPS)
    check(t.hi(risk[1])>=max(reference["laws"][name]["declare"][0] for name in f.c.CONDITIONS))
    check(t.hi(cap[1])>=max(reference["durations"][name][0] for name in f.c.CONDITIONS))
    coupled={}
    for name in f.c.CONDITIONS:
        whole=data[name]["totals"]
        repeated=s.repeated(policy,k,whole,f.EPS)
        coupled[name]=dict(first_open=f.c.span(repeated["declare"]),
                           admitted_then_repeat=repeat_after_one(policy,k,whole,f.WIDTH))
    return dict(risk=f.c.span(risk),duration=f.c.span(cap),conditioned_risk=risk[1]<=Q(1,20),
                conditioned_duration=cap[1]<=8,decisions=acts,stopping=delays,repeated=coupled)


def run(raw,base,body):
    files=identity()
    selection=json.loads((HERE/"selection.json").read_bytes())
    check(selection["files"]==f.identity() and selection["packet"]==t.metadata(body))
    _,weights,k,steps,policy=f.inputs(raw,base)
    chosen=selection["selected"]
    original=analyze(weights,k,steps,policy,selection["control"])
    if chosen is not None:
        ids=f.order(*weights)
        count,_,_=f.prefix(ids,*weights[2:],t.a.TOTAL,chosen)
        steps=f.replace(steps,ids,count,k)
    check(f.pack(steps)+policy==body)
    promoted=analyze(weights,k,steps,policy,selection["checked"])
    check(files==identity())
    return dict(files=files,grid=t.GRID,old=original,selected=promoted)


if __name__=="__main__":
    result=run(*(Path(v).read_bytes() for v in sys.argv[1:4]))
    print(json.dumps(result,sort_keys=True,indent=2))
