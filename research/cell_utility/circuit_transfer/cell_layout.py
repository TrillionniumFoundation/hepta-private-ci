"""Equal-capacity exchange of action columns using only sets of overlapping intervals."""
from hashlib import sha256
from operator import or_
from functools import reduce
from pathlib import Path
from statistics import median
import json
import sys

import numpy as np
import sparse_replay as base

s,m,check = base.ss,base.m,base.check
START = tuple(j//15 for j in range(60))
SIZES = (2320,2200,2130,1990)
COLUMN_BYTES = 4*(64+2080)
COST = s.REQUEST.size+s.REPLY.size


def masks(choices):
    # Omit confident inputs. Bit t denotes an unresolved decision, even when
    # two requests have identical candidate sets.
    a = choices[choices.sum(axis=1)>1]
    bits = np.packbits(a.T,axis=1,bitorder="little")
    return tuple(int.from_bytes(col.tobytes(),"little") for col in bits)


def owners(layout):
    groups = [[j for j,v in enumerate(layout) if v==i] for i in range(4)]
    check(len(layout)==60 and all(len(g)==15 for g in groups))
    return groups


def loads(bits,layout):
    return [reduce(or_,(bits[j] for j in group),0).bit_count() for group in owners(layout)]


def greedy(bits):
    layout,counts,scores = [-1]*60,[0]*4,[0]*4
    for j in sorted(range(60),key=lambda j:(-bits[j].bit_count(),j)):
        k = min((t for t in range(4) if counts[t]<15),key=lambda t:(scores[t],t))
        layout[j] = k
        scores[k] += bits[j].bit_count()
        counts[k] += 1
    return tuple(layout)


def perm(r):
    order = sorted(range(60),key=lambda j:sha256(f"cell-place-216/{r}/{j}".encode()).digest())
    out = [0]*60
    for n,j in enumerate(order):
        out[j] = n//15
    return tuple(out)


def criterion(counts):
    return sum(counts)+max(counts)


def step(bits,current):
    start = loads(bits,current)
    value = criterion(start)
    drop = [0]*60
    for group in owners(current):
        for j in group:
            drop[j] = reduce(or_,(bits[i] for i in group if i!=j),0)
    best = None
    for i,k in enumerate(current):
        for j in range(i+1,60):
            h = current[j]
            if k==h:
                continue
            updated = start.copy()
            updated[k] = (drop[i]|bits[j]).bit_count()
            updated[h] = (drop[j]|bits[i]).bit_count()
            candidate = (criterion(updated),sum(updated),i,j)
            if candidate[0]<value and (best is None or candidate<best):
                best = candidate
    return best


def learn(bits):
    layout = list(START)
    costs = [criterion(loads(bits,layout))]
    while True:
        move = step(bits,layout)
        if not move:
            return tuple(layout),costs
        target,_,i,j = move
        layout[i],layout[j] = layout[j],layout[i]
        check(target==criterion(loads(bits,layout)) and target<costs[-1])
        costs.append(target)


def apply(exact,candidates,layout):
    # Independently merge exact winners of the participating cells only.
    n = len(candidates)
    unresolved = candidates.sum(axis=1)>1
    got = candidates.argmax(axis=1)
    replies = np.zeros((n,60),dtype=bool)
    counts = []
    for group in owners(layout):
        rows = np.flatnonzero(unresolved & candidates[:,group].any(axis=1))
        ix = np.asarray(group)
        local = exact[np.ix_(rows,ix)].argmax(axis=1)
        replies[rows,ix[local]] = True
        counts.append(len(rows))
    check(np.array_equal(replies.any(axis=1),unresolved))
    j = np.flatnonzero(unresolved)
    got[j] = np.where(replies[j],exact[j],np.iinfo(np.int64).min).argmax(axis=1)
    check(np.array_equal(got,exact.argmax(axis=1)))
    check(counts==loads(masks(candidates),layout))
    return counts


def evaluate(exact,candidates,previous=None):
    check(sum(SIZES)==len(candidates)==len(exact))
    variants = [perm(r) for r in range(99)]
    total = [0]*len(variants)
    folds,layouts = [],[]
    start = 0
    for i,n in enumerate(SIZES):
        train = np.ones(len(candidates),dtype=bool)
        train[start:start+n] = False
        dev = masks(candidates[train])
        learned,costs = learn(dev)
        layouts.append(learned)
        hold = candidates[~train]
        ref = exact[~train]
        bits = masks(hold)
        summary = {}
        choices = dict(original=START,frequency=greedy(dev),learned=learned)
        if previous is not None:
            choices["frozen"] = previous[i]
        for key,order in choices.items():
            counts = apply(ref,hold,order)
            moved = sum(a!=b for a,b in zip(order,START))
            summary[key] = dict(order="".join(map(str,order)),counts=counts,edges=sum(counts),
                peak=max(counts),moved=moved,install=COLUMN_BYTES*moved+(60 if moved else 0))
        for r,order in enumerate(variants):
            total[r] += sum(loads(bits,order))
        items = hold.sum(axis=1)
        lower = sum((int(x)+14)//15 for x in items if x>1)
        check(lower<=min(obs["edges"] for obs in summary.values()))
        folds.append(dict(n=n,uncertain=int(sum(items>1)),lower=lower,train_cost=costs,
                          methods=summary,actions=m.digest(ref.argmax(axis=1).tolist())))
        start += n
    sums = {method:sum(f["methods"][method]["edges"] for f in folds)
            for method in folds[0]["methods"]}
    sums["random_median"] = median(total)
    saves = all(f["methods"]["learned"]["edges"]<f["methods"]["original"]["edges"] for f in folds)
    saves &= sums["learned"]<min(sums["frequency"],sums["random_median"])
    peak = all(f["methods"]["learned"]["peak"]<=f["methods"]["original"]["peak"] for f in folds)
    cheaper = all((f["methods"]["original"]["edges"]-f["methods"]["learned"]["edges"])*COST
                  > f["methods"]["learned"]["install"] for f in folds)
    return dict(folds=folds,summary=sums,random_totals=total,saves=saves,
                peak_pass=peak,quality_gate=bool(saves and peak),pays_one_transfer=cheaper),layouts


def study(paths):
    data = base.dataset(*paths)
    z = s.encode_inputs(data[5][472:])
    frozen = json.loads((m.HOME/"sparse_score.json").read_bytes())["states"]
    results = {}
    for state in (7,3,1,2,4,5,6):
        parent,w = s.weights(*base.model_at(data,state))
        exact = s.scores(z,parent,w)
        _,lo,hi = s.interval(z,parent,s.quantize(w,8))
        candidates = s.admit(lo,hi)
        result,orders = evaluate(exact,candidates,full if state==3 else None)
        if state==7:
            full = orders
        old = frozen[str(state)]["values"]["8"]
        check(result["summary"]["original"]==old["edges"])
        check(sum(f["uncertain"] for f in result["folds"])==len(z)-old["local"])
        results[str(state)] = result
    return dict(states=results,column_bytes=COLUMN_BYTES,message_bytes=COST,
                measured_network=False,independent_owners=False)


if __name__=="__main__":
    print(m.encode(study(list(map(Path,sys.argv[1:])))).decode())
