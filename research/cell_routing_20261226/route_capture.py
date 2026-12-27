"""Score both frozen branches for counterfactual evaluation after committing lexical decisions."""
from hashlib import sha256
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np

from open_admit import bp
from open_decoder import Engine,body,require
from open_source import Checkpoint
from open_tasks import normalized
from route_panel import locked,pairs,read,stamp
from route_policy import METHODS,choose,support,vocab
from transfer_fit import evaluate,labels,observe,rational
from transfer_inputs import data,dictionary,digest


def lexical(rows,y):
    x = dictionary(rows)
    keep = [j for j in range(245) if j%4 in (0,2)]
    return rational(np.column_stack([x[:,keep],np.ones(len(x),np.int64)]),y)


def average(bank,gpu,text):
    ids = bank.encode(text)
    return gpu.prefill(bank.embeds(ids)).mean(axis=0,dtype=np.float64),len(ids)


def run(folder,library,prior,out):
    a,b = pairs()
    lock = locked()
    require(read("route_inputs.json")==stamp(),"registry")
    source = data()
    known = read("route_choices.json")
    y = labels(source[:64])
    prev,_ = observe(prior,"q",source)
    embeddings = normalized(prev[:,2])
    require(lexical(source,y)==known[METHODS[0]] and
            evaluate(bp,embeddings,y)[0]==known[METHODS[1]],"repeat calibration")
    queries = a+b
    terms = vocab()
    start = clock()
    h = [support(text,terms) for k,text,g in queries]
    flags = [choose(v,lock["thresholds"]["priced"]) for v in h]
    gate = clock()-start
    require(digest(h)==stamp()["lookup"],"decisions before hidden features")
    start = clock()
    local = lexical(source[:64]+queries,y)
    numerical = clock()-start
    bank = Checkpoint(folder,"q")
    values,ns,counts = [],[],[]
    with Engine(library,bank.shape,bank) as gpu:
        for i in (0,45,78,525):
            x,_ = average(bank,gpu,source[i][1])
            require(np.array_equal(x,prev[i,2]),"old activations")
        for _,text,_ in queries:
            tick = clock()
            x,n = average(bank,gpu,text)
            ns.append(clock()-tick)
            values.append(x)
            counts.append(n)
        for i in (7,128,319,495,710,1000):
            require(np.array_equal(values[i],average(bank,gpu,queries[i][1])[0]),"repeat")
    matrix = np.vstack((embeddings[:64],normalized(values)))
    remote,elapsed = evaluate(bp,matrix,y)
    actions = {METHODS[0]:local,METHODS[1]:remote}
    require(len(remote)==len(local)==1024,"actions")
    result = dict(registry=stamp(),calibration=lock["source"],outputs=digest(actions),selected=digest(flags),
                  hidden=sha256(np.array(values,dtype="<f8").tobytes()).hexdigest(),
                  calls=sum(flags),tokens=sum(counts),chosen_tokens=sum(x*z for x,z in zip(counts,flags,strict=True)),
                  ns=dict(gate=gate,lexical=numerical,remote_fit=elapsed,features=sum(ns),
                          selected=sum(v*t for v,t in zip(flags,ns,strict=True))))
    out.mkdir(mode=0o700)
    (out/"actions.json").write_bytes(body(actions)+b"\n")
    (out/"profile.json").write_bytes(body(result)+b"\n")
    print(body(result).decode())


if __name__=="__main__":
    run(sys.argv[1],sys.argv[2],sys.argv[3],Path(sys.argv[4]))
