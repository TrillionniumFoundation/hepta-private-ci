"""Validate HIA's centered signed transition independently with Python integers."""
from itertools import product
from pathlib import Path
from random import Random
import hashlib
import json
import struct
import sys
from artifact_set import sealed_load

ROOT=Path(__file__).resolve().parent
Q=1<<31
H=Q//2
LIMIT=122*Q//125
BAD=2**64-1


def check(v):
    if not v:
        raise ValueError("invalid signed transition")


def open_step(native,keep):
    manifest=(ROOT/"delta31.json").read_bytes()
    check(manifest==(native/"manifest.json").read_bytes())
    item=json.loads(manifest)["artifacts"]["delta31"]
    check(hashlib.sha256((ROOT/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
    return sealed_load(native/"delta31.so",item,keep,{"delta31":3})["delta31"]


def pack(x,y):
    return (x<<32)|y


def scalar(x,y,p,t,z):
    if not (0<=x<=Q and 0<=y<=Q and p+t<=LIMIT and z<=LIMIT):
        return BAD
    update=lambda a:H+(a+H)//Q
    return pack(update(p*(x-H)+t*(y-H)),update(z*(y-H)))


def audit(native):
    keep=[]
    fn=open_step(native,keep)
    digest=hashlib.sha256()
    ok=bad=0
    def one(x,y,p,t,z):
        nonlocal ok,bad
        out=fn(pack(x,y),pack(p,t),z)
        check(out==scalar(x,y,p,t,z))
        if out==BAD:
            bad+=1
        else:
            ok+=1
            if x==y==H:
                check(out==pack(H,H))
        digest.update(struct.pack("<QQQQ",pack(x,y),pack(p,t),z,out))
        return divmod(out,1<<32)
    states=(0,1,H-1,H,H+1,Q-1,Q,Q+1,2**32-1)
    slopes=(0,1,H,LIMIT-1,LIMIT,LIMIT+1,Q,2**32-1)
    for row in product(states,states,slopes,slopes,(*slopes,BAD)):
        one(*row)
    gen=Random(139420875)
    steps=0
    for _ in range(256):
        x=gen.randrange(Q+1)
        y=gen.randrange(Q+1)
        for _ in range(256):
            p=gen.randrange(LIMIT+1)
            t=gen.randrange(LIMIT-p+1)
            z=gen.randrange(LIMIT+1)
            x,y=one(x,y,p,t,z)
            check(x<=Q and y<=Q)
            steps+=1
    # Equal and opposite half increments must both round toward +infinity.
    check(one(H+1,H-1,H,0,H)==(H+1,H))
    check(one(H-1,H+1,H,0,H)==(H,H+1))
    return dict(accepted=ok,refused=bad,trajectory_steps=steps,sha256=digest.hexdigest())


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True))
