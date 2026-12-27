"""Independent log-only proposal. No gradient calls, no trajectory generator."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from editor import Replay,choose,posterior,score,require,unpack

def contrast(features,w,y):
    return sum((2*int(v)-1)*F(float(u)) for u,v in zip(features@w,y,strict=True))

def empirical(rows,swap):
    r=[]
    n=0
    for row in rows:
        _,_,z,y=unpack(row)
        n+=len(row['actions'])
        orig=0 if y is None else 2*row['success']-1
        r.append((-orig if swap else orig)-F(float(z[3])))
    require(len(r)==20,'20 rows')
    return sum(r)/20+min(r)/4-F(n,2000)

def solve(packet):
    require(set(packet)=={'source','target','policy'} and len(packet['source'])==100,'input')
    base=Replay(packet['policy'])
    source=base.features(packet['source'])
    target=base.features(packet['target'])
    k=choose(posterior(score(target)),int(np.argmax(score(source)))==0,.8)
    h,y=target[2:]
    s=k//2
    d=contrast(h[s],base.w,y)
    d0=contrast(h[0],base.w,y)
    return dict(primary=k,analytic=2*s+int(d<0),only=int(d0<0),
                empirical=int(empirical(packet['target'],1)>empirical(packet['target'],0)),
                min_abs=float(min(abs(d),abs(d0))))

if __name__=='__main__':
    print(json.dumps(solve(json.load(sys.stdin)),allow_nan=False,sort_keys=True))
