"""Replace only the shared budget computation in an isolated test process."""
from pathlib import Path
import json
import sys
import time

import numpy as np

import cross_plan
from artifact_set import sealed_load
from cross_inputs import HERE, check, sha
from cross_worker import run

ONE = 1 << 40
LIMIT = 256*ONE
BAD = (1 << 64)-1
REFERENCE = cross_plan.shared_mass


def boundaries(fn):
    n = 0
    for c in (0,1,ONE,LIMIT-1,LIMIT,BAD):
        for a in (0,1,ONE,LIMIT-1,LIMIT,BAD):
            for b in (0,1,ONE,LIMIT-1,LIMIT,BAD):
                for f in (0,1,ONE//2,ONE,ONE+1,BAD):
                    expected = BAD
                    if c<LIMIT and a<=b<=LIMIT and f<=ONE:
                        expected = 0 if c<=a else f if c<=b else ONE
                    check(fn(c,a,b,f)==expected)
                    n += 1
    return n


def income(profits, mass):
    weights = np.clip(mass[:,None]-np.arange(9),0,1)
    return (weights*profits).sum(axis=1)


class Owner:
    def __init__(self, fn):
        self.fn = fn
        self.calls = 0
        self.rows = 0
        self.worst = 0.
        self.max_mass = 0.
        self.changed = 0

    def __call__(self, profit, budget):
        # No floating result is substituted for a rejected native answer.
        n = len(budget)
        m = np.floor(budget).astype(np.int64)
        f = np.rint((budget-m)*ONE).astype(np.int64)
        tail = profit[:,1]+profit[:,2]
        slot = m[:,None]-np.arange(9)
        check(np.all(np.isfinite(profit)) and np.all(profit>=0)
              and np.max(tail)<255 and np.max(profit[:,0])<255)
        v = np.rint(ONE*profit[:,0]).astype(np.int64)
        packed = np.rint(ONE*tail).astype(np.int64)
        def displaced(indices):
            raw = np.take_along_axis(packed,np.clip(indices,0,8),axis=1)
            return np.where(indices<0,LIMIT,np.where(indices>=9,0,raw))
        a,b = displaced(slot),displaced(slot-1)
        part = np.broadcast_to(f[:,None],(n,9))
        native = np.fromiter(map(self.fn,v.ravel().tolist(),a.ravel().tolist(),
                                 b.ravel().tolist(),part.ravel().tolist()),
                             dtype=np.uint64,count=n*9).reshape(n,9)
        check(np.all(native<=ONE))
        result = np.minimum(budget,native.sum(axis=1).astype(float)/ONE)
        self.calls += n*9
        self.rows += n
        real = REFERENCE(profit,budget)
        delta = abs(real-result)
        self.changed += int((delta>1e-10).sum())
        self.max_mass = max(self.max_mass,float(delta.max()))
        def value(h):
            return income(profit[:,0],h)+income(tail,budget-h)
        gap = float(np.max(value(real)-value(result)))
        check(gap<1e-9)
        self.worst = max(self.worst,gap)
        return result


def check_native(native, output):
    pinned = (HERE/"plant_share.json").read_bytes()
    check(pinned==(native/"manifest.json").read_bytes())
    item = json.loads(pinned)["artifacts"]["plant_share"]
    check(sha((HERE/item["source"]).read_bytes()) == item["source_sha256"])
    keep = []
    fn = sealed_load(native/"plant_share.so",item,keep,{"plant_share":4})["plant_share"]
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
    reference = json.loads((HERE/"cross_blocks.json").read_bytes())["split"]
    data = json.loads((output/"report.json").read_bytes())
    a = np.array([r[2] for r in data["rows"]]).reshape(64,16,4).mean(1)
    check(a.shape==(64,4))
    return dict(calls=owner.calls,rows=owner.rows,change_above_1e_minus_10=owner.changed,
                maximum_gain_loss=owner.worst,maximum_mass_shift=owner.max_mass,
                boundary_cases=count,archive=data["archived_sha256"],wall_ns=elapsed,
                replay_error=data["max_error"],score=float(a.mean()),
                max_block_family_delta=float(np.max(abs(a-np.asarray(reference)))))


if __name__=="__main__":
    print(json.dumps(check_native(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True))
