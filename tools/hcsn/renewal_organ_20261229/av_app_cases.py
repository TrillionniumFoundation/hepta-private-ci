"""Precommitted test and renderer seeds. No reference to any policy."""
from pathlib import Path
from random import Random
from hashlib import sha256
from itertools import permutations
import json

ROOT=Path(__file__).resolve().parent
MODES=('truth','bandit')
FAMILIES=('blocks','cycle','motif','mixture')
N=64
P=tuple(permutations(range(7)))
GROUP=tuple(tuple(p for p in P if (sum(i!=v for i,v in enumerate(p))<=2)==y) for y in (0,1))


def compact(x):return json.dumps(x,separators=(',',':'),sort_keys=True).encode()
def pin(x):return sha256(compact(x)).hexdigest()
def seed(k,purpose,t=0):return int.from_bytes(sha256(f'av-full-post-3/{k}/{purpose}/{t}'.encode()).digest()[:8],'big')


def pattern(k):
    r=Random(seed(k,'cycle'))
    if k==0:return [1-(i//16)%2 for i in range(N)]
    two=k==1 or (k==3 and r.randrange(2)==1)
    d=r.randint(2,32)
    if two:
        a=r.randrange(1,d)
        phase=r.randrange(d)
        return [int((phase+i)%d<a) for i in range(N)]
    bits=[r.randrange(2) for _ in range(d)]
    if k==2 and len(set(bits))==1:bits[-1]^=1
    return [bits[i%d] for i in range(N)]


def schedule(k,mode):
    r=Random(seed(k,'task'))
    errors=Random(seed(k,'errors'))
    prev=start=r.choice(P)
    series=[]
    for y in pattern(k):
        step=r.choice(GROUP[y])
        prev=tuple(prev[j] for j in step)
        pair=(0,0) if mode=='truth' else (errors.randrange(29),errors.randrange(29))
        series.append((prev,pair))
    return start,series


def names():
    return [(k,m) for k in range(len(FAMILIES)) for m in MODES]


def plan():
    return [dict(family=FAMILIES[k],mode=m,sha256=pin(schedule(k,m))) for k,m in names()]


if __name__=='__main__':print(json.dumps(plan(),sort_keys=True,indent=1))
