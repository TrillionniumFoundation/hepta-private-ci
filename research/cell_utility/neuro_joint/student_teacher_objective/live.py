"""No future teacher message reaches the frozen agent. Score only after all primary actions."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import train as t

a,g,check = t.a,t.g,t.check
ARMS = a.CANDIDATES+("shadow_batch","teacher_batch")
PRIMARY = tuple(k for k in a.CANDIDATES if k!=a.MAIN)
N = 10000
FIELDS = ("trials","correct","reads","not_covered","omitted_after_read","surplus_only","early",
          "at_cap","refused","empty","extra_selected","unnecessary_reads")


def execute(tools,db,owner,cut,budget,name,models,picks=None):
    session = g.profile(tools,db,owner,cut)
    check(tuple(session._handles)==g.ordered(cut))
    if picks is None:
        result = a.run(name,g.tags(cut.text),session.mentions,budget,session.take,models)
    else:
        result = g.order_indices(cut,picks,budget)
        for j in result:
            session.take(j)
    check(len(set(result))==len(result))
    selected,read = session.finish(set(result))
    check(selected<=read<=set(cut.roster) and len(read)<=budget)
    return selected,read,len(cut.roster)


def metrics(attempt,truth,budget):
    check(bool(truth))
    if attempt is None:
        return dict(trials=1,refused=1,empty=1)
    selected,read,n = attempt
    return dict(trials=1,correct=int(selected==truth),reads=len(read),at_cap=int(len(read)==budget),
                not_covered=int(not truth<=read),omitted_after_read=int(truth<=read and not truth<=selected),
                surplus_only=int(truth<selected),empty=int(not selected),early=int(len(read)<min(n,budget)),
                extra_selected=len(selected-truth),unnecessary_reads=len(read-truth))


def tally(tools,db,eps,test,models):
    groups = defaultdict(Counter)
    reasons = defaultdict(Counter)
    positions,fit = g.shadow.bundle.policy()
    signature = sha256(db.model_dump_json().encode()).digest()
    for teacher in g.host.SOURCES:
        for ep in eps[teacher]:
            key = g.task_root("retail",ep["task_id"])
            if key not in test:
                continue
            owner = test[key].owner
            prefix,why = g.cut(ep["messages"],owner,db)
            reasons[teacher][why] += 1
            solved = {}
            if prefix:
                hints = g.shadow_batch(prefix,positions,fit)
                for budget in a.BUDGETS:
                    for arm in a.CANDIDATES:
                        solved[budget,arm] = execute(tools,db,owner,prefix,budget,arm,models)
                    solved[budget,"shadow_batch"] = execute(
                        tools,db,owner,prefix,budget,"shadow_batch",models,hints)
                # Consult the subsequent teacher only after all independent decisions are complete.
                logged = g.logged_batch(ep,prefix)
                for budget in a.BUDGETS:
                    solved[budget,"teacher_batch"] = execute(
                        tools,db,owner,prefix,budget,"teacher_batch",models,logged)
            for budget in a.BUDGETS:
                for arm in ARMS:
                    outcome = metrics(solved.get((budget,arm)),test[key].target,budget)
                    groups[budget,arm,teacher,key].update(outcome)
    check(signature==sha256(db.model_dump_json().encode()).digest())
    check(all(v["trials"]==4 for v in groups.values()))
    return groups,dict(reasons)


def summary(groups,test,budget,arm):
    by_owner = defaultdict(lambda:defaultdict(list))
    raw = Counter({name:0 for name in FIELDS})
    for teacher in g.host.SOURCES:
        for key,case in test.items():
            data = groups[budget,arm,teacher,key]
            raw.update(data)
            success,reads = (F(data[k],data["trials"]) for k in ("correct","reads"))
            by_owner[teacher][case.owner].append((success,reads,success-reads/50))
    check(len(test)==33 and raw["trials"]==396 and
          sum(raw[k] for k in ("correct","not_covered","omitted_after_read","surplus_only","refused"))==396)
    owners = sorted({case.owner for case in test.values()})
    check(len(owners)==23)
    matrix = np.array([[[float(sum(v[j] for v in records)/len(records)) for j in range(3)]
                        for uid in owners for records in (by_owner[teacher][uid],)]
                        for teacher in g.host.SOURCES])
    means = matrix.mean(axis=1)
    all_sources = means.mean(axis=0)
    return dict(raw=raw,correct=all_sources[0],reads=all_sources[1],net=all_sources[2],
                by_source={k:dict(correct=v[0],reads=v[1],net=v[2]) for k,v in zip(g.host.SOURCES,means,strict=True)}),matrix


def interval(gaps,draws,family):
    q = .025/family
    values = np.quantile(gaps[draws].mean(axis=1),[q,1-q])
    return dict(diff=float(gaps.mean()),ci=values.tolist(),wins=int(np.sum(gaps>1e-12)),
                losses=int(np.sum(gaps< -1e-12)),positive=bool(values[0]>0))


def run(repo):
    lock,models,material = t.build(repo)
    check(lock==json.loads((t.HERE/"lock.json").read_bytes()))
    groups,why = tally(*material,models)
    summary_by_budget = {}
    paired,panels = {},{}
    total = 0
    draws = np.random.default_rng(26122601).integers(0,23,size=(N,23))
    for budget in a.BUDGETS:
        cells = {}
        table = {}
        for arm in ARMS:
            table[arm],cells[arm] = summary(groups,material[-1],budget,arm)
            total += table[arm]["raw"]["reads"]
        summary_by_budget[str(budget)] = table
        if budget==a.MAX:
            main = cells[a.MAIN].mean(axis=0)[:,2]
            for arm in PRIMARY:
                paired[arm] = interval(main-cells[arm].mean(axis=0)[:,2],draws,len(PRIMARY))
            for i,teacher in enumerate(g.host.SOURCES):
                others = [1<<j for j in range(3) if i!=j]
                leave = cells[f"mask_{7-(1<<i)}"][i,:,2]
                panels[teacher] = dict(both=float(leave.mean()),
                    pooled_minus_leave=interval(cells[a.MAIN][i,:,2]-leave,draws,9),
                    leave_minus_each={g.host.SOURCES[o.bit_length()-1]:
                            interval(leave-cells[f"mask_{o}"][i,:,2],draws,9) for o in others})
    return dict(results=summary_by_budget,cut=why,paired=paired,panels=panels,
                all_pass=all(value["positive"] for value in paired.values()),budget=a.MAX,
                comparisons=len(PRIMARY),draws=N,tool_calls=total,unchanged=True,
                files={k:sha256((t.HERE/k).read_bytes()).hexdigest() for k in ("lock.json","live.py","test_live.py")})


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
