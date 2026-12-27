"""Validate retained alternating wall times and recompute paired summaries."""
from collections import defaultdict
import csv
from statistics import median
from charge.edit_run import ROOT,REPS,TASKS

METHODS=["cold","cached","dense","dyadic","minimal","factor_only","minimal_inverse_only"]
for block in (False,True):
    group=defaultdict(lambda:defaultdict(dict))
    file=ROOT/("edit_time_block.csv" if block else "edit_time.csv")
    with file.open() as f:
        for row in csv.DictReader(f):
            key=int(row["round"])
            x=group[row["task"]][row["method"]]
            assert key not in x
            x[key]=float(row["ns"])/1e3
            assert 0<x[key]<1.e7
    assert list(group)==list(TASKS)
    print(file.name)
    for name,methods in group.items():
        assert set(methods)==set(METHODS+(["repeated"] if block else []))
        assert all(set(v)==set(range(REPS)) for v in methods.values())
        print(name, "microseconds", {m:round(median(v.values()),2) for m,v in methods.items()})
        for key in (["dense","repeated"] if block else ["dense"]):
            for method in ("dyadic","minimal"):
                pairs=[methods[key][i]/methods[method][i] for i in range(REPS)]
                print(key,method,round(median(pairs),3),sum(x>1 for x in pairs))
