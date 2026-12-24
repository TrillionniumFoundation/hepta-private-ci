"""Freeze the learners before enumerating new program lengths."""
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
import sys

import numpy as np

from . import bridge
from .infer import complete, infer, partial, same_partition, unordered
from .native import Cache
from .simulator import BUDGETS, K, SEEDS, check, demos, execute, programs, tasks, world


@dataclass(frozen=True)
class Frozen:
    table: dict
    details: dict
    rows: tuple


def freeze(w,rows,native):
    ordered = tuple((r.first,r.second,r.x,r.z,r.y) for r in rows)
    obs = partial(ordered)
    models,info = infer(ordered)
    hidden = w.aliases
    models["oracle"] = complete(hidden,obs)
    oriented,first,audit = unordered([r.unordered() for r in rows])
    models["unordered"] = oriented
    terminal,partial_cost = bridge.solve(hidden,[r.terminal() for r in rows])
    tables = {}
    for name,m in models.items():
        if name=="unpooled":
            tables[name] = native.head(m)
        else:
            tables[name],single = native.bank(m)
            if name in ("learned","oracle"):
                tables[name+"_single"] = single
        check(np.array_equal(tables[name],m.table()),"native prediction changed")
    tables["terminal"] = native.head(terminal)
    if len(rows)==128:
        # One fixed source token, one destination token, varying public x.
        a,b = min((r.first,r.second) for r in rows)
        available = sorted((a,r.x,r.z) for r in rows if (r.first,r.second)==(a,b))
        check(len(available)==8 and len({z for _,_,z in available})==8,"invalid anchors")
        for n in (1,4,7):
            aligned = bridge.align(terminal,available[:n])
            tables["anchor"+str(n)] = native.head(aligned)
        check(np.array_equal(tables["anchor7"],w.maps[hidden]),"seven anchors")
    for name in ("learned","pairs","unpooled","oracle"):
        t = tables[name]
        check(all(t[r.first,r.x]==r.z and t[r.second,r.z]==r.y for r in rows),
              "learner failed training constraints")
    audit["orientation_recovered"] = tuple(w.types()[0])==first
    details = dict(info,unordered=audit,solver=partial_cost,
                   partition={k:same_partition(m.index,hidden) for k,m in models.items()},
                   primitive={k:int(np.sum(m==w.maps[hidden])) for k,m in tables.items()})
    return Frozen(tables,details,rows)


def gauge(w,panel,x,word):
    """Relabel the bridge. Verify paired training indistinguishability exactly."""
    end_predictions = execute(panel.table["terminal"],x,word)[:,-1]
    full = execute(w.maps[w.aliases],x,word)
    successes = np.zeros(len(x),dtype=int)
    inputs = [(r.first,r.second,r.x) for r in panel.rows]
    for offset in range(K):
        other = w.relabel(offset)
        observed = demos(other,inputs)
        check([r.terminal() for r in observed]==[r.terminal() for r in panel.rows],
              "training endpoints leaked orientation")
        truth = execute(other.maps[other.aliases],x,word)
        check(np.array_equal(truth[:,1],full[:,1]) and
              np.array_equal((full[:,[0,2]]+offset)%K,truth[:,[0,2]]),
              "wrong bridge action")
        successes += end_predictions==truth[:,-1]
    check((successes==1).all(),"relabeling identity")
    return int(len(successes))


def metric(guess,truth):
    match = guess==truth
    prefix = np.logical_and.accumulate(match,axis=1)
    return np.r_[match[:,-1].mean(),prefix.mean(axis=0)]


def strata(w,rows,x,word,truth):
    raw = np.zeros((K,K),dtype=bool)
    for r in rows:
        raw[r.first,r.x] = raw[r.second,r.z] = True
    shared = np.stack([raw[w.aliases==j].any(axis=0) for j in range(4)])
    inputs = np.column_stack((x,truth[:,:-1]))
    covered = raw[word,inputs].all(axis=1)
    pooled = shared[w.aliases[word],inputs].all(axis=1)
    check((~covered|pooled).all(),"impossible coverage")
    return dict(seen=covered,twin=pooled&~covered,hole=~pooled)


def evaluate(w,panel,depth):
    x,word = tasks(depth)
    truth = execute(w.maps[w.aliases],x,word)
    ab = ((w.aliases[word]>=2)==(np.arange(depth)%2==1)).all(axis=1)
    check(int(ab.sum())==K*4**depth,"subset count")
    subsets = dict(all=np.ones(len(x),dtype=bool),ab=ab)
    proofs = gauge(w,panel,x[ab],word[ab]) if depth==3 else 0
    modes = {k:(value,"normal") for k,value in panel.table.items()}
    for operation in ("reset","corrupt","sort"):
        modes[operation] = (panel.table["learned"],operation)
    scores,groups = {},{}
    audit = strata(w,panel.rows,x,word,truth)
    for key,(table,mode) in modes.items():
        predicted = execute(table,x,word,mode)
        scores[key] = {name:metric(predicted[mask],truth[mask]) for name,mask in subsets.items()}
        if key in ("learned","unpooled","oracle","pairs"):
            correct = (predicted==truth).all(axis=1)
            groups[key] = {name:np.array([mask.sum(),(mask&correct).sum()])
                           for name,mask in audit.items()}
    for role in ("learned","oracle"):
        for name in subsets:
            check(np.array_equal(scores[role][name],scores[role+"_single"][name]),"matched path")
    if len(panel.rows)==128 and depth==4:
        check(scores["terminal"]["ab"][0]==1,"ABAB terminal identity")
    return scores,groups,proofs


def summarize(values):
    first = values[0][0]
    results = {}
    for group in ("all","ab"):
        rows = {k:np.stack([s[k][group] for s,_,_ in values]) for k in first}
        panel = {}
        for k,v in rows.items():
            delta = rows["learned"][:,-1]-v[:,-1]
            panel[k] = dict(mean=v.mean(axis=0).tolist(),minimum=float(v[:,-1].min()),
                            maximum=float(v[:,-1].max()),advantage=float(delta.mean()),
                            better=int((delta>0).sum()),tied=int((delta==0).sum()),
                            worse=int((delta<0).sum()))
        results[group] = panel
    support = {}
    for arm,observations in values[0][1].items():
        support[arm] = {}
        for key in observations:
            n,h = np.stack([g[arm][key] for _,g,_ in values]).sum(axis=0)
            support[arm][key] = dict(count=int(n),success=int(h),rate=float(h/n) if n else None)
    return dict(results=results,support=support,orbit_cases=sum(s for _,_,s in values))


def diagnostics(panels):
    data = [p.details for p in panels]
    def histogram(path):
        return dict(sorted(Counter(str(path(r)) for r in data).items()))
    return dict(minima=histogram(lambda r:r["minima"]),
                groups=histogram(lambda r:r["groups"]),
                pair_minima=histogram(lambda r:r["pair_minima"]),
                paired_recovered={k:sum(r["partition"][k] for r in data) for k in data[0]["partition"]},
                primitive_accuracy={k:sum(r["primitive"][k] for r in data)/(K*K*len(data))
                                    for k in data[0]["primitive"]},
                slots=sum(r["slots"] for r in data)/len(data),
                unordered={k:histogram(lambda r:r["unordered"][k]) for k in data[0]["unordered"]},
                solver={k:histogram(lambda r:r["solver"][k]) for k in data[0]["solver"]})


def run(binary):
    rust = Cache(binary)
    worlds = [world(seed) for seed in SEEDS]
    frozen = {}
    for budget in BUDGETS:
        frozen[budget] = [freeze(w,demos(w,programs(w.types(),seed,budget)),rust)
                          for w,seed in zip(worlds,SEEDS,strict=True)]
    # New lengths are generated only after every parameter has been fixed.
    results = {}
    for budget,panels in frozen.items():
        report = dict(training=4*budget,diagnostics=diagnostics(panels))
        for depth in (3,4):
            values = [evaluate(w,panel,depth) for w,panel in zip(worlds,panels,strict=True)]
            report[str(depth)] = summarize(values)
        results[str(budget)] = report
    scores = results["4"]["3"]["results"]["all"]
    return dict(seeds=list(SEEDS),native=rust.audit(),results=results,
                pooled_gain=scores["unpooled"]["advantage"]>=.05,
                cell_gain=scores["learned_single"]["advantage"]>=.01)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=1,sort_keys=True,allow_nan=False))
