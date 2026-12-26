"""Single-threaded interleaved timing after selection, independent of score inputs."""
import gc
import json
from statistics import median
import sys
from time import perf_counter_ns
from projection_select import HERE, Network, Tokens, PROTECT, p, studies, inputs, train_rows, tr
from shared_select import sc, recover


def measure(m,t,key,study,name,enc,locks):
    a,_,spec,_ = inputs(study,name,enc)
    z = p.language(m,t,PROTECT)
    rows = train_rows(study,name)
    settings = {k:(v[key][k]["selected"],p.digest(recover(v[key],spec,enc,a,z,k)))
                for k,v in locks.items()}
    elapsed = {k:[] for k in (*locks,"shared")}
    for j in range(-1,5):
        methods = list(locks)
        if j%2:
            methods.reverse()
        for method in methods:
            i,expected = settings[method]
            start = perf_counter_ns()
            d,_ = sc.fit(a,enc,z,method,i)
            dt = perf_counter_ns()-start
            tr.require(p.digest(d)==expected,"timed matrix")
            if j>=0:
                elapsed[method].append(dt)
        if j in (0,2,4):
            start = perf_counter_ns()
            cold = p.ActionEncoder(m,t,study.domain,study.actions)
            data = cold.batch(rows)
            bank = p.language(m,t,PROTECT)
            dt = perf_counter_ns()-start
            tr.require(p.digest(data.x)==p.digest(a.x) and p.digest(z.x)==p.digest(bank.x),
                       "shared forward")
            elapsed["shared"].append(dt)
    q = {k:median(v) for k,v in elapsed.items()}
    return dict(ns=elapsed,median_ns=q,cached=q["all_bp"]/q["joint"],
                inclusive=(q["shared"]+q["all_bp"])/(q["shared"]+q["joint"]))


def main(root,raw):
    locks = {k:json.loads((HERE/("shared_"+k+"_lock.json")).read_bytes())
             for k in ("joint","all_bp")}
    m,t = Network(root), Tokens(root)
    gc.disable()
    out = {args[0]:measure(m,t,*args,locks) for args in studies(raw,m,t)}
    print(json.dumps(out,sort_keys=True,indent=2,allow_nan=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
