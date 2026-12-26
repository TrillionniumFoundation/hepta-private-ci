"""Score a new held teacher under its own visible orders. Local catalog reads only."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from math import prod
from pathlib import Path
import sys

import numpy as np

from pointer_fit import key
from prefix import HERE, require
from quorum import early, subset_winners
from quorum_eval import fixed, TOTAL
from retail_pointer import contexts, episodes, reference, split
from switch_fit import signals
from teachers_fit import LABELS

PIN = "a60b4c9d12fcee4ce0e28be94f7655cb51b7c0e4379582818b486710a6835cb5"
METHODS = ("rule","combined","k3","k12","random","always","pool","trigger_pool","free")


def forecast(c, heads, pooled, masks):
    n = len(c.x)
    base = c.rule[0]
    votes = (heads @ c.x.T).argmax(axis=1).tolist()
    v = int((c.x @ pooled).argmax())
    result = {k:fixed(n, base) for k in METHODS}
    result["pool"] = fixed(n,v)
    cost = Counter(pool=1)
    choice, count = early(votes,n,base,0)
    result["always"] = fixed(n, choice)
    cost["always"] = count
    active, free = [(m >> signals(c)) & 1 for m in masks]
    if free:
        result["free"] = fixed(n,choice)
        cost["free"] = count
    if active:
        result["combined"] = fixed(n,choice)
        cost["combined"] = count
        result["trigger_pool"] = fixed(n,v)
        cost["trigger_pool"] = 1
        for k in (3,12):
            label, t = early(votes,n,base,k)
            result[f"k{k}"] = fixed(n,label)
            cost[f"k{k}"] = t
        ways = subset_winners([votes.count(i) for i in range(n)], 18)
        result["random"] = [F(x,TOTAL) for x in ways]
        cost["random"] = 18
    return result, cost, active


def project(tau, i, orders, owners):
    groups = defaultdict(list)
    for e in episodes(tau,i):
        k = e["task_id"]
        if k in owners:
            u = owners[k]
            seen = list(contexts(e,orders))
            require(all(orders[c.order]["user_id"] == u for c in seen), "owner")
            groups[u].append((k,seen))
    require(sum(map(len, groups.values())) == 284, "teacher panel")
    return groups


def score(rows, heads, pooled, masks, catalog, goals, audit):
    hit, full, work = Counter(), Counter(), Counter()
    for task, seen in rows:
        observations = {}
        for c in seen:
            plans, cost, active = forecast(c,heads,pooled,masks)
            audit["visible"] += 1
            audit["trigger"] += active
            audit["overrides"] += int(plans["combined"] != plans["rule"])
            work.update(cost)
            for p in c.products:
                require(catalog[p]["product_id"] == p and catalog[p]["variants"], "catalog")
            require(c.order not in observations, "order")
            observations[c.order] = c.products, plans
        goal = goals[task]
        audit["off_order"] += len(observations.keys()-goal.keys())
        if not set(goal) <= observations.keys():
            audit["miss"] += 1
            continue
        one = all(len(v) == 1 for v in goal.values())
        for name in METHODS:
            terms = []
            for k, targets in goal.items():
                labels, answers = observations[k]
                terms.append(sum(x for x,t in zip(answers[name],labels,strict=True) if t in targets))
            value = prod(terms)
            hit[name] += value
            full[name] += value*one
    return hit, full, work


def combine(rows, budget, missing):
    results = {}
    for k in METHODS:
        d = [r[0][k]-r[0]["rule"] for r in rows]
        h, a, c = [sum(r[i][k] for r in rows) for i in range(3)]
        ok = not missing and min(d) >= 0 and sum(d) > 0 and c <= budget
        ok &= a >= sum(r[1]["rule"] for r in rows)
        results[k] = dict(hit=str(h), full=str(a), work=c, passed=ok,
                          winners=sum(x>0 for x in d), losers=sum(x<0 for x in d),
                          delta=[str(x) for x in d])
    return results


def main(tau, retail, folder):
    raw = (HERE/"teachers_lock.json").read_bytes()
    require(sha256(raw).hexdigest() == PIN, "lock")
    z = json.loads(raw)
    for k,h in z["source"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest() == h, "fit code")
    orders, catalog, owners, goals = reference(retail)
    result = {}
    for i, name in enumerate(LABELS):
        tests = project(tau,i,orders,owners)
        rows, sizes, audit = [], [], Counter()
        for fold, info in enumerate(z["fit"][name]["folds"]):
            with np.load(folder/f"{name}{fold}.npz", allow_pickle=False) as f:
                h, p = f["heads"], f["pool"]
            require(key(h) == info["digest"] and key(p) == info["pool"], "model")
            masks = [a[0] for a in info["combined"]]
            audit["missing"] += info["missing"]
            for owner in split(owners,fold)[1]:
                sizes.append(len(tests[owner]))
                rows.append(score(tests[owner], h,p,masks,catalog,goals,audit))
        cap = 15*audit["visible"]
        if name == "o4":
            cap = min(cap,3346)
        results = combine(rows,cap,audit["missing"])
        if name == "o4":
            prior = json.loads((HERE/"quorum_results.json").read_bytes())
            for k, prev in (("combined","k0"),("k3","k3"),("k12","k12"),("random","draw")):
                v, u = results[k], prior["results"][prev]
                require(all(v[t] == u[t] for t in ("hit","full","work"))
                        and v["delta"] == u["by_owner"], "reference")
        result[name] = dict(results=results, audit=audit, cap=cap, sizes=sizes)
    out = dict(lock=PIN, panels=result, passes={k:sum(v["results"][k]["passed"]
               for v in result.values()) for k in METHODS}, code={
                   f:sha256((HERE/f).read_bytes()).hexdigest() for f in (
                       "TEACHERS_PLAN.md","teachers_eval.py","quorum.py","quorum_eval.py",
                       "quorum_results.json")})
    print(json.dumps(out, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main(*(Path(p) for p in sys.argv[1:]))
