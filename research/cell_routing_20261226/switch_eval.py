"""Score frozen switches. Separately enumerate post-hoc ceilings via Boolean cubes."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from match_eval import load
from prefix import HERE, require
from retail_pointer import reference, split
from scale import evaluations
from switch_fit import BITS, MASKS, CONDITIONS, UNNAMED, options, prefer

PIN = "d2a4d49ace0e303ab7bc3340b190bbea6f5ab7d19ac6b476276467e4f87ca7e7"


def frozen():
    content = (HERE/"switch_lock.json").read_bytes()
    require(sha256(content).hexdigest() == PIN, "switch revision")
    z = json.loads(content)
    for k,h in z["code"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest() == h, "selector source")
    return z["folds"]


def cube(events, required):
    """Each event is (signal, baseline hit, committee hit) on one goal order."""
    if len(events) != required:
        return None
    on = off = 0
    for k, a, b in events:
        if not a:
            on |= 1 << k
        if not b:
            off |= 1 << k
    return None if on & off else (on, off)


def score_user(test, heads, catalog):
    group = Counter()
    exact = Counter()
    work = np.zeros(16, dtype=np.int32)
    rows = work.copy()
    changed = work.copy()
    off_target = work.copy()
    for goal, seen in test:
        # Do not consult the goals to decide which rosters to read.
        panel = []
        for c in seen:
            j, a, b, n = options(c, heads)
            ids = tuple(c.products[i] for i in (a,b))
            for k in ids:
                require(catalog[k]["product_id"] == k and catalog[k]["variants"], "return")
            work[j] += n
            rows[j] += 1
            changed[j] += a != b
            panel.append((c.order, j, ids))
        require(len(set(k for k, _, _ in panel)) == len(panel), "duplicate order")
        events = []
        for k, j, (a,b) in panel:
            if k in goal:
                events.append((j, a in goal[k], b in goal[k]))
            else:
                off_target[j] += 1
        key = cube(events, len(goal))
        if key is not None:
            group[key] += 1
            if all(len(v) == 1 for v in goal.values()):
                exact[key] += 1
    hits = np.zeros(len(MASKS), dtype=np.int32)
    complete = hits.copy()
    for (on, off), n in group.items():
        mask = (MASKS & (on | off)) == on
        hits[mask] += n
        complete[mask] += exact[(on, off)]
    return hits, complete, work, rows, changed, off_target


def solve(hits, complete, work):
    cost = BITS @ work
    scores = hits.sum(axis=0)
    protected = (hits >= hits[:, :1]).all(axis=0)
    result = {}
    for key, cap in (("any", cost[-1]), ("half", cost[-1]//2),
                     ("quarter", cost[-1]//4), ("tenth", cost[-1]//10)):
        for keep in (False, True):
            legal = cost <= cap
            if keep:
                legal &= protected
            a = prefer(scores, cost, legal)
            result[key+("_retain" if keep else "")] = dict(
                mask=a, hits=int(scores[a]), cost=int(cost[a]), full=int(complete[:, a].sum()),
                count=int(legal.sum()), losers=int(np.sum(hits[:, a] < hits[:,0])))
    return result


def observed(plans, hits, complete, den, work, rows):
    selector = np.array(plans).repeat(6)
    index = (np.arange(36), selector)
    v = hits[index]
    c = complete[index]
    change = v-hits[:,0]
    cost = int(np.sum(work*BITS[selector]))
    return dict(hits=int(v.sum()), full=int(c.sum()), work=cost, by_owner=v.tolist(),
                winners=int((change > 0).sum()), losers=int((change < 0).sum()),
                queries=int(np.sum(rows*BITS[selector])),
                macro=str(sum(F(int(x), n) for x,n in zip(v, den, strict=True))/36))


def main(tau, retail, folder):
    frozen_rows = frozen()
    orders, catalog, owners, goals = reference(retail)
    test = evaluations(tau, orders, owners, goals)
    data = []
    den = []
    for fold, m in enumerate(load(folder)):
        for u in split(owners, fold)[1]:
            den.append(len(test[u]))
            data.append(score_user(test[u], m["singles"], catalog))
    h, c, w, r, change, off = [np.stack(z) for z in zip(*data, strict=True)]
    require((sum(den), int(r.sum()), int(off.sum()), int(w.sum())) == (284,482,191,6692),
            "roster accounting")
    ref = json.loads((HERE/"match_results.json").read_bytes())
    for i, label in ((0,"rule"), (-1,"singles")):
        col = ref["columns"].index(label)
        require(h[:,i].tolist() == [row[col] for row in ref["per_owner"]]
                and str(int(c[:,i].sum())) == ref["results"][label]["complete"], "shared scores")
    patterns = {k:[v["plans"][k]["mask"] for v in frozen_rows] for k in CONDITIONS}
    patterns.update(rule=[0]*6, singles=[65535]*6, unnamed=[UNNAMED]*6)
    obs = {k:observed(b, h, c, den, w, r) for k,b in patterns.items()}
    p = obs["protected"]
    passed = p["hits"] > 203 and not p["losers"] and p["full"] >= 151 and p["work"] <= 3346
    by_fold = []
    for j in range(6):
        ix = slice(6*j,6*j+6)
        by_fold.append(solve(h[ix], c[ix], w[ix].sum(axis=0)))
    caps = solve(h, c, w.sum(axis=0))
    probes = {str(i):observed([1 << i]*6, h, c, den, w, r) for i in range(16)}
    doc = dict(pin=PIN, code={f:sha256((HERE/f).read_bytes()).hexdigest() for f in (
        "switch_eval.py", "scale.py", "match_results.json")}, trials=den,
               costs=w.sum(axis=0).tolist(), rows=r.sum(axis=0).tolist(),
               off_target=off.sum(axis=0).tolist(), changed=change.sum(axis=0).tolist(),
               observed=obs, single_signal=probes, ceilings=caps, separate_folds=by_fold,
               primary_pass=passed)
    print(json.dumps(doc, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main(*(Path(v) for v in sys.argv[1:]))
