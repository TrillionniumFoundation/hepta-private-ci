"""Per-episode anonymous routing; identity is used only for a distinct evaluator control."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from prefix import task_root
from . import train as t

e, r, check = t.e,t.r,t.check
KEYS = ("net","hit","extra","missing","proposed")


def decisions(actor,rows):
    """The caller may inspect the target only after the model and weights are frozen."""
    for row,actions in rows:
        forecast = actor.predict()
        observed = e.signature(row.context,actions,actor.past)
        yield row,actions,forecast,observed


def evaluate(actions,weights,target,source):
    stats = {}
    for arm,prob in weights.items():
        stats[arm] = [F(0)]*len(KEYS)
        for z,acts in zip(prob,actions,strict=True):
            hit = int(bool(target) and acts==target)
            extra = len(acts-target)
            vals = hit-extra,hit,extra,len(target-acts),len(acts)
            for j,v in enumerate(vals):
                if v and z:
                    stats[arm][j] += z*v
    # These three comparisons are external to the anonymous actor.
    for arm,acts in (("known",actions[source]),("pooled",actions[3]),("none",frozenset())):
        hit = int(bool(target) and acts==target)
        extra = len(acts-target)
        stats[arm] = [F(x) for x in (hit-extra,hit,extra,len(target-acts),len(acts))]
    return stats


def trial(ep,source,models,collisions,audits,steps):
    actor = e.Episode()
    past_signal = False
    runs = ((row,e.suggest(row.context,models)) for row in r.prefix(ep))
    for row,actions,weights,key in decisions(actor,runs):
        values = evaluate(actions,weights,row.target,source)
        scores = tuple(r.errors(acts,row.target)[0] for acts in actions)
        bucket = collisions[key]
        bucket["count"] += 1
        bucket["best"] += max(scores)
        for j,v in enumerate(scores):
            bucket[j] += v
        part = "after" if past_signal else "through_first"
        steps[part] += 1
        steps["informative"] += int(max(scores)>min(scores))
        past_signal = past_signal or max(scores)>min(scores)
        actor.observe(scores)
        yield part,values
    if actor.past:
        steps["trials"] += 1
        steps["with_signal"] += int(past_signal)
        audits["fixed"].append(actor.main.audit())
        audits["share_fixed"].append(actor.shared.audit())
        audits["share_switch"].append(actor.shared.audit(True))


def compact(values):
    return {key:float(value) for key,value in values.items()}


def summary(audits):
    result = {}
    for k,items in audits.items():
        totals = Counter()
        for item in items:
            check(item["regret"]<=item["bound"]+1e-9 and item["bound"]<=item["hoeffding"]+1e-9)
            totals.update(item)
        result[k] = dict(totals,worst_regret=max(z["regret"] for z in items),
                          negative=sum(z["regret"]<0 for z in items),count=len(items))
    return result


def limits(groups):
    oracle = max_info = lost = tied = 0
    for c in groups.values():
        best = max(c[i] for i in range(4))
        check(best<=c["best"])
        oracle += c["best"]
        max_info += best
        if best<c["best"]:
            lost += 1
            tied += c["count"]
    return dict(groups=len(groups),conflicts=lost,turns_in_conflict=tied,
                per_turn=oracle,same_observation=max_info,shortfall=oracle-max_info)


def run(repo):
    lock,(models,episodes,test) = t.build(repo)
    check(lock==json.loads((t.HERE/"lock.json").read_bytes()))
    totals, parts, steps = defaultdict(Counter),defaultdict(lambda:defaultdict(Counter)),Counter()
    collisions, audits = defaultdict(Counter),defaultdict(list)
    by_source, by_account = {},defaultdict(lambda:defaultdict(F))
    for i,source in enumerate(e.l.SOURCES):
        panel = defaultdict(lambda:defaultdict(F))
        n = Counter()
        for ep in episodes[source]:
            task = task_root("retail",ep["task_id"])
            if task not in test:
                continue
            for part,values in trial(ep,i,models,collisions,audits,steps):
                n[task] += 1
                for k,row in values.items():
                    panel[k][task] += row[0]
                    measures = dict(zip(KEYS,row,strict=True))
                    totals[k].update(measures)
                    parts[part][k].update(measures)
        check(set(n)==set(test))
        scores = {}
        for arm in e.ARMS:
            local = defaultdict(list)
            for task,size in n.items():
                local[test[task].owner].append(panel[arm][task]/size)
            rates = {uid:sum(xs)/len(xs) for uid,xs in local.items()}
            scores[arm] = float(sum(rates.values())/len(rates))
            for uid,value in rates.items():
                by_account[arm][uid] += value/len(e.l.SOURCES)
        by_source[source] = scores
    ids = sorted(by_account[e.MAIN])
    check(len(ids)==23 and steps["through_first"]+steps["after"]==5420)
    draws = np.random.default_rng(24122601).integers(0,len(ids),size=(4000,len(ids)))
    results = {}
    for arm in e.ARMS:
        deltas = [by_account[e.MAIN][k]-by_account[arm][k] for k in ids]
        avg = sum(by_account[arm].values())/len(ids)
        ci = np.quantile(np.array(deltas,float)[draws].mean(1),[.025,.975])
        change = dict(delta=float(sum(deltas)/len(ids)),ci=ci.tolist(),
                      wins=sum(x>0 for x in deltas),losses=sum(x<0 for x in deltas))
        results[arm] = dict(compact(totals[arm]),mean=float(avg),paired=change,
                            parts={j:compact(v[arm]) for j,v in parts.items()})
    previous = json.loads((t.stream.HERE/"results.json").read_bytes())
    for arm,tag in (("known","partial/own"),("pooled","partial/pooled"),("none","none/own")):
        control = previous["final"][tag]
        check(all(control[k]==results[arm][k] for k in (*KEYS,"mean")))
    gain = results[e.MAIN]["mean"]-results["pooled"]["mean"]
    original = results["known"]["mean"]-results["pooled"]["mean"]
    check(original>0)
    proof = summary(audits)
    check(abs(proof["fixed"]["expected"]-results[e.MAIN]["net"])<1e-8)
    return dict(results=results,steps=dict(steps),sources=by_source,limits=limits(collisions),
                bounds=proof,recovered=gain/original,passed=results["pooled"]["paired"]["ci"][0]>0,
                files={k:sha256((t.HERE/k).read_bytes()).hexdigest() for k in ("lock.json","live.py")})


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
