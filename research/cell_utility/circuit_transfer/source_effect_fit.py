"""Training split only for tool ranking. Repeated statistics are controls, never new samples."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import teachers as t
from teachers import NAMES,require


def slots(s):
    return s.source,s.x[0]


def match(stock):
    piles = {name:defaultdict(list) for name in NAMES}
    for name in NAMES:
        for s in stock[name]:
            require(s.y>0 and s.success and s.teacher==name,"training slot")
            piles[name][slots(s)].append(s)
    common = sorted(set.intersection(*(set(p) for p in piles.values())))
    one = {name:[] for name in NAMES}
    mixed = [[] for _ in NAMES]
    for code in common:
        n = min(len(piles[name][code]) for name in NAMES)
        segment = [sorted(piles[name][code],key=lambda s:s.sample)[:n] for name in NAMES]
        for name,rows in zip(NAMES,segment,strict=True):
            one[name].extend(rows)
        for shift in range(4):
            mixed[shift].extend(segment[(i+shift)%4][i] for i in range(n))
    union = sum(one.values(),[])
    counts = Counter(s.sample for s in union)
    require(len(counts)==len(union) and counts==Counter(s.sample for rows in mixed for s in rows),
            "rotation identity")
    sizes = Counter(map(slots,mixed[0]))
    require(sizes and all(Counter(map(slots,rows))==sizes for rows in (*one.values(),*mixed)),
            "matched totals")
    return one,mixed,union


def fit(rows,actions,roles,scale=1):
    require(scale in (1,4) and rows,"control")
    blocks = t.block(rows,actions)
    if scale==1:
        return np.asarray(t.train(blocks,roles))
    require(roles,"only paired control")
    answer = []
    for part in blocks:
        estimates = t.moments.solve(scale*part.g,scale*part.h)
        weights = np.rint(estimates*t.prefix.Q).astype(np.int64)
        require(np.max(np.abs(weights))<=8*t.prefix.Q,"range")
        # Rescaling both terms equals changing ridge 4 to 1 in real arithmetic.
        check = np.linalg.solve(part.g+np.eye(len(part.g)),part.h)
        require(np.allclose(estimates,check,rtol=1e-10,atol=1e-10),"replication")
        answer.append(weights)
    return np.asarray(answer)


def pack(rows,weights):
    return dict(rows=len(rows),teachers=[sum(s.teacher==name for s in rows) for name in NAMES],
                by_role=[sum(s.x[0]==k for s in rows) for k in range(2)],
                digest=sha256(weights.astype("<i8").tobytes()).hexdigest())


def setup(study):
    stock = {n:study.collect(n,0,True) for n in NAMES}
    calls = {n:[s for s in bank if s.y>0] for n,bank in stock.items()}
    one,rotations,union = match(calls)
    heads,record = {},{}
    def insert(id,rows,roles=True,scale=1):
        require(id not in heads,"reused id")
        w = fit(rows,study.actions,roles,scale)
        heads[id] = w
        record[id] = dict(pack(rows,w),scale=scale,roles=roles)
    for pool,teachers in {**{n:(n,) for n in NAMES},"all":NAMES}.items():
        for tools,folder in (("any",stock),("tool",calls)):
            rows = [s for name in teachers for s in folder[name]]
            for mode in ("plain","role"):
                insert(pool+"/"+tools+"/"+mode,rows,mode=="role")
        if pool!="all":
            insert(pool+"/repeated",calls[pool],scale=4)
            insert(pool+"/match",one[pool])
            insert(pool+"/match4",one[pool],scale=4)
    for index,rows in enumerate(rotations):
        insert("mix"+str(index),rows)
    insert("joint",union)
    return heads,record


def bind(folder):
    result,items = {},[]
    for domain in t.prefix.DOMAINS:
        study = t.prepare(folder,domain)
        heads,record = setup(study)
        result[domain] = record
        items.append((study,heads))
    return result,items


if __name__=="__main__":
    print(json.dumps(bind(Path(sys.argv[1]))[0],sort_keys=True,separators=(",",":")))
