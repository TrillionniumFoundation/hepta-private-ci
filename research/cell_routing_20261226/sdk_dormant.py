"""Post-hoc diagnostics over the same finite permutation panel, including all dormant input bits."""
from hashlib import sha256
from itertools import permutations
import sys

import numpy as np

from sdk_student import (SEEDS,SERVICES,body,demos,direct,forward,initialize,need,points,
                         setup,tasks,train)


def probes(prefix,rename,silent):
    rows = list(tasks("compose",rename))
    data = [(tuple(v for v in cues if v!="status"),goal) for cues,goal in rows]
    x,y = points(prefix,data)
    tests = [x.copy() for _ in range(1+len(silent))]
    for i,j in enumerate(silent):
        tests[i+1][:,j] = 1
    return np.vstack(tests),np.vstack([y]*len(tests))


def estimate(prefix):
    cases = {}
    widths = []
    for rename in permutations(SERVICES):
        x,y = points(prefix,demos([0,1],rename))
        silent = np.flatnonzero((x==0).all(axis=0)).tolist()
        labels = ["none",*[prefix.CUES[i] for i in silent]]
        need("status" in labels and len(silent)==17,"silent bits")
        a,b = probes(prefix,rename,silent)
        fit = direct(x,y)
        need(np.max(np.abs(fit[silent]))<1e-12,"ridge")
        widths.append([int(np.linalg.matrix_rank(x)),int(np.count_nonzero(x.any(axis=0)))])
        variants = {"ridge":([fit],.5)}
        for h in (False,True):
            for seed in SEEDS:
                name = ("relu" if h else "logistic")+str(seed)
                net = train(x,y,h,seed)
                init = initialize(x.shape[1],4,h,seed)
                need(np.array_equal(net[0][silent],init[0][silent]),"dormant inputs")
                variants[name] = net,0.
        for name,(net,cutoff) in variants.items():
            z = [w.copy() for w in net]
            z[0][silent] = 0
            baseline = forward(net,x)[0]
            need(np.array_equal(baseline,forward(z,x)[0]),"identical training")
            original = forward(net,a)[0]
            zeroed = forward(z,a)[0]
            need(np.allclose(original[:5],zeroed[:5],atol=1e-13,rtol=0.),"base")
            need(np.allclose(zeroed,np.tile(zeroed[:5],(len(labels),1)),atol=1e-13,rtol=0.),"silent")
            def scores(logits):
                return ((logits>=cutoff)==b).all(axis=1).reshape(-1,5).sum(axis=1).tolist()
            table = scores(original)
            after = scores(zeroed)
            need(after==[table[0]]*len(labels),"invariance")
            record = [table,int(np.count_nonzero((original>=cutoff)!=(zeroed>=cutoff))),
                      int(np.count_nonzero((baseline>=cutoff)!=y))]
            cases.setdefault(name,[]).append(record)
    out = {}
    for key,records in cases.items():
        overall = np.sum([x[0] for x in records],axis=0)
        out[key] = dict(complete=overall.tolist(),changed=sum(v[1] for v in records),
                        train_errors=sum(v[2] for v in records),digest=sha256(body(records)).hexdigest())
    need(len({tuple(v) for v in widths})==1,"common rank")
    return dict(labels=labels,rank=widths[0],tasks_per_column=120,records=out)


if __name__=="__main__":
    print(body(estimate(setup(sys.argv[1])[1])).decode())
