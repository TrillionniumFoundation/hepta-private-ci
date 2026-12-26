"""Compare anonymous switches to a pooled default without revealing the current teacher."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from prefix import task_root
from ..student_teacher_anonymous import live as old
from . import train as t

c,r,check = t.c,t.r,t.check
ARMS = (*c.ARMS,"anonymous","known","pooled","none")
PARTS = ("short","before","first","after","all")


def scores(steps,decisions,target,source,weights):
    old_terms = old.evaluate(steps[:4],weights,target,source)
    out = {k:old_terms[k] for k in ARMS if k not in c.ARMS}
    for arm,(idx,reason) in decisions.items():
        acts = steps[idx]
        hit = int(bool(target) and acts==target)
        extra = len(acts-target)
        out[arm] = [hit-extra,hit,extra,len(target-acts),len(acts)]
    return out


def trial(ep,source,models,fit):
    h,agent = c.History(),c.e.Episode()
    for row in r.prefix(ep):
        actions = c.suggest(row.context,models)
        decisions = {k:c.decide(h,actions,fit,k) for k in c.ARMS}
        p = agent.predict()
        # Only the response evaluator sees the current action and source reference.
        target = row.target
        observed = tuple(r.errors(a,target)[0] for a in actions[:4])
        segment = "after" if h.difference else "first" if len(set(observed))>1 else "before"
        parts = ["all",segment]
        if h.seen<2:
            parts.append("short")
            check(all(item==(c.POOL,"short") for item in decisions.values()))
        values = scores(actions,decisions,target,source,p)
        yield parts,values,decisions
        agent.observe(observed)
        h = h.advance(target,actions)


def compare(individual):
    main = individual[c.MAIN]
    ids = sorted(main)
    check(len(ids)==23)
    draws = np.random.default_rng(24122602).integers(0,len(ids),size=(4000,len(ids)))
    out = {}
    for k,group in individual.items():
        gaps = [main[i]-group[i] for i in ids]
        ci = np.quantile(np.array(gaps,float)[draws].mean(1),[.025,.975])
        out[k] = dict(delta=float(sum(gaps)/len(gaps)),ci=ci.tolist(),
                      wins=sum(x>0 for x in gaps),losses=sum(x<0 for x in gaps))
    return out


def run(repo):
    lock,(models,episodes,test) = t.build(repo)
    check(lock==json.loads((t.HERE/"lock.json").read_bytes()))
    previous = json.loads((old.t.HERE/"results.json").read_bytes())
    totals = {arm:{part:Counter() for part in PARTS} for arm in ARMS}
    reasons,actions = {k:Counter() for k in c.ARMS},Counter()
    account,by_teacher = defaultdict(lambda:defaultdict(F)),{}
    for i,name in enumerate(t.l.SOURCES):
        tasks,n = defaultdict(lambda:defaultdict(F)),Counter()
        for ep in episodes[name]:
            key = task_root("retail",ep["task_id"])
            if key not in test:
                continue
            for parts,values,decisions in trial(ep,i,models,lock["fit"]):
                n[key] += 1
                for arm,(idx,why) in decisions.items():
                    reasons[arm][why] += 1
                    if why=="switch" and arm==c.MAIN:
                        actions[str(idx)] += 1
                for arm,stats in values.items():
                    tasks[arm][key] += stats[0]
                    change = arm in decisions and decisions[arm][1]=="switch"
                    data = dict(zip(old.KEYS,stats,strict=True),n=1,switched=int(change))
                    for part in parts:
                        totals[arm][part].update(data)
        check(set(n)==set(test))
        by_teacher[name] = {}
        for arm in ARMS:
            cluster = defaultdict(list)
            for key,cnt in n.items():
                cluster[test[key].owner].append(tasks[arm][key]/cnt)
            means = {u:sum(vals)/len(vals) for u,vals in cluster.items()}
            for uid,value in means.items():
                account[arm][uid] += value/len(t.l.SOURCES)
            by_teacher[name][arm] = float(sum(means.values())/len(means))
    results = {}
    for arm in ARMS:
        row = {k:old.compact(v) for k,v in totals[arm].items()}
        row["mean"] = float(sum(account[arm].values())/len(account[arm]))
        if arm in previous["results"]:
            prior = previous["results"][arm]
            check(row["mean"]==prior["mean"] and all(prior[k]==row["all"][k] for k in old.KEYS))
        check(row["all"]["n"]==5420 and row["after"]["n"]==previous["steps"]["after"])
        check(row["first"]["n"]==previous["steps"]["with_signal"])
        results[arm] = row
    summary = compare(account)
    return dict(results=results,paired=summary,by_teacher=by_teacher,
                passed=summary["pooled"]["ci"][0]>0,reasons=reasons,
                chosen=dict(actions),files={k:sha256((t.HERE/k).read_bytes()).hexdigest()
                                           for k in ("live.py","lock.json","../student_teacher_anonymous/live.py")})


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
