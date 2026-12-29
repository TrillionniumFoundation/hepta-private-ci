"""Certified exact policy improvement on the 18 frozen binary decision models."""
import collections
from fractions import Fraction as F
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/"work531"
if not OLD.exists():
    OLD=HERE
sys.path.insert(0,str(OLD))
from optimal531 import residual, need, logcosh, up

ALL=list(itertools.product(range(2),repeat=4))
SCALE=10**18


def estimate(model,policy):
    # Only a source of candidate points. No floating-point sign is trusted.
    d,r,l,b,m,cap=model['parameters']
    cols=[(model['counts'][i][a],model['rewards'][i][a]) for i,a in enumerate(policy)]
    x=[0.]*4
    for _ in range(420):
        y=[]
        for u,(w,reward) in zip(x,cols):
            mean=math.fsum(c*v for c,v in zip(w,x))/sum(w)
            var=math.fsum(c*(v-mean)**2 for c,v in zip(w,x))/sum(w)
            rhs=mean+d*reward-b*var/(math.sqrt(1+var/d)+1)
            for _ in range(4):
                u-=((1+d*r)*u+d*l*math.log1p(2*math.sinh(u/2)**2)-rhs)/(1+d*r+d*l*math.tanh(u))
            y.append(min(0.,max(-m,u)))
        if max(abs(a-b) for a,b in zip(x,y)) < 1e-16:
            break
        x=y
    return list(map(F,y))


def bound(model,policy):
    d,r,l,b,m,cap=map(F,model["parameters"])
    need(0<m<=4 and d>0 and r>l>=0 and b>=0 and b*m<=1 and
         0<=cap<=r*m-l*logcosh(m)[1])
    x=estimate(model,policy)
    intervals=[]
    for i in range(4):
        intervals.append([residual(dict(parameters=model["parameters"],values=x,
            counts=model["counts"][i][a],reward=model["rewards"][i][a]),x[i])
            for a in (0,1)])
    eps=max(abs(y) for i,a in enumerate(policy) for y in intervals[i][a])/(d*(r-l))
    result=[]
    cert=[]
    for i,a in enumerate(policy):
        lo,hi=intervals[i][a]
        ol,oh=intervals[i][1-a]
        lower=lo-oh-2*eps
        upper=hi-ol+2*eps
        need(lower>0 or upper<0)
        result.append(1-a if lower>0 else a)
        cert.append(lower if lower>0 else -upper)
    return tuple(result),min(cert),eps,x


def solve(m):
    table={p:bound(m,p) for p in ALL}
    terminal=[p for p in ALL if table[p][0]==p]
    need(len(terminal)==1)
    optimum=terminal[0]
    rounds=[]
    for p in ALL:
        chain=[]
        while True:
            q,_,e,x=table[p]
            need(p not in chain)
            chain.append(p)
            if p==q:
                break
            _,_,f,y=table[q]
            # The precise lower error enclosure must prove at least one strict increase.
            need(max(v-u-e-f for u,v in zip(x,y))>0)
            p=q
        need(p==optimum)
        rounds.append(len(chain)-1)
    flip=tuple(1-a for a in optimum)
    a=table[flip][0]
    delta=table[a][0]
    return dict(id=m['id'],optimal=optimum,from_flip=a,second=delta,flip_rounds=rounds[ALL.index(flip)],
                transitions=[ALL.index(table[p][0]) for p in ALL],depth=rounds,
                smallest_gap=int(min(r[1] for r in table.values())*SCALE//1),
                max_error=max(up(r[2].numerator*SCALE,r[2].denominator) for r in table.values()))


def run():
    raw=(OLD/"models531.json").read_bytes()
    need(hashlib.sha256(raw).hexdigest()=="2fd6a1f7c3a524fbaecc0e1d388de10cb0c774692da97a33f22433293467cd0e")
    data=json.loads(raw)
    need([m["id"] for m in data]==list(range(18)))
    rows=[solve(m) for m in data]
    depth=collections.Counter(d for row in rows for d in row["depth"])
    return dict(models=rows,policies=len(rows)*16,action_pairs=len(rows)*64,
                depth_counts=dict(depth),flip_depths=dict(collections.Counter(r['flip_rounds'] for r in rows)),
                first_changed=sum(a==b for r in rows for a,b in zip(r["optimal"],r["from_flip"])),
                second_changed=sum(a!=b for r in rows for a,b in zip(r["second"],r["from_flip"])),
                smallest_gap_down_1e18=min(r["smallest_gap"] for r in rows),
                error_upper_1e18=max(r["max_error"] for r in rows))


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
