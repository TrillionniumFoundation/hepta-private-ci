"""Train a scalar controller on A, reset the remaining parameters and refit B."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ..corpus import load
from ..fit import BATCH, EPOCHS, signature, stamp
from ..model import (Adam, BYTES, bce, check, forward as basic_forward,
                     gradient as basic_gradient)
from .model import (VOTE_BYTES, features, forward, gate_values, gradient,
                    votes, weights)


HERE = Path(__file__).parent
SEEDS = (2412830,2412831,2412832)
GRAPH = ("dynamic","forward","reverse","random","parallel")
ARMS = (*GRAPH,"mlp","large","plain")


def signatures():
    r = signature()
    r["dynamic"] = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in ("PLAN.md","model.py","fit.py")}
    return r


def bytes_per_example(arm):
    if arm=="mlp":
        return 2*VOTE_BYTES
    if arm=="large":
        return 0
    return BYTES+(0 if arm=="plain" else 2*VOTE_BYTES)


def one(seed,data,rows,arm,gate,rate=None):
    discovery = arm=="sample"
    stage = 1 if discovery else 2
    shuffle = np.random.default_rng([seed,stage,2])
    stream = np.random.default_rng([seed,stage,11])
    p = weights(seed,stage,arm)
    original = stamp(p)
    optim = Adam(p)
    if discovery:
        learn_gate = Adam(gate)
    order = sha256()
    averages,frequencies = [],[]
    baseline = float(np.log(2.))
    for _ in range(EPOCHS):
        plan = shuffle.permutation(rows)
        total,count = 0.,0
        order.update(plan.astype("<i8").tobytes())
        for offset in range(0,len(plan),BATCH):
            take = plan[offset:offset+BATCH]
            x,y = data.x[take],data.y[take]
            if arm=="large":
                score,tape = basic_forward(p,x)
                d = basic_gradient(p,tape,score,y)
            else:
                u = stream.random(len(y)) if arm in ("sample","random") else None
                score,tape = forward(p,gate,x,arm,u=u,rate=rate)
                d,dv = gradient(p,tape,score,y,baseline if discovery else None)
                if discovery:
                    learn_gate.update(gate,dv)
                if arm!="mlp":
                    count += int(tape[-1].sum())
            optim.update(p,d)
            loss = bce(score,y)
            total += len(y)*loss
            baseline = .95*baseline+.05*loss
        averages.append(total/len(plan))
        if arm in GRAPH or discovery:
            frequencies.append(count/len(plan))
    check(all(np.isfinite(v).all() for v in [*p.values(),*gate.values()]),"training overflow")
    steps = EPOCHS*len(rows)
    record = dict(initial=original,weights=stamp(p),order=order.hexdigest(),epochs=averages,
                  reverse=frequencies,trainable=sum(v.size for v in p.values())+321*discovery,
                  processed=steps,forward_payload=bytes_per_example(arm)*steps)
    return p,record


def learned_rate(data,rows,gate):
    count = 0
    for j in range(0,len(rows),BATCH):
        block = data.x[rows[j:j+BATCH]]
        p = gate_values(features(block),gate,True)[0]
        count += int((p>=.5).sum())
    return count/len(rows)


def train(repo,folder):
    t = perf_counter()
    data = load(repo,"train")
    times = dict(read=perf_counter()-t)
    a,b = data.rows(0),data.rows(1)
    archive = dict(histories=data.histories)
    fitted = {}
    for seed in SEEDS:
        start = perf_counter()
        gate = votes(seed)
        _,a_log = one(seed,data,a,"sample",gate)
        rate = learned_rate(data,a,gate)
        times[f"{seed}_discovery"] = perf_counter()-start
        print(seed,"A reverse frequency",rate,file=sys.stderr,flush=True)
        locked = stamp(gate)
        archive.update({f"{seed}_gate_{k}":v for k,v in gate.items()})
        models = {}
        for arm in ARMS:
            tag = f"{seed}_{arm}"
            start = perf_counter()
            if arm=="plain":
                from ..fit import fit
                from ..graph import ring,BASE
                p,_,log = fit(data,b,seed,ring(BASE))
                log.update(trainable=sum(v.size for v in p.values()),
                           forward_payload=log["forward_bytes"])
            else:
                p,log = one(seed,data,b,arm,gate,rate)
            check(stamp(gate)==locked,"controller updated during B")
            models[arm] = log
            archive.update({tag+"_"+k:v for k,v in p.items()})
            times[tag] = perf_counter()-start
            print(tag,round(times[tag],2),file=sys.stderr,flush=True)
        check(len({v["order"] for v in models.values()})==1 and
              len({models[k]["initial"] for k in GRAPH})==1 and
              a_log["initial"]!=models["dynamic"]["initial"],"pairing")
        check(len({models[k]["forward_payload"] for k in GRAPH})==1,"resource mismatch")
        fitted[str(seed)] = dict(controller=locked,frequency=rate,discovery=a_log,
            frequency_scan_payload=len(a)*2*VOTE_BYTES,refits=models)
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"models.npz",**archive)
    times["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (folder/"train.json").write_text(json.dumps(times,sort_keys=True,indent=1))
    return dict(fits=fitted,training=data.meta,stamp=stamp(archive),program=signatures())


if __name__=="__main__":
    print(json.dumps(train(sys.argv[1],sys.argv[2]),sort_keys=True,indent=1,allow_nan=False))
