"""Causal selection of source-specific episodic memory on public tool demonstrations."""
from collections import Counter,defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import sys

import order_memory as m

u,f,check = m.u,m.f,m.check
METHODS = ("local","pool","vote","edge","explore")
GROUPS = ("all","first","unseen","repeat")


def proposal(q,items):
    seq,ids,x,y = m.retrieve(q,items)
    return seq if ids and 3*x>=2*y else ()


def points(y,base,offer):
    result = offer or base
    return (int(result==y),int(bool(offer)),int(result!=base),
            int(base!=y and result==y),int(base==y and result!=y))


@dataclass(frozen=True)
class Example:
    first: bool
    unseen: bool
    outcomes: dict


def prepare(train,held,h):
    days = {}
    for tick in sorted({r.number for r in held if r.owner==h}):
        prev = sorted((r for r in held if r.number<tick),key=lambda r:(r.number,r.owner))
        own = [r for r in prev if r.owner==h]
        previous = {r.group for r in prev}
        known = {r.group for r in own}
        memory = {j:[(r.words,r.target) for r in prev if r.owner==j] for j in range(4)}
        models = f.make(f.fit(train+own))
        peers = [j for j in memory if j!=h and memory[j]]
        pool = [item for j in peers for item in memory[j]]
        samples = []
        for r in held:
            if r.owner!=h or r.number!=tick:
                continue
            seq,ok = models(r.cues)[1]
            # The path solver either terminates or explicitly abstains.
            local = proposal(r.words,memory[h]) or (seq if ok else ())
            bids = {j:proposal(r.words,memory[j]) for j in peers}
            votes = u.most(Counter(z for z in bids.values() if z))
            offers = dict(local=(),pool=proposal(r.words,pool),vote=votes)
            offers.update(bids)
            results = {k:points(r.target,local,v) for k,v in offers.items()}
            samples.append(Example(r.group not in known,r.group not in previous,results))
        days[tick] = (tuple(peers),samples)
    return days


def select(ready,scores,tried=None):
    if tried is not None:
        fresh = sorted(set(ready)-tried)
        if fresh:
            return fresh[0]
    allowed = [k for k in ready if scores.get(k,0)>0]
    return min(allowed,key=lambda k:(-scores[k],k)) if allowed else "local"


def gains(samples,k):
    return sum(s.outcomes[k][3]-s.outcomes[k][4] for s in samples)


def line(schedule,excluded=None):
    running = Counter()
    seen = Counter()
    tried = set()
    control = {}
    for tick,(available,samples) in sorted(schedule.items()):
        ready = tuple(j for j in available if j!=excluded)
        best = select(ready,running)
        explore = select(ready,seen,tried)
        control[tick] = (best,explore)
        for k in ready:
            running[k] += gains(samples,k)
        if explore!="local":
            seen[explore] += gains(samples,explore)
            tried.add(explore)
    return control


def rebuild(schedule,excluded):
    # Recreate both policies on the reduced candidate set, from past decisions only.
    actions = {}
    for tick,(available,_) in sorted(schedule.items()):
        pool = sorted(set(available)-{excluded})
        scores,costs = {},{}
        for j in pool:
            scores[j] = sum(s.outcomes[j][0]-s.outcomes["local"][0]
                            for t,(v,rows) in schedule.items() if t<tick and j in v for s in rows)
        for t,(_,j) in actions.items():
            if j!="local":
                costs[j] = costs.get(j,0)+sum(s.outcomes[j][0]-s.outcomes["local"][0]
                                              for s in schedule[t][1])
        a = min(["local",*pool],key=lambda j:-scores.get(j,0))
        fresh = [j for j in pool if j not in costs]
        b = fresh[0] if fresh else min(["local",*pool],key=lambda j:-costs.get(j,0))
        actions[tick] = (a,b)
    return actions


def panel():
    return {k:{a:[0]*7 for a in METHODS} for k in GROUPS}


def assess(schedule,h):
    chosen = line(schedule)
    check(chosen==rebuild(schedule,None))
    trace = {}
    summed = panel()
    final = Counter()
    ceiling = query = 0
    for tick,(available,samples) in sorted(schedule.items()):
        size = len(samples)
        diffs = {j:gains(samples,j) for j in available}
        final.update(diffs)
        ceiling += max([0,*diffs.values()])
        query += size*len(available)
        edge,explore = chosen[tick]
        trace[str(tick)] = [size,list(available),edge,explore,
                            [diffs.get(k) for k in range(4)]]
        keys = dict(local="local",pool="pool",vote="vote",edge=edge,explore=explore)
        calls = dict(local=0,pool=len(available),vote=len(available),edge=int(edge!="local"),
                     explore=int(explore!="local"))
        for sample in samples:
            check(not sample.unseen or sample.first)
            for group in ("all","first" if sample.first else "repeat",*(("unseen",) if sample.unseen else ())):
                for k,model in keys.items():
                    v = (1,*sample.outcomes[model],calls[k])
                    for i,n in enumerate(v):
                        summed[group][k][i] += n
    optimum = max([0,*final.values()])
    local = summed["all"]["local"][1]
    check(local+ceiling>=max(local+optimum,summed["all"]["edge"][1],summed["all"]["explore"][1]))
    removed = {}
    for j in range(4):
        if j==h:
            continue
        new = line(schedule,j)
        check(new==rebuild(schedule,j))
        removed[str(j)] = [local+sum(gains(schedule[t][1],v[i]) for t,v in new.items()) for i in (0,1)]
    return dict(trace=trace,summary=summed,offline=[local+optimum,local+ceiling,query],without=removed)


def aggregate(items):
    rows = list(items)
    summary = panel()
    for group,models in summary.items():
        for name in models:
            a = u.tc.reduce_rows(r["summary"][group][name] for r in rows)
            models[name] = a
            n,hit,fire,diff,win,loss,calls = a
            check(hit==models["local"][1]+win-loss and win+loss<=diff<=fire<=n)
            check(calls>=fire)
    for k in METHODS:
        check(summary["all"][k]==u.tc.reduce_rows(summary[g][k] for g in ("first","repeat")))
    return dict(summary=summary,offline=u.tc.reduce_rows(r["offline"] for r in rows),
                worst=[sum(min([r["summary"]["all"][name][1],*[v[i] for v in r["without"].values()]])
                           for r in rows) for i,name in enumerate(("edge","explore"))])


def report(archive,tele):
    data = {}
    local = json.loads((u.HERE/"order_memory.json").read_bytes())["folds"]
    for name,rows,split in u.recordset(archive,tele):
        held = [r for r in rows if r.group in split[2]]
        for h,teacher in enumerate(u.NAMES):
            train = [r for r in rows if r.owner!=h and r.group in split[0]]
            check({r.group for r in train}.isdisjoint(r.group for r in held))
            k = name+"/"+teacher
            report = assess(prepare(train,held,h),h)
            for a,b in (("new","first"),("repeat","repeat")):
                v = local[k][a]["2/3"]
                check(report["summary"][b]["local"][:2]==[v[0],v[6]])
            data[k] = report
    return dict(folds=data,totals=aggregate(data.values()),live=False)


if __name__=="__main__":
    print(u.tc.wire(report(*map(Path,sys.argv[1:]))),end="")
