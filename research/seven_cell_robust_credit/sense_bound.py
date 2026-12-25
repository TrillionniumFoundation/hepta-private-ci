"""Ex-post causal-family capacity. Proves a bound for every real pair inside each tested box."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import accumulate
import json
from pathlib import Path
import struct
import sys

import numpy as np
from sense_fit import C
from sense_fine import one
from sense_prepare import HERE,N,check,digest,pin
from sense_score import future,read_inputs

SCORE="a537a8be9bc5ba643fef0eb8522d4bdb7fe04a227cf05189616c82adb970712e"


def observations(train,work,test):
    histories,models,_=read_inputs(train/"visible",work)
    seen=set()
    rows=[]
    unique=[]
    aliases=defaultdict(list)
    for i,(history,model,tail) in enumerate(zip(histories,models,future(train/"unseen",test),strict=True)):
        values=tuple(history)+tail
        aliases[values].append(i)
        new=values not in seen
        if new:
            unique.append(i)
            seen.add(values)
        stats=model["state"]
        scale=model["scale"]
        def squared(r):
            return min(5376*r*r//scale,1024)
        for t in C:
            a=values[t-1]-values[t-2]
            b=values[t-2]-values[t-3]
            context=2*int(squared(a)>=256)+int(a*b>0)
            def unpack(z):
                return (z>>7)-1088*(z%128),z%128
            gross,n=unpack(stats[0])
            phase,m=unpack(stats[1+t%7])
            event,h=unpack(stats[8+context] or stats[0])
            y=values[t+1]
            delta=squared(y-values[t-1])-squared(y-values[t])-64
            rows.append([gross*m*h,(phase*n-gross*m)*h,(event*n-gross*h)*m,delta,n*m*h])
    return np.array(rows,dtype=np.int64),unique,[[v+1 for v in ids] for ids in aliases.values() if len(ids)>1]


def lattice(rows):
    table=[[0]*66 for _ in range(65)]
    for g,p,d,w,_ in rows.tolist():
        v=g*64
        for line in table:
            one(line,v,d,w)
            v+=p
    values=[v for line in table for v in list(accumulate(line))[:-1]]
    best=max(values)
    return dict(value=best,at=divmod(values.index(best),65),digest=pin(struct.pack("<4225q",*values)),
                original=[values[i*65+j] for i in range(0,65,16) for j in range(0,65,16)])


def cover(rows,low,high,goal,maximum=20,budget=25000):
    # The boxes are closed and overlap at boundaries. Strict-positive
    # decisions: a zero lower bound does not force a purchase.
    x=rows[:,:4].T
    g,p,d,w=x
    max_component=max(abs(int(x.min())),abs(int(x.max())))
    check((2*max(abs(low),abs(high))+1)*max_component*(1<<(maximum+1))<2**62,"box arithmetic")
    leaves=[]
    best=(-10**18,None)
    def walk(indices,fixed,i,j,width,scale,depth):
        nonlocal best
        u=p[indices]
        v=d[indices]
        y=w[indices]
        corner=g[indices]*scale+i*u+j*v
        lower=corner+width*(np.minimum(0,u)+np.minimum(0,v))
        upper=corner+width*(np.maximum(0,u)+np.maximum(0,v))
        mandatory=lower>0
        ambiguous=(lower<=0)&(upper>0)
        center=2*corner+width*(u+v)
        score=fixed+int(y[center>0].sum())
        if score>best[0]:
            best=score,[2*i+width,2*j+width,2*scale]
        fixed+=int(y[mandatory].sum())
        ceiling=fixed+int(np.maximum(y[ambiguous],0).sum())
        if ceiling<=goal or depth>=maximum or len(leaves)>=budget or not ambiguous.any():
            leaves.append([i,j,width,scale,ceiling])
            return
        possible=indices[ambiguous]
        for a in (0,width):
            for b in (0,width):
                walk(possible,fixed,2*i+a,2*j+b,width,2*scale,depth+1)
    walk(np.arange(len(w)),0,low,low,high-low,1,0)
    check(sum(F(e*e,s*s) for _,_,e,s,_ in leaves)==(high-low)**2,"area")
    return dict(square=[low,high],upper=max(x[-1] for x in leaves),leaves=len(leaves),
                unresolved=sum(x[-1]>goal for x in leaves),goal=goal,center=best,
                depth=max(x[3].bit_length()-1 for x in leaves),
                trace=pin(json.dumps(leaves,separators=(",",":")).encode()))


def global_threshold(rows):
    blocks=defaultdict(int)
    for g,_,_,w,mass in rows.tolist():
        blocks[F(g,mass)]+=w
    values=sorted(blocks.items())
    # All read, then successively skip every exact tie block.
    total=sum(blocks.values())
    best=total
    level=None
    for cut,amount in values:
        total-=amount
        if total>best:
            best=total
            level=str(cut)
    check(total==0,"threshold")
    return dict(distinct=len(blocks),best=best,threshold=level)


def run(train,work,test,detail):
    score=json.loads((HERE/"sense_score.json").read_bytes())
    check(digest(HERE/"sense_score.json")==SCORE and digest(detail)==score["details"],"primary run")
    check(digest(test/"labels.bin")==score["revealed"],"truth")
    records=json.loads(detail.read_bytes())
    rows,unique,aliases=observations(train,work,test)
    rank=lattice(rows)
    check(rank["original"]==json.loads((HERE/"sense_replay.json").read_bytes())["hindsight"]["totals"],"registered")
    always=int(rows[:,3].sum())
    check(always==score["arms"]["always"]["net"],"buy everything")
    dedup={k:sum(v[i][0] for i in unique) for k,v in records.items()}
    clean=rows.reshape(N,14,5)[unique].reshape(-1,5)
    normal=cover(rows,0,1,always-1)
    clean_bound=cover(clean,0,1,dedup["always"]-1)
    broader=cover(rows,-1,1,always-1,budget=5000)
    return dict(original=normal,wide=broader,lattice=rank,threshold=global_threshold(rows),
                distinct=len(unique),clean=clean_bound,net_clean=dedup,aliases=aliases,source=digest(Path(__file__)))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
