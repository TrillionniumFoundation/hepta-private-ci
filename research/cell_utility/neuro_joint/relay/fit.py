"""Fit A with topology search, reset all weights, refit B with fixed orders."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from prefix import root
from .corpus import load
from .graph import (BASE, components, enumerate_partitions, labels, overlap,
                    proposal, relabel, ring, sizes)
from .model import Adam, BYTES, SLOTS, bce, check, forward, gradient, initialize


BATCH = 512
EPOCHS = 10
SEEDS = (2412810,2412811,2412812)
HERE = Path(__file__).parent


def signature():
    return {k:sha256((HERE/k).read_bytes()).hexdigest()
            for k in ("PLAN.md","corpus.py","model.py","graph.py","fit.py")}


def stamp(arrays):
    return root({k:[list(v.shape),v.dtype.str,sha256(v.tobytes()).hexdigest()]
                 for k,v in sorted(arrays.items())})


def fit(data,indices,seed,graph,search=None,parallel=False):
    stage = 1 if search else 2
    shuffle = np.random.default_rng([seed,stage,2])
    swap = np.random.default_rng([seed,stage,3])
    walk = np.random.default_rng([seed,stage,3])
    model = initialize(seed,stage,graph is None)
    initial = stamp(model)
    optim = Adam(model)
    trace,losses = [],[]
    control = graph
    proposals,accepted,extra = 0,0,0
    order = sha256()
    for epoch in range(1,EPOCHS+1):
        plan = shuffle.permutation(indices)
        order.update(plan.astype("<i8").tobytes())
        total = 0.
        for j,start in enumerate(range(0,len(plan),BATCH),1):
            take = plan[start:start+BATCH]
            x,y = data.x[take],data.y[take]
            score,tape = forward(model,x,graph,parallel)
            loss = bce(score,y)
            if search and 2<=epoch<=8 and j%8==0:
                proposed = proposal(graph,search,swap)
                control = proposal(control,search,walk)
                new,trial = forward(model,x,proposed)
                alt = bce(new,y)
                proposals += 1
                extra += len(y)
                if alt<loss:
                    graph,score,tape,loss = proposed,new,trial,alt
                    accepted += 1
                trace.append((sizes(graph),sizes(control)))
            total += len(take)*loss
            optim.update(model,gradient(model,tape,score,y))
        losses.append(total/len(plan))
    check(all(np.isfinite(x).all() for x in model.values()),"nonfinite weights")
    trained = EPOCHS*len(indices)
    diag = dict(initial=initial,weights=stamp(model),order=order.hexdigest(),
                epochs=losses,passes=trained,optimization_steps=optim.step,
                forward_bytes=BYTES*(trained+extra) if graph is not None else 0,
                backward_bytes=BYTES*trained if graph is not None else 0)
    if search:
        diag.update(proposals=proposals,accepted=accepted,extra_passes=extra,
                    last_graph=labels(graph),last_unconditional=labels(control),
                    partitions=[k[0] for k in trace],
                    unconditional=[k[1] for k in trace])
    return model,graph,diag


def ridge(data,indices):
    gram = np.eye(321)*4
    rhs = np.zeros(321)
    for j in range(0,len(indices),2048):
        take = indices[j:j+2048]
        x = np.column_stack((data.x[take],np.ones(len(take))))
        gram += x.T @ x
        rhs += x.T @ data.y[take]
    w = np.linalg.solve(gram,rhs)
    check(np.max(np.abs(gram @ w-rhs))<1e-6,"linear fit")
    return w


def variants(g,q,seed):
    return dict(transfer=(g,False),numeric=(ring(BASE),False),random=(relabel(g,seed,1),False),
                parallel=(g,True),mlp=(None,False),free=(q,False),
                free_random=(relabel(q,seed,2),False))


def topology(rows):
    result = {}
    for kind in ("ring","free"):
        graphs = [np.array(row[kind]["last_graph"]) for row in rows.values()]
        result[kind] = dict(edge_overlap=[overlap(a,b) for a,b in combinations(graphs,2)],
            same_partition=[components(a)==components(b) for a,b in combinations(graphs,2)],
            final_sizes=[sizes(g) for g in graphs],
            observed=dict(Counter(x for row in rows.values() for x in row[kind]["partitions"])),
            walk=dict(Counter(x for row in rows.values() for x in row[kind]["unconditional"])))
    return result


def train(repo,private_folder):
    times = {}
    def clock(k,fn,*args):
        t = perf_counter()
        response = fn(*args)
        times[k] = perf_counter()-t
        print(k,round(times[k],2),file=sys.stderr,flush=True)
        return response
    data = clock("read",load,repo,"train")
    a,b = data.rows(0),data.rows(1)
    check(not np.intersect1d(a,b).size and len(a)+len(b)==len(data.y),"assignment")
    histories = data.histories
    archive = {"histories":histories,"ridge":clock("ridge",ridge,data,b)}
    rows = {}
    for seed in SEEDS:
        start = ring(np.random.default_rng([seed,0]).permutation(8))
        _,g,cyc = clock(f"{seed}_A_ring",fit,data,a,seed,start,"ring")
        _,q,free = clock(f"{seed}_A_free",fit,data,a,seed,start,"free")
        check(cyc["initial"]==free["initial"] and cyc["order"]==free["order"],"search mismatch")
        tasks = {}
        for k,(links,parallel) in variants(g,q,seed).items():
            prefix = f"{seed}_{k}"
            model,_,log = clock(f"{seed}_B_{k}",fit,data,b,seed,links,None,parallel)
            param_count = sum(x.size for x in model.values())
            check(param_count==SLOTS,"budget")
            log["graph"] = None if links is None else labels(links)
            tasks[k] = log
            archive.update({prefix+"_"+key:v for key,v in model.items()})
        check(len({v["initial"] for k,v in tasks.items() if k!="mlp"})==1 and
              len({v["order"] for v in tasks.values()})==1 and
              tasks["transfer"]["initial"]!=cyc["initial"],"reset or randomization")
        rows[str(seed)] = dict(start=labels(start),ring=cyc,free=free,refit=tasks)
    private_folder = Path(private_folder)
    private_folder.mkdir(exist_ok=True,parents=True)
    np.savez(private_folder/"scratch.npz",**archive)
    times["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (private_folder/"fit_times.json").write_text(json.dumps(times,sort_keys=True,indent=1))
    return dict(inputs=data.meta,trained=rows,slots=SLOTS,topology=topology(rows),
                uniform=enumerate_partitions(),archive=stamp(archive),files=signature())


if __name__=="__main__":
    print(json.dumps(train(sys.argv[1],sys.argv[2]),sort_keys=True,indent=1,allow_nan=False))
