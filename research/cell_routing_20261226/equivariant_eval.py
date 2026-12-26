"""Order equivariance, robustness and actual task outcomes under a fixed total budget."""
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys

from allocate import feasible
from budget_eval import PIN, result
from budget_fit import pattern, eligible
from equivariant import allocate, same
from prefix import HERE, file_bytes, require
from retail_pointer import DB, reference, episodes, people
from roster import TEACHERS, start


def check_record(counts, ctx, goal, catalog, audit):
    bins = [pattern(c) for c in ctx]
    m = len(ctx)
    jobs = allocate(counts,bins)
    for p in permutations(range(m)):
        alt = allocate(counts,[bins[i] for i in p])
        require(all(alt[k] == (tuple(b[i] for i in p),tie,gain) for k,(b,tie,gain) in jobs.items()),
                "permutation changed outputs")
        audit["permutations"] += 1
    require(all(same(bins,b) for b,_,_ in jobs.values()), "equivariance")
    unseen = any(sum(counts[j]) == 0 for j in bins)
    audit["unseen"] += unseen
    supported = [b for b in feasible(m) if same(bins,b)]
    scores = {b:result(ctx,b,catalog,goal) for b in supported}
    audit["oracle"] += max(v[0] for v in scores.values())
    audit["oracle_full"] += max(v[1] for v in scores.values())
    audit["eligible"] += m
    base = scores[(1,)*m][0]
    for k,(b,tie,gain) in jobs.items():
        hits,full,calls,off,moved = scores[b]
        yield k, Counter(hits=hits,full=full,calls=calls,off=off,moved=moved,
                         wins=int(hits>base),losses=int(hits<base),tie=int(tie),
                         changed=int(gain>1),unseen_changed=int(unseen and gain>1))


def main(tau, retail):
    raw = (HERE/"budget_lock.json").read_bytes()
    require(sha256(raw).hexdigest() == PIN, "lock")
    z = json.loads(raw)
    for k,h in z["code"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest() == h, "upstream")
    orders,catalog,owners,goals = reference(retail)
    users = json.loads(file_bytes(retail,DB))["users"]
    index = {u:j for j,u in enumerate(people(owners))}
    panels = {}
    for t,name in enumerate(TEACHERS):
        audit = Counter()
        totals = defaultdict(Counter)
        delta = defaultdict(lambda:[0]*36)
        for e in episodes(tau,t):
            task = e["task_id"]
            if task not in owners:
                continue
            u = owners[task]
            s = start(e,u,users,orders)
            audit["trials"] += 1
            if s is None:
                audit["absent"] += 1
                continue
            i = index[u]
            ctx = eligible(orders,s)
            fit = z["fit"][name][i//6]
            for k,row in check_record(fit,ctx,goals[task],catalog,audit):
                totals[k].update(row)
                delta[k][i] += row["wins"]-row["losses"]
        base = totals["even"]
        require(audit["trials"] == 284, "panel")
        for k,row in totals.items():
            d = delta[k]
            require(row["calls"] == audit["eligible"]
                    and sum(d) == row["hits"]-base["hits"] == row["wins"]-row["losses"],
                    "comparisons")
            row["winners"] = sum(s>0 for s in d)
            row["losers"] = sum(s<0 for s in d)
            row["passed"] = sum(d)>0 and min(d)>=0 and row["full"]>=base["full"]
        panels[name] = dict(audit=audit,totals=totals,delta=delta)
    out = dict(pin=PIN, panels=panels, source={k:sha256((HERE/k).read_bytes()).hexdigest()
               for k in ("allocate.py","equivariant.py","EQUIVARIANT_PLAN.md",
                         "equivariant_eval.py","budget_eval.py")})
    print(json.dumps(out,sort_keys=True,separators=(",",":")))


if __name__ == "__main__":
    main(*(Path(v) for v in sys.argv[1:]))
