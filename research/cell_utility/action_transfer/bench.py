"""Paired timing and exact action checks on the already exposed panel."""
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import os
import numpy as np
from threadpoolctl import threadpool_info
from .events import active,identity,prepare
from .model import direct,adam,predict,SEEDS,clock
from .archive import need,split
from .score import rollout
from .fit import save
from .factored import fit


def bench(root):
    need(all(t["num_threads"]==1 for t in threadpool_info()),"single thread")
    (data,labels,_),train_ns = clock(lambda:prepare(split("train")))
    k = len(labels)
    keys = list(range(8))
    (x,y,group,ids),layout_ns = clock(active,data,keys,k)
    (test,_,_),test_ns = clock(lambda:prepare(split("test"),labels))
    old = json.loads((root/"train/lock.json").read_bytes())
    dev = json.loads((root/"test.json").read_bytes())["groups"]["all"]["models"]
    rows = {}
    timing = dict(train_with_load=train_ns,test_with_load=test_ns,layout=layout_ns,fit={})
    for seed in SEEDS:
        names = ["original","block","sparse","central","plain","skip"]
        logs = {n:[] for n in names}
        results = {}
        checks = {}
        for t in range(4):
            shift = (SEEDS.index(seed)+2*t)%len(names)
            order = names[shift:]+names[:shift]
            for name in order:
                a,b = perf_counter_ns(),process_time_ns()
                if name=="original":
                    m,up = direct(x,y,group,keys,seed,"joint")
                    comm = dict(up=up,down=m[0].nbytes*len(keys))
                elif name in ("plain","skip"):
                    m = adam(x,y,seed,name=="skip")[8][0]
                    comm = None
                else:
                    m,comm = fit(x,y,group,keys,seed,name)
                cpu,wall = process_time_ns()-b,perf_counter_ns()-a
                logs[name].append([order.index(name),wall,cpu])
                if not t:
                    results[name] = (m,comm)
                else:
                    need(identity(*m)==identity(*results[name][0]),"unstable weights")
        ref = results["original"][0]
        tag = "joint8_"+str(seed)
        y0 = predict(x,ref)
        for name,(m,comm) in results.items():
            digest = identity(*m)
            if name in ("plain","skip","original"):
                key = tag if name=="original" else name+"8_"+str(seed)
                need(digest==old["trained"][key]["digest"],"locked model")
            if comm is not None:
                err = max(float(abs(u-v).max()) for u,v in zip(ref,m,strict=True))
                diff = int((predict(x,m)!=y0).sum())
                free,given = rollout(test,m,ids,k)
                changes = [identity(p)!=dev[tag][s]["prediction"]
                           for p,s in ((free,"free"),(given,"given"))]
                checks[name] = dict(digest=digest,error=err,train_different=diff,
                                    test_changed=changes,bytes=comm,
                                    passes=err<=1e-8 and not diff and not any(changes))
        rows[seed] = checks
        timing["fit"][seed] = logs
        print(seed,{n:v["passes"] for n,v in checks.items()},flush=True)
    save(root,"factored.json",rows)
    save(root,"factored_time.json",timing)


if __name__=="__main__":
    bench(Path(os.environ["ARUN"]))
