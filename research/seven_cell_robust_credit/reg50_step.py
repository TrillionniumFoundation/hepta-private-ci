"""Current and inherited validation moments. One exact grid search along each approved direction."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from lineage_arithmetic import sealed_load
from lineage_rule import D,GRID,PAIRS,distance
from lineage_source import check,digest

K=462
T=1024
CAP=1296*(D*K)**2
INVALID=2**64-1
LEFT=tuple((i-1)%6 for i in range(6))
PERM=LEFT+tuple(6+PAIRS.index(tuple(sorted((LEFT[i],LEFT[j])))) for i,j in PAIRS)


def load(folder):
    text=(folder/"manifest.json").read_bytes()
    check(sha256(text).hexdigest()=="6dfced2ec20aadf945dab28828f01d342af907a3264bceef0af83ef3d82b36f6")
    here=Path(__file__).resolve().parent
    check((here/"reg50_native.json").read_bytes()==text)
    handles=[]
    kernel={}
    for n,item in json.loads(text)["artifacts"].items():
        check(sha256((here/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        kernel.update(sealed_load(folder/(n+".so"),item,handles,{n:2}))
    return handles,kernel["mixstep"],kernel["regquant"]


def step(a,b):
    if not (0<=a<=CAP and 0<=b<=CAP) or (not a and b):
        return INVALID
    return min(T,(T*b+a//2)//a) if a else 0


def paid(groups,trace):
    if not all(groups):
        check(not trace)
        return None
    check(len(trace)==60 and all(r[:2]==[i//6,i%6] for i,r in enumerate(trace)))
    labels=tuple(sum(t[2] for t in trace[36+j::6]) for j in range(6))
    preds=[row[0] for block in groups[6:] for row in block]
    check(1<=len(preds)<=216)
    return labels+distance(preds)


def merge(v,prior,turn):
    check(v is not None and len(prior)<=3)
    if not prior:
        return v
    u=[sum(c) for c in zip(*prior,strict=True)]
    return tuple(len(prior)*x+u[PERM[j] if turn else j] for j,x in enumerate(v))


def spread(t,b):
    return sum(b[i]*b[j]*v for (i,j),v in zip(PAIRS,t[6:],strict=True))


def loss(t,b):
    check(sum(b)==6*K and min(b)>=0)
    z=6*K*sum(x*y for x,y in zip(t[:6],b,strict=True))-spread(t,b)
    check(0<=z<=CAP)
    return z


def move(b,j,x):
    return tuple((T-x)*a+x*K*v for a,v in zip(b,GRID[j],strict=True))


def select(t,actions,fn=step):
    freq=Counter(actions)
    check(len(actions)==K and all(0<=j<K for j in freq))
    b=tuple(sum(GRID[j][i]*n for j,n in freq.items()) for i in range(6))
    if t is None:
        check(len(freq)==1)
        j=actions[0]
        return dict(j=j,x=0,endpoint=j,base=b,b=move(b,j,0),active=1,score=None)
    start=loss(t,b)
    best=end=None
    for j in sorted(freq):
        goal=tuple(x*K for x in GRID[j])
        final=loss(t,goal)
        a=-spread(t,tuple(x-y for x,y in zip(goal,b,strict=True)))
        num=start+a-final
        check(num%2==0 and 0<=a<=CAP and abs(num)<=2*CAP)
        slope=num//2
        check(a>0 or slope==0)
        x=fn(a,max(0,slope))
        value=T*T*start-2*T*x*slope+x*x*a
        check(0<=x<=T and 0<=value<=T*T*min(start,final))
        if best is None or value<best[0]:
            best=value,j,x
        if end is None or final<end[0]:
            end=final,j
    value,j,x=best
    return dict(j=j,x=x,endpoint=end[1],base=b,b=move(b,j,x),active=len(freq),
                score=value,origin=start,edge=end[0],target=digest(t))


def proposals(v,history,actions,fn=step):
    return {tag:select(None if v is None else merge(v,h,r),actions,fn)
            for tag,h,r in (("new",history,False),("previous",history[:-1],False),
                            ("reset",[],False),("shuffle",history,True))}


def outputs(d):
    result={k:(t["b"],T*K) for k,t in d.items()}
    result["endpoint"]=(GRID[d["new"]["endpoint"]],1)
    return result
