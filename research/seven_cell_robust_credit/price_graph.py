"""Counterfactual reachability after the registered release. Replay every recorded decision first."""
from collections import defaultdict
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from calendar_fit import memory
from calendar_graph import features,rank,score
from calendar_method import ANCHOR,fit,mutate
from day_transfer import context,moments
from deferred_check import wire
from fremont_reference import recorded
from metro_fit import inputs
from price_trial import CONTROL,SITES,YEARS,year_key
from scale_audit import check
from settle_split_check import digest


def check_year(y,original,history,root,r,codes,prior):
    def read(name,key):
        raw = (root/f"{name}{y}").read_bytes()
        check(digest(raw)==r[key])
        return json.loads(raw)
    ab,c = [json.loads((root/f"source{y}{part}").read_bytes()) for part in ("AB","C")]
    check(digest(wire(ab))==r["ab"] and digest(wire(c))==r["c"])
    stage = read("stage","stage")
    shown = read("requests","visible")
    sealed = read("sealed","sealed")
    choices = read("choices","choices")
    check(choices["stage"]==r["stage"] and choices["visible"]==r["visible"])
    mem,age = memory(y,original,history)
    check(stage["archive"]==age and not r["missing"] and not stage["missing"])
    for v,e in prior:
        for k in sorted(v):
            for f in range(2):
                mem[1,f] += moments(context(v[k]),e[k],bool(f))
    before,after,answers = {},{},{}
    for site in SITES:
        key = year_key(site,y)
        for p in "ABC":
            ok,req,err,_ = inputs(root/(("AB" if p!="C" else "C")+str(y)),ab if p!="C" else c,key,p)
            check(ok)
            if p=="B":
                before[key] = features(req)
            if p=="C":
                check(shown[key]==req and sealed[key]==err)
                after[key] = features(req)
                answers[key] = np.asarray(err,dtype=np.int64)
    prior.append((shown,sealed))
    groups = defaultdict(list)
    for tag,rec in stage["models"].items():
        groups[tuple(rec["code"])].append(tag)
    result = {}
    for code in sorted(codes|groups.keys()):
        b = fit(code,mem)
        B,C = [{k:rank(v,b,code[3]) for k,v in x.items()} for x in (before,after)]
        scores = {k:score(answers[k],a) for k,a in C.items()}
        total = [sum(row[i] for row in scores.values()) for i in range(3)]
        row = dict(code=list(code),model=digest(wire(b.tolist())),positions=digest(wire(B)))
        for tag in groups.get(code,[]):
            check(row==stage["models"][tag] and choices["actions"][tag]==C)
            check(r["totals"][tag]==total)
            check(all(r["sites"][k]["scores"][tag]==v for k,v in scores.items()))
        result[code] = dict(**row,C=digest(wire(C)),total=total,scores=scores)
    return result


def edge(rows,old,new):
    a,b = rows[old],rows[new]
    check(a["total"][2]==b["total"][2])
    wins = sum(v[0]<a["scores"][k][0] for k,v in b["scores"].items())
    change = old!=new and (old[3]!=new[3] or a["model"]!=b["model"])
    both = a["positions"]!=b["positions"] and a["C"]!=b["C"]
    saved = a["total"][0]-b["total"][0]
    hits = b["total"][1]-a["total"][1]
    return dict(strict=wins,saved=saved,hits=hits,changed=change and both,
                passed=change and both and wins>=3 and saved>0 and hits>=0)


def run(original,history,root):
    report = recorded("price_trial.json")
    prior,book,keys = [],[],[]
    codes = {ANCHOR}
    key = digest(wire(report["pins"]))
    for y,r in zip(YEARS,report["years"],strict=True):
        check(r["year"]==y and r["previous"]==key)
        key = digest(wire(r))
        check((root/f"result{y}").read_bytes()==wire(r))
        facts = check_year(y,original,history,root,r,codes,prior)
        keys.append(digest(wire(list(facts.values()))))
        book.append(facts)
        codes = {v for w in codes for v in mutate(w)}
    check(key==report["final"])
    costs = report["comparison"]["costs"]
    items = []
    for i,j in product(range(6),repeat=2):
        u = mutate(ANCHOR)[i]
        v = mutate(u)[j]
        first,second = edge(book[1],ANCHOR,u),edge(book[2],u,v)
        seq = (book[1][u]["total"],book[2][v]["total"])
        total = [sum(z[k] for z in seq) for k in range(3)]
        check(all(total[2]==costs[k][2] for k in CONTROL))
        ok = all(total[0]<costs[k][0] and total[1]>=costs[k][1] for k in CONTROL)
        both = first["passed"] and second["passed"]
        annual = all(row[0]<=r["totals"][k][0] for row,r in zip(seq,report["years"][1:],strict=True)
                     for k in ("E0","W0"))
        items.append(dict(path=[i,j],first=first,second=second,total=total,
                          inherited=both,controls=ok,annual=annual,passed=both and ok and annual))
    live = [r["selected"]["Q"] for r in report["years"][:2]]
    row = next(t for t in items if t["path"]==live)
    check(row["total"]==costs["Q0"] and row["passed"]==report["comparison"]["passed"])
    for r,k in zip(report["years"][1:],("first","second"),strict=True):
        check(all(row[k][q]==r["edge"][q] for q in ("saved","strict","hits","passed")))
    return dict(programs=list(map(len,book)),digests=keys,deploy=live,paths=items,
                first=sum(r["first"]["passed"] for r in items[::6]),
                second=sum(r["second"]["passed"] for r in items),
                counts={k:sum(r[k] for r in items) for k in ("inherited","controls","annual","passed")})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
