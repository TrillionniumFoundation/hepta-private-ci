"""Exogenous codebook substitutions not supplied to the tracker."""
import random,json
from hashlib import sha256
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from track_cases import A0,B0,change
SEED=4883927
N=128


def suite():
    rng=random.Random(SEED)
    noise=random.Random(5019871)
    a,b=A0,B0
    for step in range(N):
        c=change(rng,'single' if step%3==0 else 'double')
        x=list(a)
        y=list(b)
        for i in range(16):
            x[i]=c[a[i]]
            y[c[i]]=b[i]
        a,b=tuple(x),tuple(y)
        yield a,b,tuple(sorted(noise.sample(range(1,33),2)))


def manifest():
    return dict(n=N,seed=SEED,sha256=sha256(json.dumps(list(suite()),separators=(',',':')).encode()).hexdigest(),
     observation='A source rows with old value under 8, B queried action labels with old preimage at least 8',
     metrics=['clicks','unqueried labels correct','changed unqueried labels correct','writes'])
