"""Match the retail training position histogram to the original aviation labels."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

from prefix import DOMAINS,root
from . import adapter as h, train

FILES = ("MATCH.md","match.py","test_match.py","models.json")


def batches(rows):
    return Counter(r[0] for r in rows)


def frequency(rows):
    return sorted(Counter(z[2] for z in rows).values())


def select(original,demand,allowed=None):
    remaining = Counter(demand)
    chosen = []
    for item in sorted(original):
        if allowed is not None and item[2] not in allowed:
            continue
        if remaining[item[0]]>0:
            chosen.append(item)
            remaining[item[0]] -= 1
    return chosen if batches(chosen)==demand else None


def matched(air,retail):
    demand = batches(air)
    simple = select(retail,demand)
    reference = frequency(air)
    h.check(len(reference)==3)
    owners = sorted({x[2] for x in retail},key=lambda owner:root(["post-turn-owner",owner]))
    feasible = 0
    diagnostics = Counter()
    opt = {}
    for group in combinations(owners,3):
        result = select(retail,demand,group)
        if not result:
            continue
        shape = frequency(result)
        if len(shape)!=3:
            continue
        error = sum(abs(x-y) for x,y in zip(reference,shape,strict=True))
        tie = tuple(root(["post-turn-owner",u]) for u in group)
        h.check((error,tie) not in opt)
        opt[error,tie] = result
        diagnostics[error] += 1
        feasible += 1
    extra = opt[min(opt)] if opt else None
    totals = dict(aviation_ordinal=dict(demand),aviation_shape=reference,
                  considered=len(list(combinations(owners,3))),feasible=feasible,
                  distances=dict(diagnostics))
    if opt:
        totals["best_distance"] = min(opt)[0]
    return {"by_ordinal":simple,"by_ordinal_and_owners":extra},totals


def train_tables(pool,budget):
    counts = Counter()
    model = train.fit(pool,budget,counts)
    stats = dict(counts,owner_counts=frequency(pool),ordinal=dict(batches(pool)))
    return model,stats


def run(repo):
    tick = h.now()
    raw = json.loads((h.HERE/"models.json").read_bytes())
    arm = raw["budget"]
    h.check(arm==24)
    dependencies = dict(raw["sources"])
    for key,digest in dependencies.items():
        h.check(sha256((h.HERE/key).read_bytes()).hexdigest()==digest)
    dependencies.update({k:sha256((h.HERE/k).read_bytes()).hexdigest() for k in FILES})
    available = {}
    for d in DOMAINS:
        groups,counts = h.replay(repo,d,True,lambda x:None)
        rows = train.paired(groups,d,counts)
        master = train.fit(rows,arm,counts)
        h.check(counts==raw["accounts"][d] and json.loads(json.dumps(master))==raw["tables"][d])
        available[d] = rows
    ref = available["airline"][:arm]
    options,stats = matched(ref,available["retail"])
    when = h.now()
    variants = {}
    for label,rows in options.items():
        if rows is None:
            variants[label] = None
            continue
        h.check(len(rows)==arm and batches(rows)==batches(ref))
        model,summary = train_tables(rows,arm)
        variants[label] = dict(tables=dict(airline=raw["tables"]["airline"],retail=model),
                               training=summary)
    return dict(sources=dependencies,budget=arm,variants=variants,inventory=stats),dict(
            total=h.elapsed(tick),learn=h.elapsed(when))


if __name__=="__main__":
    h.check(len(sys.argv)==3)
    result,times = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,indent=2))
