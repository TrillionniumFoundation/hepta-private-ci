"""One stream consumer. Receives only current forecasts, then the committed row's bit."""
import ctypes as ct
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import sys

U = 1<<22
N = 9


def pack(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"


def key(x):
    return sha256(pack(x)).hexdigest()


def put(folder,name,value):
    with (folder/name).open("xb") as f:
        f.write(pack(value))
        f.flush()
        os.fsync(f.fileno())
    directory = os.open(folder,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return key(value)


def require(test):
    if not test:
        raise ValueError("online order, identity or state")


def exchange(out):
    sys.stdout.buffer.write(pack(out))
    sys.stdout.buffer.flush()
    return json.loads(sys.stdin.buffer.readline(4096))


def mix(p,l,d):
    best = min(l)
    weights = [math.exp(-(x-best)/(2*U**2*d)) for x in l]
    return math.floor(.5+math.fsum(x*y for x,y in zip(p,weights,strict=True))/math.fsum(weights))


def run(folder,lib,pin,origin,start,stop,prior):
    require(sha256(lib.read_bytes()).hexdigest()==pin)
    add = ct.CDLL(str(lib.resolve())).trace_add
    add.argtypes = [ct.c_uint64]*5
    add.restype = ct.c_uint64
    if start==0:
        state = dict(next=0,parent=origin,loss=[0]*N,discount=[0]*N)
        require(put(folder,"s000",state)==prior)
    else:
        state = json.loads((folder/f"s{start:03d}").read_bytes())
        require(key(state)==prior and state["next"]==start)
    for i in range(start,stop):
        item = exchange(dict(ready=i,prior=prior))
        p = item["p"]
        require(item["i"]==i and len(p)==N and all(type(t)==int and 0<=t<=U for t in p))
        l,d = state["loss"],state["discount"]
        values = [(sum(p)+4)//9,mix(p,l,1),mix(p,d,16**i)]
        action = dict(i=i,prior=prior,p=p,mixed=values)
        proof = put(folder,f"p{i:03d}",action)
        reply = exchange(dict(issued=i,proof=proof))
        y = reply["y"]
        require(reply==dict(i=i,proof=proof,y=y) and type(y)==int and y in (0,1))
        updated = [add(a,b,U*y,y,0) for a,b in zip(l,p,strict=True)]
        change = [a-b for a,b in zip(updated,l,strict=True)]
        require(change==[(v-U*y)**2 for v in p])
        d = [15*a+16**(i+1)*b for a,b in zip(d,change,strict=True)]
        state = dict(next=i+1,parent=key(reply),loss=updated,discount=d)
        prior = put(folder,f"s{i+1:03d}",state)
    sys.stdout.buffer.write(pack(dict(stopped=stop,prior=prior)))


if __name__=="__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]),*sys.argv[3:5],int(sys.argv[5]),int(sys.argv[6]),
        sys.argv[7])
