"""Repeat-aware ordering comparison over all four source holdouts in two domains."""
import json
from pathlib import Path
import sys
import numpy as np

from order_repeat import NAMES,GROUPS,check,evaluate,source,subsets
import order_backprop as bp


def reduce_rows(rows):
    return list(map(sum,zip(*rows,strict=True)))


def aggregate(folds):
    def tag(z,name):
        return z["model"][name]
    summary = {}
    for domain in ("airline","retail","both"):
        use = [x for name,x in folds.items() if domain=="both" or name.split("/")[0]==domain]
        models = {}
        for method in use[0]["model"]:
            models[method] = {group:reduce_rows(tag(q,method)[group] for q in use) for group in GROUPS}
        growth = []
        for fold in use:
            parts = fold["parts"]
            for a,u in parts.items():
                for b,v in parts.items():
                    if set(a)<set(b) and len(a)+1==len(b):
                        growth.append(v[1]-u[1])
        summary[domain] = dict(models=models,edges=[sum(x>0 for x in growth),sum(x==0 for x in growth),
                                                    sum(x<0 for x in growth),min(growth),max(growth)])
    return summary


def report(folder):
    folds = {}
    clocks = {}
    for domain in ("airline","retail"):
        train,tests,d = source(folder,domain)
        for h,tag in enumerate(NAMES):
            name = domain+"/"+tag
            banks = [x for i,x in enumerate(train) if i!=h]
            bank = [s for x in banks for s in x]
            test = tests[h]
            measure,c = evaluate(banks,test)
            parts = subsets(train,h,test)
            check(next(v for k,v in parts.items() if len(k)==3)[:5]==measure["conditional"]["all"])
            for seed in bp.SEEDS:
                metric,clock = bp.train(bank,test,d,seed)
                for k in metric:
                    label = f"bp_{seed}_{k}"
                    measure[label] = metric[k]
                    c[label] = clock[k]
            folds[name] = dict(training=[len(bank),sum(map(len,bank))],model=measure,parts=parts)
            clocks[name] = c
    totals = {method:reduce_rows(c[method] for c in clocks.values())
              for method in next(iter(clocks.values()))}
    return (dict(folds=folds,summary=aggregate(folds),live=False),
            dict(cpu_ns=clocks,total=totals,numpy=np.__version__,python=sys.version.split()[0]))


def wire(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"))+"\n"


if __name__=="__main__":
    metrics,clock = report(Path(sys.argv[1]))
    print(wire(metrics),end="")
    print(wire(clock),end="",file=sys.stderr)
