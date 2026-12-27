"""Score only frozen paired contexts. Diagnostic threshold ceilings are separate."""
from functools import partial
from time import perf_counter_ns
import sys
from pathlib import Path
from hashlib import sha256
import os
import json
from threadpoolctl import threadpool_info
import numpy as np
from .previous import MODES,add_context
from .archive import need
from .fit import save
from .lexical import layout
from .lexical_run import read
from .stack import history,packets
from .pair import core
from .nested import source,roll
from .frontier import trace,region


def run(root,pin):
    raw = (root/"previous_lock.json").read_bytes()
    need(sha256(raw).hexdigest()==pin,"freeze")
    need(all(t["num_threads"]==1 for t in threadpool_info()),"threads")
    locked = json.loads(raw)
    old = json.loads((root/"stack.json").read_bytes())
    need(locked["train"]==old["train"] and locked["primary"]==MODES[0],"train")
    labels = json.loads((root/"train"/"classes.local").read_bytes())
    k = len(labels)
    a,_ = read(root,"train",labels,old["train"])
    z = layout(a,k,False)
    h = history(a["sizes"],a["y"],k)
    msg,_ = packets(z,h,k,range(8))
    b,_ = read(root,"test",labels,old["test"])
    panel = layout(b,k,False)
    track = history(b["sizes"],b["y"],k)
    scores = dict(freeze=pin,test=old["test"],primary=MODES[0],modes={})
    times = {}
    for variant in MODES:
        project = partial(add_context,variant=variant)
        w,r,f = core(z,h,a,k,msg,project)
        ref = locked["modes"][variant]
        need(f==ref["final"],"frozen model")
        start = perf_counter_ns()
        d = project(source(panel,track,b,-1,w))
        cost = [perf_counter_ns()-start]
        price = float.fromhex(ref["price"])
        start = perf_counter_ns()
        plans = dict(selected=roll(d,w,r,price),base=roll(d,w,r,0.))
        cost.append(perf_counter_ns()-start)
        start = perf_counter_ns()
        x,c,summary = trace(d,w,r)
        cost.append(perf_counter_ns()-start)
        times[variant] = cost
        choices = region(c)
        rows = scores["modes"][variant] = dict(prices=plans,all_intervals=summary,choices=choices,extremes={})
        for key,i in choices.items():
            if i is None or key=="passes":
                continue
            limit = float(x[i] if i else np.nextafter(x[1],-np.inf))
            proof = roll(d,w,r,limit)
            need([proof["free"][a] for a in ("complete","hits","false_call","correct")]==c[i].tolist(),"proof")
            rows["extremes"][key] = c[i].tolist()
        for name,row in plans.items():
            y = row["free"]
            u = [y[p] for p in ("complete","hits","false_call","correct")]
            need(c[np.searchsorted(x,row["threshold"],side="right")-1].tolist()==u,"sweep")
            row["gate"] = [u[0]>199,u[1]>=1389,u[2]<=426]
            print(variant,name,u,row["gate"],flush=True)
        print(variant,rows["extremes"],choices,flush=True)
    save(root,"previous_eval.json",scores)
    save(root,"previous_eval_ns.json",times)


if __name__=="__main__":
    run(Path(os.environ["ARUN"]),sys.argv[1])
