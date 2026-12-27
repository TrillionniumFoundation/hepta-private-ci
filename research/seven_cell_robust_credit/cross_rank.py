"""Exact nonnegative binary64 cost ordering for the HIA allocation decision."""
from pathlib import Path
import json
import sys
import time

import numpy as np

import cross_plan
from artifact_set import sealed_load
from cross_inputs import HERE,check,sha
from cross_worker import run


INF = 0x7ff0000000000000
BAD = (1 << 64)-1
REFERENCE = cross_plan.shared_mass


def boundaries(fn):
    n = 0
    points = (0,1,2,2**52-1,2**52,2**52+1,INF-2,INF-1,INF,INF+1,1<<63,BAD)
    for c in points:
        for a in points:
            for b in points:
                expected = BAD
                if c<INF and a<=b<=INF:
                    expected = 0 if c<=a else 1 if c<=b else 2
                check(fn(c,a,b)==expected)
                n += 1
    return n


class Owner:
    def __init__(self, fn):
        self.fn = fn
        self.calls = 0
        self.rows = 0

    def __call__(self,profit,budget):
        check(profit.dtype==np.float64 and budget.dtype==np.float64)
        check(np.all(np.isfinite(profit)) and np.all(profit>=0))
        n = len(budget)
        m = np.floor(budget).astype(np.int64)
        frac = (budget-m)[:,None]
        tail = profit[:,1]+profit[:,2]
        check(np.isfinite(tail).all())
        slot = m[:,None]-np.arange(9)
        c = abs(profit[:,0]).view(np.uint64)
        def displaced(j):
            raw = np.take_along_axis(tail,np.clip(j,0,8),axis=1)
            return np.abs(np.where(j<0,np.inf,raw)).view(np.uint64)
        a,b = displaced(slot),displaced(slot-1)
        choice = np.fromiter(map(self.fn,c.ravel().tolist(),a.ravel().tolist(),
                                 b.ravel().tolist()),dtype=np.uint64,count=n*9).reshape(n,9)
        check(np.all(choice<=2))
        amount = (choice>=1)*frac + (choice==2)*(1-frac)
        result = np.minimum(budget,amount.sum(axis=1))
        check(result.tobytes()==REFERENCE(profit,budget).tobytes())
        self.calls += n*9
        self.rows += n
        return result


def verify(native,output):
    pinned = (HERE/"plant_rank.json").read_bytes()
    check(pinned==(native/"manifest.json").read_bytes())
    item = json.loads(pinned)["artifacts"]["plant_rank"]
    check(sha((HERE/item["source"]).read_bytes())==item["source_sha256"])
    keep = []
    fn = sealed_load(native/"plant_rank.so",item,keep,{"plant_rank":3})["plant_rank"]
    count = boundaries(fn)
    owner = Owner(fn)
    cross_plan.shared_mass = owner
    start = time.monotonic_ns()
    try:
        run("split",output,False)
    finally:
        cross_plan.shared_mass = REFERENCE
    elapsed = time.monotonic_ns()-start
    check(owner.calls==4096*64*12*9)
    reference = json.loads((HERE/"cross_rog.json").read_bytes())["receipts"]["split"]["trace"]
    data = json.loads((output/"report.json").read_bytes())
    check(reference==data["archived_sha256"])
    return dict(calls=owner.calls,rows=owner.rows,boundary_cases=count,archive=reference,
                replay_error=data["max_error"],wall_ns=elapsed)


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True))
