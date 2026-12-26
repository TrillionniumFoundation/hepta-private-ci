"""Cold rational oracle per distinct reconstructed system. No controller may inspect it to pick a head."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import sys

from . import sources as s
from transfer_domain.exact import exact_scaled
from prefix import Q,root

a,c,check=s.a,s.c,s.check


def solve(h,b):
    gram=[[value-4*int(i==j) for j,value in enumerate(row)] for i,row in enumerate(h)]
    return exact_scaled(gram,[b],[[0]*len(b)])[0]


def tie(y):
    # H-4I is the Gram of one shared binary row, plus 2756 and 12148 singleton rows.
    h=[[2761,1],[1,12153]]
    z=solve(h,[y,0])
    check(h[0][0]*h[1][1]-1==2*Q)
    check(z==[F(12153*y,2),F(-y,2)])
    return dict(rhs=y,exact=list(map(str,z)),rounded=list(map(round,z)))


def run(repo):
    begin=a.tick()
    (unique,order,tags),times=s.load(repo)
    stamp=a.tick()
    outcomes=[]
    ready={}
    margins=[]
    for key,(h,b,_,q) in unique.items():
        z=solve(h,b)
        target=tuple(map(round,z))
        gap=min(F(1,2)-abs(x-y) for x,y in zip(z,target,strict=True))
        check(gap>=0 and max(map(abs,target))<=c.LIMIT)
        ready[key]=dict(ties=sum(abs(x-y)==F(1,2) for x,y in zip(z,target,strict=True)),
                        different=sum(x!=y for x,y in zip(q,target,strict=True)))
        margins.append(gap)
        outcomes.append((key,target))
    report={}
    for tag in ("base","withdraw","swap","all"):
        ids=[v for v,k in zip(order,tags,strict=True) if tag in (k,"all")]
        info=Counter()
        for key in ids:
            info.update(ready[key])
        report[tag]=dict(events=len(ids),unique=len(set(ids)),coefficients=len(ids)*c.N,**info)
    summary=dict(summary=report,systems=len(unique),smallest_gap=str(min(margins)),
                 smallest_gap_float=float(min(margins)),ordered=root(outcomes),
                 examples=[tie(v) for v in (1,3)],oracle=sha256((c.HERE/"../../transfer_domain/exact.py").read_bytes()).hexdigest())
    return summary,dict(reconstruct=times,rational=a.elapsed(stamp),total=a.elapsed(begin))


if __name__=="__main__":
    s.s.m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
