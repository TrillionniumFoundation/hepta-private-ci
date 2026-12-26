"""Replay remote fits, distribution, task predictions and integer audits."""
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from prefix import DOMAINS
from ..direct_shards.scoring import compare,metrics
from ..direct_shards.wire import quantize
from ..model import check
from ..teacher_stack.select import task_ids
from ..teacher_transfer.streams import TEACHERS,donors,inventory,matched,target_rows
from .client import Cluster
from .lock import HERE,PRIOR,freeze
from .protocol import BITS,MODES,Q


def data(archive,prior):
    panels = {}
    for domain in DOMAINS:
        train,roster,audit = inventory(archive,domain,True)
        test,test_roster,_ = inventory(archive,domain,False)
        check(dict(roster=roster,audit=audit)==prior["inventory"][domain] and test_roster==roster,"roster")
        for target in TEACHERS:
            left,right = donors(target)
            name = domain+"_"+target
            rows,details = matched(train[left],train[right])
            check(details==prior["panels"][name]["training"],"allocation")
            ids = task_ids(train[left],train[right],details)
            x,y = rows["pair"]
            test_x,test_y,groups,_,_ = target_rows(test[target],set())
            panels[name+"_pair"] = ((x,y,ids),(test_x,test_y,groups))
    return panels


def run(cluster,mode,training,target,beta,expected,baseline):
    fitted,setup,train_ns = cluster.fit(*training,mode)
    check(np.array_equal(fitted,beta),"coefficient drift")
    check(setup["remote"]==expected[mode] and
          setup["distribution"]==(0 if mode=="raw" else 7*(160+40)),"upload bytes")
    x,y,ids = target
    calls,costs,rows = [],Counter(),[]
    for task in np.unique(ids):
        p,amount,elapsed = cluster.predict(x[ids==task])
        calls.append(elapsed)
        costs.update(amount)
        rows.append(p)
    check(np.all(np.diff(ids)>=0) and costs==baseline["central" if mode=="raw" else "distributed"],
          "request accounting")
    integer,diagnostic,audit_ns = cluster.flush(len(y))
    reference = quantize(np.c_[np.ones(len(x)),x],BITS)@quantize(beta,BITS)
    predictions = np.concatenate(rows)
    check(np.array_equal(integer,reference) and
          np.array_equal(predictions,np.clip(reference/(Q*Q),0.,1.)),"integer mismatch")
    result = dict(steps=len(y),tasks=len(calls),train=setup,inference=dict(costs),
                  integer_audit=diagnostic,scores=metrics(predictions,y,ids))
    clock = dict(train=train_ns,calls=calls,service=sum(calls),audit=audit_ns,
                 combined=train_ns+sum(calls)+audit_ns)
    return result,predictions,clock


def report(times):
    summary = {}
    for mode in MODES:
        panels = times[mode]
        latencies = np.array([d for row in panels for d in row["calls"]])
        summary[mode] = dict(requests=len(latencies),quantiles=np.quantile(latencies,[.5,.95,.99]).tolist(),
                             totals={k:sum(v[k] for v in panels) for k in ("train","service","audit","combined")},
                             medians={k:float(np.median([v[k] for v in panels]))
                                      for k in ("train","service","audit","combined")})
    return summary


def score(archive,relay,reduction,compact,teacher,stack,direct,clock_path):
    source,prior,fitted,models = freeze(relay,reduction,compact,teacher,stack,direct)
    check(source==json.loads((HERE/"frozen.json").read_text()),"lock")
    stored = json.loads((PRIOR/"results.json").read_text())
    start = perf_counter_ns()
    panels = data(archive,prior)
    load = perf_counter_ns()-start
    results,clock = {},{k:[] for k in MODES}
    with Cluster() as group:
        for j,(name,(train,target)) in enumerate(panels.items()):
            expected = fitted["panels"][name]["bytes"]
            baseline = stored["panels"][name]["quantized"]["24"]
            point,prob = {},{}
            for step in range(3):
                for i in range(3):
                    mode = MODES[(step+i+j)%3]
                    state = "average" if mode=="model" else "merged"
                    beta = models[name+"_"+state]
                    row,p,tick = run(group,mode,train,target,beta,expected,baseline)
                    if step:
                        check(point[mode]==row and np.array_equal(prob[mode],p),"replication")
                    else:
                        point[mode],prob[mode] = row,p
                    clock[mode].append(tick)
            check(np.array_equal(prob["raw"],prob["sparse"]) and
                  point["raw"]["scores"]==baseline["scores"],"raw comparison")
            results[name] = dict(arms=point,difference=compare(prob["model"],prob["sparse"]))
    total = perf_counter_ns()-start
    log = dict(total=total,corpus=load,cluster=group.clock,times=clock,summary=report(clock))
    Path(clock_path).write_text(json.dumps(log,sort_keys=True,indent=1))
    return dict(stamp=source["previous"],panels=results,handshakes=group.cost,repeats=3,
                trials=group.version,requests=sum(v["requests"] for v in log["summary"].values()))


if __name__=="__main__":
    print(json.dumps(score(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
