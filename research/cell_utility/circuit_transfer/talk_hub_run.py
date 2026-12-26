"""Cost and accuracy of one-pass conditional block solves on fixed task files."""
from pathlib import Path
import sys
from time import process_time_ns as tick

import numpy as np

from talk_circuit_run import inputs
from talk_compact import assess
from talk_data import need
from talk_fit import wire
from talk_hub import Blocks,upload
from talk_topology import SEEDS,WIDTHS,layout,manifest
from talk_words import answer,joint,residual,system


def plans(widths=WIDTHS):
    for h in widths:
        yield h,"high","ordered",41
        yield h,"high","graph",41
        for seed in SEEDS:
            yield h,"high","shuffle",seed
        if h:
            yield h,"low","ordered",41
            for seed in SEEDS:
                yield h,"random","ordered",seed


def name(plan):
    h,selector,kind,seed = plan
    return f"{h}_{selector}_{kind}_{seed}"


def gate(row,baseline,byte_budget):
    return bool(row["exact"]*100>=baseline["exact"]*99 and row["cover"]*100>=baseline["cover"]*99
                and row["wire"]*2<=byte_budget)


def fit(workers,active,plan,penalty):
    start = tick()
    groups,price = layout([x[:,:-8] for x,_ in workers],*plan)
    mapped = tick()
    parts = [upload(x,y,active,groups) for x,y in workers]
    uploaded = tick()
    model = Blocks(groups,len(active))
    nbytes = 0
    for pair,full in parts:
        model.receive(pair)
        nbytes += sum(map(len,pair))
    received = tick()
    w = model.solve(penalty)
    done = tick()
    times = [mapped-start,uploaded-mapped,received-uploaded,done-received]
    info = dict(**manifest(groups),overhead=price,upload=nbytes,wire=nbytes+sum(price.values()))
    return w,model,info,times,sum(full for _,full in parts)


def evaluate(train,y,source,z,truth,widths=WIDTHS,penalty=64):
    workers = [(train[source==i],y[source==i]) for i in np.unique(source)]
    start = tick()
    g,b,active = system(train,y)
    w = joint(g,b,penalty)
    reference = tick()-start
    actions = answer(z,w,active)
    exact = assess(actions,truth)
    rows,clock = {},{}
    full = None
    for plan in plans(widths):
        key = name(plan)
        u,model,info,t,ref = fit(workers,active,plan,penalty)
        if full is None:
            full = ref
        need(full==ref)
        model.check(g,b)
        out = answer(z,u,active)
        diff = [int((r!=v).sum()) for r,v in zip(out,actions)]
        row = dict(**info,**assess(out,truth),different=diff,residual=residual(g,b,penalty,u))
        row["passes"] = gate(row,exact,full)
        rows[key] = row
        clock[key] = t
    return (dict(rows=rows,exact=exact,full=full,training=len(y),evaluate=len(truth),
                 classes=len(active),sources=len(workers)),
            dict(complete_local=reference,phases=["layout","upload","receive","solve"],runs=clock))


if __name__=="__main__":
    r,t = evaluate(*inputs(*sys.argv[1:3]))
    Path(sys.argv[3]).write_text(wire(t))
    print(wire(r),end="")
