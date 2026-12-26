"""Evaluate all four-source memory assignments with exact rational task weighting."""
from hashlib import sha256
from itertools import permutations,product
from math import lcm
from fractions import Fraction
from pathlib import Path
from time import process_time_ns as cpu
import json
import sys

import numpy as np

from compact import batch, development, q24, RIDGE
from prefix import DOMAINS, HERE, load
from memory import project, digest, dump
from edge_make import make
from edge_packet import FRAME, N, K, Receiver, need, unpack, work

TAGS = ("base","lag","actions","both")
QUARTERS = (0,1,2,3,4)


def active(state):
    return [*range(64),*(range(64,128) if state&1 else ()),
            *(range(128,192) if state&2 else ()),192]


def required(state):
    return [(0,),(0,1),(0,2),(0,1,2,3)][state]


def dense(x,y,k):
    # Independent raw-row construction from the original projection library.
    a = x.astype(float)
    return np.vstack((a.T@a,np.eye(k)[y].T@a)).astype("<i8")


def source_counts(messages,meta,slot,k,train,x):
    msg = unpack(messages)
    expected = [v["digest"] for v in meta["payloads"]]
    mask = train.group%4==slot
    rows = x[mask]
    ys = train.y[mask]
    costs = []
    matrices = []
    for state in range(4):
        want = required(state)
        # Exercise out-of-order delivery including the joint body before either parent.
        orders = list(permutations(want))
        sample = rows.copy()
        missing = sorted(set(range(N+1))-set(active(state)))
        sample[:,missing] = 0
        ref = dense(sample,ys,k)
        for perm in orders:
            receiver = Receiver(k,slot,expected)
            for j in perm:
                need(receiver.take(msg[j]) and not receiver.take(msg[j]),"idempotent")
            table = receiver.read(state)
            observed = np.vstack((np.array(table.gram),np.array(table.label).T)).astype("<i8")
            need(np.array_equal(observed,ref),"moments")
        matrices.append(observed)
        costs.append(sum(len(msg[j]) for j in want))
    return matrices,costs


def validated(train,domain,where=None):
    x = project(train,"both")
    tables,charges,proof = [],[],[]
    for slot in range(4):
        raw = make(train,slot)
        baseline,desc,_ = work(raw)
        if where:
            data = (where/f"{domain}{slot}.packet").read_bytes()
            need(data==baseline,"peer mismatch")
        else:
            data = baseline
        sub,costs = source_counts(data,desc,slot,train.actions,train,x)
        tables.append(sub)
        charges.append(costs)
        proof.append(dict(source=desc,charges=costs,packet=sha256(data).hexdigest()))
    return x,tables,charges,proof


def layout(data):
    plan = []
    for j in range(int(data.teacher.max())+1):
        keep = data.teacher==j
        groups = [np.flatnonzero(keep & (data.group==g)) for g in np.unique(data.group[keep])]
        denom = lcm(*map(len,groups))
        trials = [b for b in data.blocks() if keep[b.start]]
        need(len(groups)*4==len(trials),"trials")
        plan.append((groups,trials,denom*len(groups),[denom//len(g) for g in groups]))
    return plan


def grade(hit,plan):
    rows = []
    for groups,trials,_,scale in plan:
        counts = [int(hit[g].sum()) for g in groups]
        num = sum(n*t for n,t in zip(counts,scale,strict=True))
        rows.append([sum(counts),int(sum(hit[b].all() for b in trials)),num])
    return rows


def select(panel):
    rows = panel["rows"]
    budget = panel["extra"]
    divisor = panel["divisors"]
    def rank(r):
        mean = sum(Fraction(j[2],n) for j,n in zip(r[2],divisor,strict=True))
        return -mean,r[1],r[0]
    base = rows[0][2]
    results = {}
    for k in QUARTERS:
        limited = [r for r in rows if 4*r[1]<=k*budget]
        safe = [r for r in limited if all(a[2]>=b[2] for a,b in zip(r[2],base,strict=True))]
        results[str(25*k)] = dict(safe=len(safe),possible=len(limited),
                                 main=min(safe,key=rank)[0],free=min(limited,key=rank)[0])
    return results


def study(domain,train,data,phase,prior=None,where=None):
    need((phase=="dev" and prior is None) or (phase=="test" and prior is not None),"lock")
    need(not set(train.group)&set(data.group),"separate")
    begin = cpu()
    x,tables,costs,proof = validated(train,domain,where)
    z = project(data,"both")
    p = layout(data)
    prior_views = json.loads((HERE/f"mem_{phase}_{domain}.json").read_bytes())
    base_cost = sum(v[0] for v in costs)
    delta = sum(v[3] for v in costs)-base_cost
    records = []
    weights,orders,search = sha256(),sha256(),sha256()
    active_rows = [np.where(train.group%4==j)[0] for j in range(4)]
    t = cpu()
    for code in product(range(4),repeat=4):
        used = sum(costs[j][s] for j,s in enumerate(code))-base_cost
        merged = sum(tables[j][s] for j,s in enumerate(code))
        raw = x.copy()
        for ix,state in zip(active_rows,code,strict=True):
            if not state&1:
                raw[ix,64:128] = 0
            if not state&2:
                raw[ix,128:192] = 0
        need(np.array_equal(merged,dense(raw,train.y,train.actions)),"global")
        w = q24(np.linalg.solve(merged[:N+1]+RIDGE*np.eye(N+1),merged[N+1:].T))
        scores = z.astype(float)@w.astype(float)
        need(abs(scores).max()<2**52 and np.array_equal(scores,scores.astype("<i8")),"integer")
        y = scores.argmax(axis=1).astype(np.uint8)
        if len(set(code))==1:
            v = prior_views[TAGS[code[0]]]
            need(digest(w[active(code[0])])==v["profile"]["weights"]["direct"][0],"prior weights")
            need(digest(y)==v["metrics"]["direct"]["top"],"prior predictions")
        weights.update(w.tobytes())
        orders.update(y.tobytes())
        search.update(merged.tobytes())
        records.append([list(code),used,grade(y==data.y,p)])
    after = cpu()
    result = dict(rows=records,mandatory=base_cost,extra=delta,divisors=[g[2] for g in p],
                  weights=weights.hexdigest(),stats=search.hexdigest(),outputs=orders.hexdigest())
    if prior is not None:
        for key in ("weights","stats","mandatory","extra"):
            need(result[key]==prior[key],"dev binding")
        need(select(prior)==prior["budget"],"bad lock")
        result["budget"] = prior["budget"]
    else:
        result["budget"] = select(result)
    return result,proof,[t-begin,after-t]


def main(folder,phase,dest,where=None):
    dest.mkdir(mode=0o700)
    for domain in DOMAINS:
        col,train,dev = development(folder,domain)
        lock = None
        if phase=="test":
            data = batch(load(folder,domain,("score",)),col)
            lock = json.loads((HERE/f"link_dev_{domain}.json").read_bytes())
        else:
            data = dev
        result,proof,times = study(domain,train,data,phase,lock,where)
        (dest/f"link_{phase}_{domain}.json").write_bytes(dump(result)+b"\n")
        (dest/f"link_packets_{domain}.json").write_bytes(dump(proof)+b"\n")
        print(domain,times)


if __name__=="__main__":
    main(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]),Path(sys.argv[4]) if len(sys.argv)>4 else None)
