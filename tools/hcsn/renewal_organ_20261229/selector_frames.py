"""Predeclared rotating panel tasks. Independent streams for task, noise and UI rendering."""
from itertools import permutations
from random import Random
import hashlib,json
SEED=3074183
BASE=(1,4,0,6,2,5,3)
ROUNDS=64
POLICIES=('truth','bandit')
CANDIDATES=[[],[]]
for p in permutations(range(7)):
    CANDIDATES[int(sum(i!=v for i,v in enumerate(p))<=2)].append(p)

def series(mode):
    assert mode in POLICIES
    # Both modes use identical schedules. Private noise is indexed by selected policy.
    gen=Random(SEED)
    noise=Random(SEED+1)
    truth=BASE
    for i in range(ROUNDS):
        local=(i//16)%2==0
        step=gen.choice(CANDIDATES[int(local)])
        truth=tuple(truth[j] for j in step)
        flips=(0,0) if mode=='truth' else (noise.randrange(29),noise.randrange(29))
        yield truth,flips

def digest(mode):
    return hashlib.sha256(json.dumps(list(series(mode)),separators=(',',':')).encode()).hexdigest()
