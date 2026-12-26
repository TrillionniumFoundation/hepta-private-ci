"""Transfer a locked task-count window across four new and four skewed task orderings."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from ..native_edit import engine as en
from ..cadence import stream
from . import order, withdraw

HERE = Path(__file__).parent
FILES = ("PLAN.md", "study.py", "order.py", "worker.py", "withdraw.py", "../cadence/extend.cpp",
         "../cadence/stream.py", "../cadence/results.json", "../native_edit/engine.cpp",
         "../native_edit/engine.py", "../amplitude/signals.py", "../adaptive/adaptive.rs")


def run(archive, folder, binaries):
    start = en.mark()
    groups, home = order.corpus(archive)
    listings = order.orders(groups, home)
    panels = {key:order.Panel(folder,key,groups) for key in ("o4","gpt")}
    binary = binaries/"adaptive"
    runs, failures = {}, {}
    with stream.backend() as (dll,build):
        for name, roster in listings.items():
            print("Sequence",name,file=sys.stderr,flush=True)
            x,y,counts,edges,config = order.inputs(binary,groups,roster,roster[:15])
            models, meta, timing = order.fit(dll,x,y,counts)
            features = {tag:panel.features(binary,edges) for tag,panel in panels.items()}
            report = order.summarize(models,meta,timing,panels,features)
            runs[name] = dict(report, edges=sum(v is not None for v in edges), config=config,
                              rows=[sum(counts[:end]) for end in order.SIZES])
            if name in ("hash0","retail_first"):
                print("Interrupted withdrawals",name,file=sys.stderr,flush=True)
                failures[name] = withdraw.scenario(dll,binary,groups,roster,x,y,counts,edges,panels,features)
            del x,y,features,models
    ordinary = sum(r["passes"] for k,r in runs.items() if k.startswith("hash"))
    extreme = sum(r["passes"] for k,r in runs.items() if not k.startswith("hash"))
    tally = {str(n):{field:sum(data["points"][i][field] for data in runs.values())
                    for field in ("both","edit_faster","quality","joint")} for i,n in enumerate(order.SIZES)}
    return dict(orderings=runs, withdrawals=failures, tally=tally, ordinary=ordinary, stress=extreme,
                passes=ordinary==4 and extreme>=3, build=build, elapsed=en.duration(start),
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                rust=sha256(binary.read_bytes()).hexdigest(),
                sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,allow_nan=False,default=lambda x:x.item()))
