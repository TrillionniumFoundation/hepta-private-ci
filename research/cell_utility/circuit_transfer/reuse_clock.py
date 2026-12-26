"""Single-thread selected training times. Prepared input matrices exclude history encoding."""
from itertools import product
import json
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import sys

import reuse as r
from reuse import check,lf,TOPICS,METHODS


def timed(k,a,b,base,spec):
    start = process_time_ns(),perf_counter_ns()
    use = k in ("copy","hidden","skip","frozen","warm")
    old = r.transfer(a,b,base) if use else None
    result = r.fit(b,k,spec["chosen"],old)
    duration = [process_time_ns()-start[0],perf_counter_ns()-start[1]]
    check(lf.stamp(result)==spec["weights"],"wrong model")
    return duration


def run(path):
    tape = r.load_public(path)
    first,second = r.locks()
    cases = []
    for t,i in product(TOPICS,(0,1)):
        key = r.key(t,i)
        a,base = r.parent(tape,t,i,first)
        tables = {str(n):r.source(tape,t,1-i,n) for n in r.SIZES}
        cases.append((key,a,base,tables))
    for k in METHODS:
        key,a,base,tables = cases[0]
        timed(k,a,tables["8"],base,second[key+"/8"]["paths"][k])
    turns = []
    for rep,shift in enumerate((0,4,2,6,1,5)):
        order = list(METHODS[shift:]+METHODS[:shift])
        records = {}
        for key,a,base,tables in cases[rep:]+cases[:rep]:
            parent = timed("fresh",None,a,None,first[key])
            rows = {}
            sizes = list(tables)
            p = rep%len(sizes)
            for n in sizes[p:]+sizes[:p]:
                paths = second[key+"/"+n]["paths"]
                rows[n] = {k:timed(k,a,tables[n],base,paths[k]) for k in order}
            records[key] = dict(parent=parent,children=rows)
        turns.append(dict(turn=rep,order=order,groups=records))
    return dict(data=turns,production=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),separators=(",",":"),sort_keys=True))
