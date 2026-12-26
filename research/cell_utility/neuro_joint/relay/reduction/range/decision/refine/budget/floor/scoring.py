"""Use identical stress panels, budgets and models. Measure floor and latency costs."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from .......corpus import load
from .......fit import SEEDS
from .......model import check,sigmoid
from ......fit import extract
from ......tree import parts,readout
from .....codecs import bounds,contract
from ..protocol import reserve
from ..scoring import BATCH,RATES,added,audit_width,scenarios
from .lock import HERE,bind
from .protocol import guarantee,quote,run


def panels(v):
    return (v["real"],v["stress"]["repeated"],v["stress"]["ties"],
            v["stress"]["early"],v["stress"]["late"])


def measure(values,power,p,ref,labels,idx,rate,spread):
    logs = []
    def audit(v,d,model,cap):
        status,row = run(v,d,model,cap,spread)
        base = reserve(v.shape[1],cap)[0]
        check(row["floor"]==guarantee(base,cap,row["first"]),"wrong floor")
        check(row["debit"]==quote(base,row["waves"],row["refined"],row["exact"]),"billing")
        logs.append(row)
        return status,row
    result = scenarios(values,power,p,ref,labels,idx,rate,audit)
    offset = 0
    for panel in panels(result):
        start = offset
        offset += panel["batches"]
        rows = logs[start:offset]
        check(panel["debit"]==sum(t["debit"] for t in rows) and
              panel["steps"]==(len(ref) if start==0 else len(rows)*BATCH),
              "batch accounting")
        panel.update(floor=sum(t["floor"] for t in rows),
                     secured=sum(t["secured"] for t in rows),
                     violations=sum(int(t["secured"]<t["floor"]) for t in rows),
                     waves=[sum(t["waves"]==w for t in rows) for w in range(3)])
        check(panel["secured"]==panel["first"]-panel["abstain"],"coverage")
    check(offset==len(logs),"panel order")
    return result


def gates(trials):
    tests = {}
    for s,group in trials.items():
        v = group["spread"]["40"]["real"]
        rows = [x for policy in group.values() for trial in policy.values() for x in panels(trial)]
        tests[s] = dict(coverage=v["coverage"]>=.99,
                        exact=all(x["disagreements"]==0 for x in rows),
                        hard=all(x["peak_per_row"]<=x["rate"] for x in rows),
                        floor=all(x["violations"]==0 and x["secured"]>=x["floor"] for x in rows))
    return dict(checks=tests,passed=all(all(c.values()) for c in tests.values()))


def evaluate(repo,relay,folder,work):
    observed,saved = bind(relay,folder)
    check(observed==json.loads((HERE/"frozen.json").read_text()),"binding")
    old = json.loads((HERE.parent/"results.json").read_text())
    now = perf_counter()
    data = load(repo,"test")
    check(data.meta==old["corpus"] and not np.intersect1d(data.histories,saved["histories"]).size,
          "history drift")
    contract(data.x)
    rows,clock = {},dict(read=perf_counter()-now)
    for seed in SEEDS:
        s = str(seed)
        p = {k:x.astype(float) for k,x in extract(saved,seed,"mlp").items()}
        values = parts(data.x.astype(float),p)[1]
        _,power = bounds(p["w"])
        ref = sigmoid(readout(added(values),p)[0])
        widths,remaining = audit_width(values,power,p,ref)
        prior = old["seeds"][s]
        check(widths==prior["widths"],"drift")
        rows[s],clock[s] = {},{}
        for name,spread in (("spread",True),("chronological",False)):
            start = perf_counter()
            reports = {}
            for q in RATES:
                trial = measure(values,power,p,ref,data.y,remaining[0],q,spread)
                for new,prev in zip(panels(trial),panels(prior["rates"][str(q)]),strict=True):
                    check(all(new[k]==prev[k] for k in ("steps","rate","batches","first")),
                          "changed first stage")
                reports[str(q)] = trial
            rows[s][name] = reports
            clock[s][name] = perf_counter()-start
    clock["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    Path(work).write_text(json.dumps(clock,indent=1,sort_keys=True))
    return dict(corpus=data.meta,seeds=rows,gates=gates(rows))


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
