"""One request at a time, vectorised over equally long examples."""
from time import perf_counter_ns

import numpy as np

from chapter_replication import check
from chapter_score import vector_id
from prefix_kernel import validate

METHODS = ("five","uniform","counts","include","raw")


def counts(rows):
    for row in rows:
        state = [0]*256
        state[row[0]] += 1
        for j,c in enumerate(row[1:],1):
            yield (state[c]+.5)/(j+128)
            state[c] += 1


def posterior(p,lens):
    # Length is only used to pack unpadded batches. The weight at time j
    # is computed from observations at indices strictly below j.
    offsets = validate(p,lens)
    m = p.shape[1]
    output = np.empty(len(p))
    loss = -np.log(p)
    for n in np.unique(lens):
        positions = offsets[lens==n,None]+np.arange(int(n))[None,:]
        block = loss[positions]
        prev = np.zeros_like(block)
        prev[:,1:] = block[:,:-1].cumsum(axis=1)
        rel = np.exp(prev.min(axis=2,keepdims=True)-prev)
        output[positions] = (rel*p[positions]).sum(axis=2)/rel.sum(axis=2)
    check(np.all((output>0)&(output<=1.+2.e-15)),"prediction")
    total = np.add.reduceat(loss,offsets,axis=0)
    actual = np.add.reduceat(-np.log(output),offsets)
    best = total.min(axis=1)
    expected = best+np.log(m)-np.log(np.exp(best[:,None]-total).sum(axis=1))
    err = np.abs(expected-actual).max()
    regret = actual-best
    check(err<2.e-7 and regret.max()<=np.log(m)+2.e-7,"marginal")
    return actual,output,np.array([regret.mean(),regret.max(),err])


def route(p,lens,docs,w):
    check(w.shape==(5,7) and np.all(w>=0) and np.all(np.abs(w.sum(axis=1)-1)<1.e-12),
          "readouts")
    start = perf_counter_ns()
    five = p@w.T
    kt = np.fromiter(counts(docs),dtype=np.float64)
    check(len(kt)==len(p) and [len(x)-1 for x in docs]==lens.tolist(),"documents")
    candidates = (five,np.column_stack((five,np.full(len(p),1/256))),
                  np.column_stack((five,kt)),
                  np.column_stack((five,p.mean(axis=1),(p[:,3]+p[:,2])*.5)),p)
    now = perf_counter_ns()
    ns = [now-start]
    summary,prob,rows = [],[],[]
    for x in candidates:
        t = perf_counter_ns()
        cost,y,regret = posterior(np.ascontiguousarray(x),lens)
        ns.append(perf_counter_ns()-t)
        summary.append([cost.sum()/len(p),*regret.tolist()])
        prob.append(y)
        rows.append(cost)
    return summary,ns,vector_id(np.column_stack(prob)),np.column_stack(rows)
