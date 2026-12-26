"""Apply frozen argument selectors at every eligible prefix, then score the whole task."""
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from compact import Q, q24
from pointer_fit import key
from prefix import HERE, require
from retail_pointer import SIZES, contexts, episodes, people, reference, split

PIN = "69747ea7b687050d089f351b624a4cb38456b18749740e05c7c228d682e7d8b9"
COMPARATORS = ("first", "rule", "direct", "bp")
ARMS = (*COMPARATORS, "teacher0", "teacher1", "teacher2", *("rank"+str(k) for k in SIZES),
        "hybrid")


def frozen(folder):
    raw = (HERE/"pointer_lock.json").read_bytes()
    require(sha256(raw).hexdigest() == PIN, "model lock")
    meta = json.loads(raw)
    for p, h in meta["source"].items():
        require(sha256((HERE/p).read_bytes()).hexdigest() == h, "locked source")
    all_models = []
    for fold, entry in enumerate(meta["folds"]):
        with np.load(folder/f"fold{fold}.npz", allow_pickle=False) as a:
            m = {k: a[k] for k in a.files}
        require({k:key(v) for k,v in m.items()} == entry["models"], "model bytes")
        all_models.append(m)
    require(len(all_models) == 6, "fold count")
    return all_models


def predict(ctx, models):
    x = ctx.x.astype(np.int64)
    scores = {k: (x @ v).ravel() for k, v in models.items() if not k.startswith("bp")}
    w, u, v = [models["bp"+str(j)]/Q for j in range(3)]
    scores["bp"] = q24(x@w + np.maximum(x@u, 0) @ v).ravel()
    result = {"first": tuple(range(len(x))), "rule": ctx.rule}
    for k, values in scores.items():
        result[k] = tuple(np.argsort(-values, kind="stable").tolist())
    result["hybrid"] = tuple(sorted(
        result["rank30"], key=lambda i: ctx.named[i], reverse=True))
    require(set(result) == set(ARMS) and
            all(sorted(v) == list(range(len(x))) for v in result.values()), "permutation")
    return result


def lookup(catalog, sample, order, k):
    """Only simulated category reads. The controller never sees the desired category list."""
    got = set()
    for i in order[:k]:
        p = sample.products[i]
        row = catalog[p]
        require(row["product_id"] == p and row["variants"], "catalog return")
        got.add(row["product_id"])
    require(len(got) == k, "distinct calls")
    return got


def grade(goal, observed):
    require(goal and all(goal.values()), "empty goal")
    seen = {k: observed.get(k, set()) for k in goal}
    hits = sum(bool(g & seen[k]) for k, g in goal.items())
    complete = sum(g <= seen[k] for k, g in goal.items())
    calls = sum(map(len, observed.values()))
    target = sum(len(g & seen[k]) for k, g in goal.items())
    return Counter(trials=1, orders=len(goal), visible=sum(k in observed for k in goal),
                   goal_products=sum(map(len, goal.values())), obtained=target,
                   calls=calls, off_order_calls=sum(len(v) for k,v in observed.items() if k not in goal),
                   target_orders_hit=hits, target_orders_complete=complete,
                   task_any_each=int(hits == len(goal)), task_complete=int(complete == len(goal)))


def stats(by_account, sequence):
    require(set(sequence) == set(by_account), "owner panel")
    total = sum(by_account.values(), Counter())
    rows = [[by_account[o][k] for k in ("trials", "task_any_each", "task_complete")]
            for o in sequence]
    macro = sum(Fraction(b, a) for a,b,_ in rows)/len(rows)
    return dict(totals=total, by_owner=rows, account_equal=str(macro))


def main(tau, retail, folder):
    models = frozen(folder)
    orders, catalog, owners, goals = reference(retail)
    owner_list = people(owners)
    fold_of = {u:i for i in range(6) for u in split(owners, i)[1]}
    scores = {k: {a:defaultdict(Counter) for a in ARMS} for k in [1,2]}
    upper = Counter()
    ranks = Counter()
    duplicate_category = 0
    no_extra_calls = True
    matched = 0
    for episode in episodes(tau, 3):
        task = episode["task_id"]
        if task not in owners:
            continue
        o = owners[task]
        goal = goals[task]
        panel = list(contexts(episode, orders))
        require(all(orders[c.order]["user_id"] == o for c in panel), "owner change")
        require(len({c.order for c in panel}) == len(panel), "repeated order")
        upper.update(grade(goal, {c.order:set(c.products) for c in panel}))
        selected = []
        for c in panel:
            duplicate_category += int(len(orders[c.order]["items"]) > len(c.products))
            ranks[len(c.products)] += 1
            selected.append(predict(c, models[fold_of[o]]))
        for k in (1, 2):
            for a in ARMS:
                answers = {c.order: lookup(catalog, c, r[a], k)
                           for c, r in zip(panel, selected, strict=True)}
                scored = grade(goal, answers)
                no_extra_calls &= scored["calls"] == len(panel)*k
                scores[k][a][o].update(scored)
        matched += 1
    require(matched == 4*len(owners) and no_extra_calls, "coverage")
    result = dict(lock=PIN, code=sha256((HERE/"pointer_eval.py").read_bytes()).hexdigest(),
                  tasks=len(owners), owners=len(owner_list), trials=matched, visible_ceiling=upper,
                  roster_sizes=ranks, repeated_category_contexts=duplicate_category)
    for k, methods in scores.items():
        result[str(k)] = {a:stats(v, owner_list) for a,v in methods.items()}
    h = result["1"]["hybrid"]
    checks = {}
    for a in COMPARATORS:
        b = result["1"][a]
        owners_delta = [x[1]-y[1] for x,y in zip(h["by_owner"], b["by_owner"], strict=True)]
        checks[a] = dict(count=h["totals"]["task_any_each"]-b["totals"]["task_any_each"],
                         account=str(Fraction(h["account_equal"])-Fraction(b["account_equal"])),
                         wins=sum(v>0 for v in owners_delta), losses=sum(v<0 for v in owners_delta),
                         no_more=h["totals"]["calls"] <= b["totals"]["calls"])
    result["checks"] = checks
    result["pass"] = all(m["count"]>0 and Fraction(m["account"])>0 and m["no_more"]
                         for m in checks.values())
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main(*(Path(p) for p in sys.argv[1:]))
