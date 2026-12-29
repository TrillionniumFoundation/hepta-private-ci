"""Standalone lower witness. Collapse all prefixes except three into intervals."""
from fractions import Fraction as R
import itertools
import json
import math
from pathlib import Path
import sys

import numpy as np
from ..theta_q24_20261229.lock import inputs
from ..theta_q24_20261229.kernels import Q,need,sha


def down(x):
    y=float(x)
    return y if R(y)<=x else math.nextafter(y,-math.inf)


def witness(main):
    raw=(Path(__file__).resolve().parents[3]/"research/hcsn_theta_prefix_20261229/LOCK.json").read_bytes()
    d=json.loads(raw)
    m,u=inputs(main)
    w=d["weights"]
    need(all(type(z) is int and z>=0 for z in w) and sum(w)==Q,"simplex")
    c=list(itertools.accumulate(R(float(x))*Q for x in u))
    peak=max(abs(v-s) for v,s in zip(c,itertools.accumulate(w),strict=True))
    need(peak==R(d["history"]["radius"]),"radius")
    # For every smaller solution, each integer prefix must lie strictly inside.
    bounds=[(max(0,math.floor(s-peak)+1),min(Q,math.ceil(s+peak)-1)) for s in c[:-1]]
    need(all(0<=a<=b<=Q and b-a<2 for a,b in bounds),"domains")
    a=m.features(np.array([0.,.2]))
    x=[R(float(v)) for v in a[1]]
    y=R(float((a@m.weights)[1]))
    g=[i-j for i,j in itertools.pairwise(x)]
    need(min(g)>=0,"sorted")
    start=x[-1]-y+sum(i*k for (i,j),k in zip(bounds,g))/Q
    steps=[(j-i)*k/Q for (i,j),k in zip(bounds,g)]
    top=sorted(range(len(steps)),key=lambda i:-steps[i])[:3]
    slack=sum(z for i,z in enumerate(steps) if i not in top)
    result=[]
    for choice in itertools.product((0,1),repeat=3):
        low=start+sum(b*steps[i] for b,i in zip(choice,top))
        high=low+slack
        gap=max(low,-high,0)
        need(gap>R(1,10**10)+R(1,10**12),"interval intersects enlarged gate")
        result.append(dict(bits=choice,lo=str(low),hi=str(high),distance_floor=down(gap)))
    return dict(lock=sha(raw),radius=str(peak),varying=sum(i<j for i,j in bounds),indices=top,
                min_distance_floor=min(z["distance_floor"] for z in result),intervals=result)


if __name__=="__main__":
    print(json.dumps(witness(Path(sys.argv[1])),indent=2))
