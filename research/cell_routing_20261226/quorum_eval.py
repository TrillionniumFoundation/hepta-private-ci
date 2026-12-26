"""Settle conditional decisions for a frozen bank of 30 heads and audit all 18-subsets."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from math import comb, prod
from pathlib import Path
import sys

import numpy as np

from pointer_fit import key
from prefix import HERE, require
from quorum import decide, early, subset_winners, tolerance
from retail_pointer import reference, split
from rotate_eval import PIN
from scale import evaluations
from switch_fit import signals

LEVELS = (0,1,3,6,12)
TOTAL = comb(30,18)
NAMES = ("rule", *(f"k{j}" for j in LEVELS), "mode", "draw")


def fixed(n, label):
    return [int(i == label) for i in range(n)]


def decide_all(c, heads, mask, audit):
    rule = c.rule[0]
    width = len(c.x)
    base = fixed(width,rule)
    out = {k:base for k in NAMES}
    work = Counter()
    if not (mask >> signals(c)) & 1:
        return out, work
    audit["routed"] += 1
    votes = (heads @ c.x.T).argmax(axis=1).tolist()
    count = [votes.count(i) for i in range(width)]
    best = count.index(max(count))
    limit = tolerance(count, best)
    audit["tolerance_"+str(limit)] += 1
    many = subset_winners(count,18)
    mode = many.index(max(many))
    audit["mode_change"] += mode != best
    audit["some_subset_change"] += many[best] < TOTAL
    audit["full_overrides"] += best != rule
    require((limit >= 12) == (many[best] == TOTAL), "subset unanimity")
    for k in LEVELS:
        label, cost = early(votes, width, rule, k)
        require(label == decide(count, rule, k), "stopping")
        name = f"k{k}"
        work[name] += cost
        audit["override_"+name] += label != rule
        out[name] = fixed(width,label)
    out["mode"] = fixed(width,mode)
    work["mode"] += 30
    out["draw"] = [F(v,TOTAL) for v in many]
    work["draw"] += 18
    return out, work


def score(test, catalog, heads, mask, audit):
    ok, exact, work = Counter(), Counter(), Counter()
    for goal, seen in test:
        source = {}
        for c in seen:
            audit["contexts"] += 1
            plans, charge = decide_all(c, heads, mask, audit)
            work.update(charge)
            for p in c.products:
                require(catalog[p]["product_id"] == p and catalog[p]["variants"], "catalog")
            require(c.order not in source, "duplicate")
            source[c.order] = c.products, plans
        if not set(goal).issubset(source):
            continue
        single = all(len(s) == 1 for s in goal.values())
        for name in NAMES:
            probs = []
            for k, labels in goal.items():
                products, plans = source[k]
                probs.append(sum(v for p,v in zip(products, plans[name], strict=True)
                                 if p in labels))
            hit = prod(probs)
            ok[name] += hit
            exact[name] += hit*single
    return ok, exact, work


def results(data):
    out = {}
    for k in NAMES:
        winners = [row[0][k]-row[0]["rule"] for row in data]
        hit, full, work = [sum(row[i][k] for row in data) for i in range(3)]
        passed = hit > 203 and min(winners) >= 0 and full >= 151 and work <= 3346
        out[k] = dict(hit=str(hit), full=str(full), work=work, passed=passed,
                      winning=sum(q > 0 for q in winners), losing=sum(q < 0 for q in winners),
                      by_owner=[str(q) for q in winners])
    return out


def main(tau, retail, folder):
    raw = (HERE/"rotate_lock.json").read_bytes()
    require(sha256(raw).hexdigest() == PIN, "plans")
    z = json.loads(raw)
    for f,h in z["source"].items():
        require(sha256((HERE/f).read_bytes()).hexdigest() == h, "fit")
    orders, catalog, owners, goals = reference(retail)
    test = evaluations(tau, orders, owners, goals)
    data, sizes = [], []
    audit = Counter()
    for fold, row in enumerate(z["folds"]):
        heads = np.load(folder/f"fold{fold}.npy", allow_pickle=False)
        require(key(heads) == row["digest"], "head")
        mask = row["combined"][0][0]
        for u in split(owners, fold)[1]:
            sizes.append(len(test[u]))
            data.append(score(test[u], catalog, heads, mask, audit))
    out = results(data)
    require((sum(sizes), audit["contexts"], audit["routed"]) == (284,482,81), "gate")
    require(out["rule"]["hit"] == "203" and out["rule"]["full"] == "151", "reference")
    result = dict(lock=PIN, scope=sizes, total_subsets=TOTAL, audit=audit, results=out,
                  source={k:sha256((HERE/k).read_bytes()).hexdigest() for k in (
                      "QUORUM_PLAN.md","quorum.py","quorum_eval.py","rotate_eval.py","scale.py")})
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main(*(Path(p) for p in sys.argv[1:]))
