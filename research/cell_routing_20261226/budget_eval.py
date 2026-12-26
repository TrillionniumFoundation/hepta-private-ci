"""Evaluate allocations after all order reads, before any reply from a new teacher."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from allocate import candidates, distribution, feasible
from budget_fit import eligible, pattern
from prefix import HERE, file_bytes, require
from retail_pointer import DB, episodes, people, reference
from roster import MODES, TEACHERS, start

PIN = "015337787173aecd3872b3148281752b47e9b6fe00a472421ca51bd795532a88"
METHODS = ("even","product","additive","plain","twice")
FIELDS = ("hit","full","calls","off","moved","wins","losses")


def plans(counts, buckets):
    # Learner input is only the discrete signals and the fixed training summary.
    m = len(buckets)
    cells = [counts[j] for j in buckets]
    prior = [sum(v) for v in zip(*counts,strict=True)]
    return dict(even=((1,)*m,), twice=((2,)*m,), product=candidates(cells),
                additive=candidates(cells,True), plain=candidates([prior]*m))


def result(ctx, b, catalog, goal):
    selected = {}
    for c,n in zip(ctx,b,strict=True):
        selected[c.order] = set()
        for i in c.rule[:n]:
            k = c.products[i]
            require(catalog[k]["product_id"] == k and catalog[k]["variants"], "lookup")
            selected[c.order].add(k)
        require(len(selected[c.order]) == n, "distinct query")
    require(set(goal) <= set(selected), "visibility")
    return (int(all(goal[k] & selected[k] for k in goal)),
            int(all(goal[k] <= selected[k] for k in goal)),sum(b),
            sum(len(v) for k,v in selected.items() if k not in goal),sum(x == 0 for x in b))


def evaluate(ctx, counts, catalog, goal):
    m = len(ctx)
    fit = plans(counts,[pattern(c) for c in ctx])
    # Every strategy is fixed before the diagnostic oracle is evaluated.
    allocations = {(mode,k):distribution(ties,mode) for k,ties in fit.items() for mode in MODES}
    z = {b:result(ctx,b,catalog,goal) for b in feasible(m)}
    oracle = tuple(max(v[j] for v in z.values()) for j in (0,1))
    z[(2,)*m] = result(ctx,(2,)*m,catalog,goal)
    baseline = z[(1,)*m][0]
    rows = {}
    for tag, dist in allocations.items():
        divisor = sum(dist.values())
        total = [0]*len(FIELDS)
        for b,t in dist.items():
            v = z[b]
            row = (*v,int(v[0]>baseline),int(v[0]<baseline))
            total = [p+t*q for p,q in zip(total,row,strict=True)]
        rows[tag] = [F(x,divisor) for x in total]
    return rows, oracle


def panel(tau, t, users, orders, owners, goals, catalog, fits):
    index = {u:i for i,u in enumerate(people(owners))}
    sums = {(m,k):[F()]*len(FIELDS) for m in MODES for k in METHODS}
    by_user = {tag:[F()]*36 for tag in sums}
    facts = Counter()
    for e in episodes(tau,t):
        task = e["task_id"]
        if task not in owners:
            continue
        facts["trials"] += 1
        u = owners[task]
        s = start(e,u,users,orders)
        if s is None:
            facts["absent"] += 1
            continue
        i = index[u]
        facts["reads"] += len(s.keys)
        ctx = eligible(orders,s)
        facts["eligible"] += len(ctx)
        counts = fits[i//6]
        facts["empty_bins"] += sum(sum(counts[pattern(c)]) == 0 for c in ctx)
        rows, oracle = evaluate(ctx,counts,catalog,goals[task])
        facts["hit_ceiling"] += oracle[0]
        facts["full_ceiling"] += oracle[1]
        for tag,row in rows.items():
            sums[tag] = [x+y for x,y in zip(sums[tag],row,strict=True)]
            by_user[tag][i] += row[0]
    require(facts["trials"] == 284, "scope")
    before = json.loads((HERE/"roster_results.json").read_bytes())["panels"][TEACHERS[t]]
    prior = before["results"]["source"]["all"]
    output = {}
    for m in MODES:
        base = sums[m,"even"]
        require([int(prior[x]) for x in ("hits","full","queries","off_queries")] == base[:4]
                and facts["reads"] == int(prior["reads"]), "equal baseline")
        output[m] = {}
        for k in METHODS:
            col = sums[m,k]
            changes = [x-y for x,y in zip(by_user[m,k],by_user[m,"even"],strict=True)]
            require(sum(changes) == col[0]-base[0] == col[5]-col[6]
                    and col[2] == base[2]*(2 if k=="twice" else 1), "mass")
            ok = col[0]>base[0] and col[1]>=base[1] and min(changes)>=0 and col[2]<=base[2]
            output[m][k] = dict(zip(FIELDS,map(str,col),strict=True),delta=list(map(str,changes)),
                                beneficial=sum(d>0 for d in changes),
                                harmed=sum(d<0 for d in changes), passed=ok)
    return dict(summary=facts, results=output)


def main(tau, retail):
    raw = (HERE/"budget_lock.json").read_bytes()
    require(sha256(raw).hexdigest() == PIN, "fit")
    data = json.loads(raw)
    for k,h in data["code"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest() == h, "dependency")
    orders,catalog,owners,goals = reference(retail)
    users = json.loads(file_bytes(retail,DB))["users"]
    result = {name:panel(tau,t,users,orders,owners,goals,catalog,data["fit"][name])
              for t,name in enumerate(TEACHERS)}
    out = dict(pin=PIN, panels=result, source={k:sha256((HERE/k).read_bytes()).hexdigest()
              for k in ("allocate.py","budget_eval.py","roster_results.json")})
    print(json.dumps(out, sort_keys=True, separators=(",",":")))


if __name__ == "__main__":
    main(*(Path(p) for p in sys.argv[1:]))
