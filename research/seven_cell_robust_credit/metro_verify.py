"""Independent held-out replay and confirmed metrics from all valid 15-minute records."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from deferred_check import wire
from fremont_reference import recorded
from grow_review import example
from metro_review import IDS,dense,m8,ordering,passed,predicted,training
from scale_audit import check
from settle_split_check import digest


def selected(cities,history,calibration,models):
    output,charges = ordering(cities,calibration)
    daily = Counter(s[:10] for k,s in output["old"])
    scores = defaultdict(dict)
    for k,rows in cities.items():
        pred = predicted(models[k],rows)
        for row,value in zip(rows,pred,strict=True):
            t,x,loss,r,med,states,g,rank = row
            index = k,t
            scores["X"][index] = x
            scores["A16"][index] = r
            scores["M8"][index] = m8(row)
            scores["boost"][index] = value
    def sort(site,measure):
        count = Counter((k,s[:10]) if site else s[:10] for k,s in measure)
        taken = Counter()
        chosen = set()
        for z,val in sorted(measure.items(),key=lambda pair:(-pair[1],pair[0])):
            k,t = z
            idx = (k,t[:10]) if site else t[:10]
            if taken[idx]<(count[idx]//4 if site else daily[idx]):
                chosen.add(z)
                taken[idx] += 1
        return chosen
    for name,data in scores.items():
        output["q_"+name] = sort(True,data)
        if name in {"X","boost"}:
            output[name] = sort(False,data)
    for first in ("M8","R"):
        output["E_"+first] = set()
        for year,book in sorted(history.items()):
            if book is not None:
                label = book["search"][first]["policy"]
                output["E_"+first].update(z for z in output[label] if z[0].endswith(year))
    return output,digest(wire(sorted(scores["boost"].items())))


def settle(err,paid,roster):
    members = set(paid).intersection(roster)
    good = sum(err[j]<=20 for j in roster)+sum(1 if err[j]>20 else -1 for j in members)
    total = sum(err[j] for j in roster)+sum(20-err[j] for j in members)
    return [good,total,len(members)]


def replay(folder,work,stage,models,calibration):
    ref = recorded("metro_c.json")
    official = recorded("metro_scored.json")
    tables,missing,avail,effects,public = {},dict(stage["missing"]),{},{},{}
    for y in range(2016,2026):
        for s in IDS:
            k = f"{s}_{y}"
            grid,raw,groups = dense(folder,ref,k,"C")
            if not passed(groups,1):
                missing.setdefault(k,[]).append("C")
            if k not in missing:
                rows = example(grid,stage["sites"][k]["cut"])
                tables[k] = rows
                public[k] = [[t[0],t[1]] for t in rows]
                avail[k] = raw
                effects[k] = [t[2] for t in rows]
    plans,signature = selected(tables,stage["years"],calibration,models)
    check(missing==official["missing"] and tables.keys()==official["records"].keys())
    check(digest(wire(dict(requests=public)))==official["roster"])
    check(digest(wire(dict(answer=effects,missing=missing,raw=avail,roster=official["roster"])))==official["answers"])
    data = (work/"actions").read_bytes()
    check(digest(data)==official["actions"])
    moves = json.loads(data)
    check(moves["teacher"]==signature and moves["stage"]==digest(wire(stage))==official["model"])
    check(moves["roster"]==official["roster"] and moves["positions"].keys()==tables.keys())
    check(len(plans)==15 and len(tables)+len(missing)==50)
    counts = Counter()
    for k,rows in sorted(tables.items()):
        uses = {method:[i for i,row in enumerate(rows) if (k,row[0]) in mask] for method,mask in plans.items()}
        check(uses==moves["positions"][k])
        stats = {label:settle(effects[k],ids,range(len(rows)))+settle(effects[k],ids,avail[k])
                 for label,ids in uses.items()}
        check(official["records"][k]==dict(tasks=len(rows),raw=len(avail[k]),scores=stats,positions=digest(wire(uses))))
        counts.update(tasks=len(rows),raw=len(avail[k]),decisions=len(rows)*len(uses),
                      reads=sum(len(ids) for ids in uses.values()),plans=len(uses))
    volume = {method:Counter(t[:10] for _,t in mask) for method,mask in plans.items()}
    check(digest(wire(volume))==official["calendar"] and len(plans["old"])==moves["allocated"])
    return dict(verified=digest(wire(official)),actions=official["actions"],models=len(models),
                counts=counts,stations=len(tables),days_with_reads=len(volume["old"]))


if __name__=="__main__":
    source,folder,work = map(Path,sys.argv[1:])
    stage = recorded("metro_fitted.json")
    with threadpool_limits(limits=1):
        models,calibration,counts = training(source,stage)
        check(counts==recorded("metro_review.json")["terms"])
        result = replay(folder,work,stage,models,calibration)
    print(json.dumps(result,sort_keys=True,indent=2))
