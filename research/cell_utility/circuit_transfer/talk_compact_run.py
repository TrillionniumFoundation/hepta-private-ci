"""Rotated CPU clocks and independent source withdrawal checks."""
from pathlib import Path
from statistics import median
import sys

import numpy as np

from talk_compact import MASK, MODES, classifier, equivalent, linear, removals
from talk_design import TIMES, assemble, code, need
from talk_fit import SEEDS, wire


def test(train,test,k):
    x,z = train.z,test.z
    y,truth = code(train.y),code(test.y)
    active = np.unique(y)
    checks = equivalent(x,z,y,truth,active)
    ops = [("dense",None),("small",None)]+[(m,s) for s in SEEDS for m in MODES]
    records,clocks = {},{}
    for repeat in range(3):
        split = repeat*4
        for mode,seed in ops[split:]+ops[:split]:
            key = mode if seed is None else mode+str(seed)
            if seed is None:
                labels = MASK if mode=="dense" else active
                r,t = linear(x,z,y,truth,labels)
            else:
                r,t = classifier(x,z,y,truth,active,mode,seed)
            if key in records:
                need(records[key]==r)
            records[key] = r
            clocks.setdefault(key,[]).append(t)
    bp = [records["matched"+str(i)]["8"] for i in SEEDS]
    deficits = [records["small"][name]-median(row[name] for row in bp) for name in ("exact","cover")]
    return dict(classes=len(active),checks=checks,metrics=records,deletion=removals(train,test,k),
                margin=deficits,eligible=min(deficits)>=0),dict(trials=clocks,median={
                    name:{col:median(v[col] for v in rows) for col in rows[0]}
                    for name,rows in clocks.items()})


def run(folder):
    a,b,_ = assemble(folder)
    report,clocks = {},{}
    for k in TIMES:
        report[str(k)],clocks[str(k)] = test(a[k],b[k],k)
    return report,clocks


if __name__=="__main__":
    s,t=run(sys.argv[1])
    Path(sys.argv[2]).write_text(wire(t))
    print(wire(s),end="")
