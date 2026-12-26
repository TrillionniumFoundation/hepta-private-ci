"""Independent cold solution, never imported by the online numerical runner."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

from . import stream as s
from ..student_teacher_cert import oracle as exact
from ..student_teacher_span.basis import Basis


def rank(delta):
    h,_=s.unpack(delta,0)
    return len(Basis(h.tolist()).rows)


def solution(table):
    h,b=s.unpack(table)
    z=exact.solve(h.tolist(),b.tolist())
    head=tuple(map(round,z))
    digs=[F(1,2)-abs(u-v) for u,v in zip(z,head,strict=True)]
    s.check(min(digs)>=0 and max(map(abs,head))<=8*s.Q)
    return head,min(digs),digs.count(0)


def solve(tables):
    unique={}
    heads=[]
    margins=[]
    ties=0
    for row in tables:
        key=row.tobytes()
        if key not in unique:
            unique[key]=solution(row)
        head,margin,tie=unique[key]
        heads.append(head)
        margins.append(margin)
        ties+=tie
    s.check(heads==heads[::-1] and heads[0]==heads[216])
    raw=np.asarray(heads,dtype="<i4").tobytes()
    return raw,dict(systems=len(unique),heads=len(set(heads)),ties=ties,
                    margins=str(min(margins)),closest=float(min(margins)),
                    target=sha256(raw).hexdigest(),coefficients=len(tables)*s.w.N)


def run(receipt,output):
    start=s.clock.now()
    changes,tables=s.load(receipt)
    first=[rank(delta) for delta in changes[1:217]]
    all_ranks=first+first[::-1]
    s.check(max(first)<=22 and len(all_ranks)==432)
    cost=s.clock.timing(start)
    stamp=s.clock.now()
    raw,info=solve(tables)
    with output.open("xb") as file:
        file.write(raw)
    return dict(**info,stream=sha256(receipt.read_bytes()).hexdigest(),ranks=Counter(all_ranks),
                rank_digest=s.t.root(all_ranks)),dict(rank=cost,exact=s.clock.timing(stamp),total=s.clock.timing(start))


if __name__=="__main__":
    s.check(len(sys.argv)==4)
    s.t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
