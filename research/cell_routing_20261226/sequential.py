"""Two one-sided sequential decisions under a fixed finite-population experiment."""
from hashlib import sha256
import json
import random
from statistics import median
import sys
from pathlib import Path

import numpy as np

from grow_routes import classify
from growth_eval import parts
from growth_fit import signature
from growth_world import CASES,Laboratory
from prefix import HERE,require
from readout_gate import PIN
from validate_routes import SIZE,BAD,cube,targets

GOOD = 1966
THRESHOLD = 7680
SCALE = 1<<96
OFFSET = 90261226


def without_replacement(n,seed):
    gen = random.Random(seed)
    swaps = {}
    for i in range(n-1,-1,-1):
        key = gen.randrange(i+1)
        selected = swaps.get(key,key)
        swaps[key] = swaps.get(i,i)
        yield selected


def decide(events,n=SIZE,g=GOOD,b=BAD,bound=THRESHOLD):
    """Accept is 1. Each update rounds down, applying a more conservative stopping test."""
    require(0<=g<b<=n and type(bound) is int and bound>1,"threshold")
    accept = reject = SCALE
    e,h = 0,0
    for v in events:
        require(type(v) is bool,"binary outcome")
        if v:
            e += 1
            if e>g:
                return e+h,e,0
            ng,nb = g-e+1,b-e+1
        else:
            h += 1
            if h>n-b:
                return e+h,e,1
            ng,nb = n-g-h+1,n-b-h+1
        accept = accept*ng//nb
        reject = reject*nb//ng
        if accept>=bound*SCALE:
            return e+h,e,1
        if reject>=bound*SCALE:
            return e+h,e,0
    raise ValueError("sample ended without decision")


def summary(rows):
    spent = [r[0] for r in rows]
    return dict(observations=sum(spent),median=median(spent),maximum=max(spent),
                accepted=sum(v[2] for v in rows),tests=len(rows))


def stress():
    result = {}
    for count in (GOOD-1,GOOD,GOOD+1,(GOOD+BAD)//2,BAD-1,BAD,BAD+1):
        rows = []
        for trial in range(64):
            positions = without_replacement(SIZE,OFFSET+100000+count*100+trial)
            rows.append(decide(j<count for j in positions))
        result[str(count)] = summary(rows)
    return result


def run(folder):
    previous = (HERE/"readout_result.json").read_bytes()
    lock = (HERE/"growth_lock.json").read_bytes()
    require(sha256(previous).hexdigest()=="7ab2f11616e6d47cf953fb483584c320bacc7b5e6e1726b986d784446f32d14f"
            and sha256(lock).hexdigest()==PIN,"earlier panels")
    frozen = json.loads(lock)
    old = json.loads(previous)["ledger"]["rows"]
    for k,v in frozen["code"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest()==v,"model implementation")
    x = cube()
    addresses,records = [],[]
    for j in range(CASES):
        key = f"{j}_0"
        world = Laboratory(j,False)
        with np.load(folder/(key+".npz"),allow_pickle=False) as f:
            model = {k:f[k] for k in f.files}
        require(signature(model)==frozen[key],"source")
        for c,m in enumerate(parts(model,"probe")):
            pos = 6*j+c
            y = classify(m,"compiled",x)
            require(np.array_equal(y,world.response(c)(x)),"base map")
            addresses.append(sorted(world.locations[c].tolist()) if world.arity[c]==3 else [])
            line = []
            for variant,t in enumerate(targets(world,c,x)):
                err = t!=y
                require(int(err.sum())==old[pos][variant][0],"changed population")
                order = without_replacement(SIZE,OFFSET+4*pos+variant)
                line.append(decide(bool(err[i]) for i in order))
            records.append(line)
    result = {"schema":"N, errors seen, accept", "triple":addresses, "runs":records,
              "by_case":[summary([r[c] for r in records]) for c in range(4)],
              "stress":stress(),"code":{f:sha256((HERE/f).read_bytes()).hexdigest()
                for f in ("sequential.py","SEQUENTIAL_PLAN.md","validate_routes.py")}}
    print(json.dumps(result,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    run(Path(sys.argv[1]))
