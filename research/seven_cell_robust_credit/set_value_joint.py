"""Invalidate or witness a single global mixture across the already evaluated phases."""
from collections import Counter
from fractions import Fraction
from functools import cmp_to_key
from pathlib import Path
import json
import sys

from set_value_surface import (BEGIN,LOW,METHODS,SCALE,check,compare,digest,evaluate_at,load_rows,
                               metrics,point,read,requirements,transitions)

PHASES = "BCS"


def margins(total,phase,limits):
    f,g,h,*wins = total
    robust,stress,den = limits[phase]
    if phase=="S":
        return [f-stress[0],h-stress[2]]
    return [f-robust[0],g-robust[1],h-robust[2],min(wins)-1]


def outcome(rows,phase,total,limits):
    n = len(rows)
    f,g,h,*wins = total
    gap = margins(total,phase,limits)
    base = limits[phase][1]
    return dict(mean=round(f/n/10000,10),macro=round(g/limits[phase][-1]/10000,10),
                total=f,hit=h,balance=wins,margin=gap,eligible=min(gap)>=0,
                b_rule=(f>=base[0]+100*n and g>=base[1] and h>=base[2]) if phase=="B" else None)


def evaluate(packets,limits,alpha,beta,original=None):
    # Arbitrary rational constant. Units are SCALE in the inner comparison.
    output = {}
    for phase,rows in packets.items():
        total,decisions = evaluate_at(rows,(beta*SCALE,0),alpha)
        if original:
            check(original[phase]==total,"rational realization")
        output[phase] = dict(outcome(rows,phase,total,limits),decision=decisions)
    return dict(alpha=str(alpha),beta=str(beta),results=output)


def sweep(packets,limits):
    rows = sum(packets.values(),[])
    group = [p for p,items in packets.items() for _ in items]
    pivots = sorted({LOW,(0,0),*((a,b) for _,_,opts,_ in rows for a,b,_ in opts)})
    facts = metrics(rows)
    counts,flags = Counter(),Counter()
    for_test = {}
    def visit(u,v,side):
        counts["evaluated"] += 1
        flags_ok = ""
        for p in PHASES:
            if min(margins(total[p],p,limits))>=0:
                flags_ok += p
        flags[flags_ok or "-"] += 1
        if not flags_ok:
            return
        for k in ("BC","BS","CS","BCS"):
            if set(k)<=set(flags_ok):
                counts[k] += 1
                if k not in for_test:
                    for_test[k] = pivot,point(u,v,side),{p:t.copy() for p,t in total.items()}
        for k in flags_ok:
            counts[k] += 1
        if "CS" in flags_ok:
            r = limits["B"][1]
            b = total["B"]
            if b[0]>=r[0]+len(packets["B"])*100 and b[1]>=r[1] and b[2]>=r[2]:
                counts["original_B_CS"] += 1
                if "original_B_CS" not in for_test:
                    for_test["original_B_CS"] = pivot,point(u,v,side),{p:t.copy() for p,t in total.items()}

    for pivot in pivots:
        current = [None]*len(rows)
        total = {p:[0]*(len(METHODS)+2) for p in PHASES}
        events = transitions(rows,pivot)
        counts["roots"] += len(events)
        check(len(events[BEGIN])==len(rows),"complete")
        def change(i,z):
            if current[i]==z:
                return
            prev = current[i]
            current[i] = z
            nums = total[group[i]]
            if prev is None:
                for j,add in enumerate(facts[i][z]):
                    nums[j] += add
            else:
                old = facts[i][prev]
                for j,add in enumerate(facts[i][z]):
                    nums[j] += add-old[j]
        for (u,v) in sorted(events,key=cmp_to_key(compare)):
            batch = events[(u,v)]
            counts["steps"] += len(batch)
            for i,a,b in batch:
                change(i,a)
            visit(u,v,False)
            if u!=v and any(a!=b for _,a,b in batch):
                for i,a,b in batch:
                    change(i,b)
                visit(u,v,True)
    examples = {}
    for key,((a,b),x,expected) in for_test.items():
        examples[key] = evaluate(packets,limits,x,(a+b*x)/SCALE,expected)
    for k in ["B","C","S","BC","BS","CS","BCS","original_B_CS"]:
        counts[k] += 0
    check(sum(flags.values())==counts["evaluated"],"total")
    return dict(pivots=len(pivots),patterns=flags,counts=counts,witnesses=examples)


def run(path):
    packets = {p:load_rows(path,p) for p in PHASES}
    limits = {p:requirements(rows) for p,rows in packets.items()}
    files = [f"set_value_surface_{p}.json" for p in PHASES]
    source = Path(__file__)
    fixed = {n:digest(source.with_name(n)) for n in files+["set_value_path.json","set_value_surface.py"]}
    matrix = {}
    for p,f in zip(PHASES,files,strict=True):
        x = read(f)
        check(x["source"]==fixed["set_value_surface.py"] and x["receipt"]==fixed["set_value_path.json"],"prior")
        m = x["surface"]["maxima"]["eligible"]
        cross = evaluate(packets,limits,Fraction(m["hit_weight"]),Fraction(m["empty_bonus"]))
        check(cross["results"][p]["decision"]==m["decision"],"self cross")
        matrix[p] = cross
    return dict(source=digest(source),inputs=fixed,transfer=matrix,combined=sweep(packets,limits))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
