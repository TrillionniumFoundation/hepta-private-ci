"""Native bounded scalar ridge regression with an exact integer reference."""
import ctypes as ct
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random
import sys

from writers import ensure

Q = 1<<22
MAX = 1<<59
ERROR = MAX+1
START = (Q*Q,Q*Q//2,0)
HERE = Path(__file__).resolve().parent


def add(state,q,c,y):
    a,p,m = state
    d = (c-q)*(Q*y-q)
    return a+(c-q)**2,p+max(0,d),m+max(0,-d)


def mix(state,q,c):
    a,p,m = state
    b = max(0,min(a,p-m))
    w = ((b>>18)*Q+((a>>18)//2))//(a>>18)
    y = ((Q-w)*q+w*c+Q//2)//Q
    # Exact |p_native/Q - p_ideal| <= 2^-26 + 2^-22.
    ensure(abs((y-q)*a-b*(c-q))*16<=17*a,"quantization envelope")
    return y,w


class Native:
    def __init__(self,folder):
        manifests = json.loads((HERE/"trace_build.json").read_bytes())["modules"]
        for name,record in manifests.items():
            path = (folder/(name+".so")).resolve()
            ensure(sha256(path.read_bytes()).hexdigest()==record["shared_sha256"],"changed library")
            func = getattr(ct.CDLL(str(path)),name)
            func.argtypes = [ct.c_uint64]*5
            func.restype = ct.c_uint64
            setattr(self,name,func)
        self.updates = self.predictions = 0

    def step(self,state,q,c,y):
        got = tuple(self.trace_add(value,q,c,y,i) for i,value in enumerate(state))
        ensure(max(got)<=MAX and got==add(state,q,c,y),"transition")
        self.updates += 3
        return got

    def predict(self,state,q,c):
        raw = self.trace_mix(*state,q,c)
        got = raw% (2*Q),raw>>23
        ensure(got==mix(state,q,c),"native projection")
        self.predictions += 1
        return got


def check(folder):
    kernel = Native(folder)
    edge = (0,1,Q//2-1,Q//2,Q//2+1,Q-1,Q)
    cases = [START,(Q*Q,0,MAX),(MAX,MAX,0),(MAX,0,0),(MAX,MAX,MAX),
             (Q*Q+262143,Q*Q-1,0),(MAX-1,MAX-2,1)]
    for state,q,c in product(cases,edge,edge):
        kernel.predict(state,q,c)
    for q,c,y in product(edge,edge,range(2)):
        kernel.step(START,q,c,y)
    invalid = 0
    for i,v in enumerate((MAX+1,Q+1,Q+1,2,3)):
        row = [0,0,0,0,0]
        row[i] = v
        ensure(kernel.trace_add(*row)==ERROR,"adder validation")
        invalid += 1
    for row in ((MAX,0,1,0,0),(MAX,0,1,1,1),(MAX,1,2,0,2)):
        ensure(kernel.trace_add(*row)==ERROR,"saturation")
        invalid += 1
    for i,v in enumerate((MAX+1,MAX+1,MAX+1,Q+1,Q+1,START[0]-1)):
        row = [*START,0,0]
        row[i%5] = v
        ensure(kernel.trace_mix(*row)==ERROR,"mixer validation")
        invalid += 1
    rng = random.Random(2026122406)
    for _ in range(40):
        state = START
        for _ in range(1024):
            q,c = rng.randrange(Q+1),rng.randrange(Q+1)
            kernel.predict(state,q,c)
            state = kernel.step(state,q,c,rng.randrange(2))
    for _ in range(50000):
        a = rng.randrange(Q*Q,MAX+1)
        p = rng.randrange(MAX+1)
        m = rng.randrange(MAX+1)
        kernel.predict((a,p,m),rng.randrange(Q+1),rng.randrange(Q+1))
    return dict(invalid=invalid,predictions=kernel.predictions,update_calls=kernel.updates)


if __name__=="__main__":
    print(json.dumps(check(Path(sys.argv[1])),indent=2,sort_keys=True))
