"""Finite-panel identification with tied same-action outcomes."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random
import sys

from artifact_set import sealed_load

HERE = Path(__file__).resolve().parent
M = 10**6
NA = M+1
BAD = 2**64-1


def check(condition):
    if not condition:
        raise ValueError("invalid action interval evidence")


class Range:
    def __init__(self, native):
        raw = (HERE/"actionrange.json").read_bytes()
        check(sha256(raw).hexdigest()=="29cc4c7f9e9eec457485e8960e7981eecbfc102f045a683f4ec8e22ee1a306d2")
        check(raw == (native/"manifest.json").read_bytes())
        item = json.loads(raw)["artifacts"]["actionrange"]
        check(sha256((HERE/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        self.keep = []
        self.op = sealed_load(native/"actionrange.so",item,self.keep,{"actionrange":5})["actionrange"]
        self.calls = 0

    def __call__(self, old, new, parent_price, child_price, distinct):
        args = (old,new,parent_price,child_price,distinct)
        check(all(type(x) is int and 0<=x<=BAD for x in args))
        raw = self.op(*args)
        self.calls += 1
        if raw==BAD:
            return None
        high,low = divmod(raw,2**32)
        check(low<=high<=4*M)
        return low-2*M,high-2*M


def extremes(x,y,p,q,distinct):
    if distinct not in (0,1) or max(x,y)>NA or max(p,q)>M or (not distinct and x!=y):
        return None
    def outcomes(value):
        return (0,M) if value==NA else (value,)
    gain = [(b-q)-(a-p) for a,b in product(outcomes(x),outcomes(y)) if distinct or a==b]
    return min(gain),max(gain)


def qualify(path):
    native = Range(path)
    inputs = [0,1,19,20,21,M-1,M,NA,NA+1,BAD]
    fees = [0,1,20,M-1,M,NA,BAD]
    good = rejected = shared = zero = 0
    packed = sha256()
    def test(row):
        nonlocal good,rejected,shared,zero
        value = native(*row)
        check(value==extremes(*row))
        packed.update((repr((row,value))+"\n").encode())
        if value is None:
            rejected += 1
            return
        good += 1
        shared += int(not row[-1])
        zero += int(value[0]==value[1])
        x,y,p,q,d = row
        check(native(y,x,q,p,d)==(-value[1],-value[0]))
        if x==NA or y==NA:
            for a,b in [(0,0),(M,0),(0,M),(M,M)]:
                if not d and a!=b:
                    continue
                gain = native(a if x==NA else x,b if y==NA else y,p,q,d)
                check(gain and value[0]<=gain[0]==gain[1]<=value[1])
    for row in product(inputs,inputs,fees,fees,[0,1,2,BAD]):
        test(row)
    gen = random.Random(427133)
    for _ in range(10000):
        x,y,p,q = [gen.randrange(M+1) for _ in range(4)]
        if gen.randrange(3)==0:
            x = NA
        if gen.randrange(3)==0:
            y = NA
        d = gen.randrange(2)
        test((x,y if d else x,p,q,d))
    for bad in [-1,BAD+1,0.5,True]:
        try:
            native(bad,NA,0,0,1)
        except ValueError:
            continue
        raise ValueError("invalid host word accepted")
    check(native(M,NA,0,0,1)==(-M,0))
    check(native(NA,NA,0,0,0)==(0,0))
    check(native(NA,NA,0,0,1)==(-M,M))
    return dict(valid=good,invalid=rejected,shared=shared,point=zero,
                calls=native.calls,table=packed.hexdigest())


if __name__=="__main__":
    print(json.dumps(qualify(Path(sys.argv[1])),sort_keys=True))
