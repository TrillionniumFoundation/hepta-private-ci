"""Retrospective cross-source diagnosis of the strict selection gate."""
from collections import Counter
import ctypes
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import sys

from circuit import Circuit, OFFSET, digest
import cross
from evaluate import MAX, require
from replay import read, same
import shared

PIN = "cbe001625bdcace7642533fe43b432cc71a78ae50847c5449086164d9fd0ad02"
ARMS = ("keep", *cross.RULES)


def load(path):
    same(digest(path), PIN, "held-out library")
    fn = ctypes.CDLL(str(path.resolve())).held_out
    fn.argtypes = [ctypes.c_uint64]*3
    fn.restype = ctypes.c_uint64
    return fn


def qualify(fn):
    count = 0
    for s, x, n in product([-69632, *range(-18, 19), 69632], range(-17,18), [0,1,2,4095,4096]):
        actual = fn(OFFSET+s, 17+x, n)
        same(actual, OFFSET+(n*x if s-x > 0 else 0), "held-out score")
        count += 1
    bad = [(61439, 0, 0), (200705, 0, 0), (OFFSET, 35, 1), (OFFSET, 1, 4097),
           (MAX, 0, 1), (OFFSET, MAX, 1), (OFFSET, 0, MAX)]
    for args in bad:
        same(fn(*args), MAX, "invalid")
    return [count,len(bad)]


def held(table, parent, action, delta, op):
    hist = Counter()
    for i,(n,w,l,_,_) in enumerate(table):
        direction = (action>>i & 1)-(parent>>i & 1)
        hist[15*direction] += w
        hist[-17*direction] += l
        hist[-direction] += n-w-l
    values = list(hist.elements())
    same(sum(values), delta, "B gain")
    ans = sum(op(OFFSET+delta, 17+x, n)-OFFSET for x,n in hist.items() if n)
    # Independent exact deletion. Prefix and suffix sums exclude i without
    # using the aggregate decision. All sums are integer.
    suffix = [0]*(len(values)+1)
    for i in reversed(range(len(values))):
        suffix[i] = suffix[i+1]+values[i]
    left, reference = 0, 0
    for i,x in enumerate(values):
        reference += x if left+suffix[i+1] > 0 else 0
        left += x
    same(ans, reference, "direct deletion")
    correction = sum(x for x in values if x>=delta) if delta>0 else -sum(x for x in values if x<delta)
    same(max(0, delta)-ans, correction, "pivotal rows")
    require(correction >= 0, "sign")
    return ans


def estimate(tables, training, op):
    report = {}
    for name, by_parent in training.items():
        evaluated = {}
        for key, records in by_parent.items():
            rows = {rule: Counter() for rule in ARMS}
            for t,(parent, masks, v) in enumerate(records):
                b = tables[name][t//2,t%2].tolist()
                for j, rule in enumerate(cross.RULES):
                    loo = held(b, parent, masks[j], v[j], op)
                    naive = max(0, v[j])
                    rows[rule].update(dict(same_b=naive, delete_one=loo,
                                           gap=naive-loo, nonzero=int(naive!=loo)))
            evaluated[key] = {rule: {k: row[k] for k in ("same_b","delete_one","gap","nonzero")}
                              for rule,row in rows.items()}
        report[name] = evaluated
    return report


def choices(other):
    # A single call never receives the held source. Each training source has unit mass.
    totals = {a: sum((Fraction(scores[a], n) for scores,n in other.values()), start=Fraction())
              for a in ARMS}
    return max(ARMS, key=totals.get)


def run(folder, replay, shared_lib, held_lib):
    op = load(held_lib)
    api = Circuit(replay)
    same(api.libs, read("shared_lock.json")["native"], "libraries")
    same(digest(shared_lib), read("shared_lock.json")["kernel"], "shared library")
    tables = dict(cross.sources(folder, replay, api))
    ab = {k:v[:,:,:2].copy() for k,v in tables.items()}
    actions = cross.train(ab, api, shared.load(shared_lib))
    b = {k:v[:,:,1].copy() for k,v in ab.items()}
    report = estimate(b, actions, op)
    sizes = {k:int(v[:,:,:,0].sum()) for k,v in b.items()}
    previous = read("cross.json")
    same(cross.result({k:v[:,:,2] for k,v in tables.items()}, actions, cross.select(actions, sizes), api),
         previous, "unchanged crossed results")
    records, by_parent = {}, {}
    for key in cross.PARENTS:
        # Preserve negative contributions when adding the signed fields.
        pre = {a: {k:sum(r[key][a][k] for r in report.values()) for k in report[cross.NAMES[0]][key][a]}
               for a in ARMS[1:]}
        selectors = {}
        for method in ("same_b", "delete_one", "history_c"):
            selected, gains, rates = {}, {}, []
            for name in cross.NAMES:
                other = {}
                for source in cross.NAMES:
                    if source == name:
                        continue
                    if method == "history_c":
                        old = previous["groups"][source][key]
                        values = {"keep":0, **{a:old[a]["actual"] for a in ARMS[1:]}}
                        other[source] = values,old["label"]["rows"]
                    else:
                        other[source] = {a:report[source][key][a][method] for a in ARMS},sizes[source]
                require(len(other) == 11 and name not in other, "source leakage")
                chosen = choices(other)
                selected[name] = chosen
                outcomes = previous["groups"][name][key]
                value = 0 if chosen == "keep" else outcomes[chosen]["actual"]
                gains[name] = value
                rates.append(Fraction(value, outcomes["label"]["rows"]))
                records.setdefault(name, {}).setdefault(key, {})[method] = [chosen, value]
            selectors[method] = dict(counts=dict(Counter(selected.values())), gain=sum(gains.values()),
                                     mean_rate=float(sum(rates)/len(rates)),
                                     signs=[sum(v>0 for v in rates),sum(v==0 for v in rates),
                                            sum(v<0 for v in rates)])
        by_parent[key] = dict(estimates=pre, selectors=selectors)
    return dict(post_hoc=True, source_results=records, overall=by_parent, checks=qualify(op),
                b_rows=sum(sizes.values()), tasks=64*len(tables), candidate_pairs=64*len(tables)*6,
                library=PIN, source=digest(Path(__file__).with_name("held_out.hepta")))


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), sort_keys=True, indent=2))
