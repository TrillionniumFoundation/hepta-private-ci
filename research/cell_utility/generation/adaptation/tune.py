"""Fresh optimizer for a private copy of the base. Single-thread diagnostic code."""
from time import process_time_ns as clock
import numpy as np
from ..neural.network import BATCH,history,run,score,prepare
from ..data import require


def clone(w):
    return [p.copy() for p in w]


def objective(w,counts):
    ids,n = counts
    return float(n@score(w,history(ids),ids&511)/n.sum())


def tune(start,counts,seed,endpoints=(1,4,12)):
    """Same initialization for each domain. No moments carried over from base or peer."""
    t0 = clock()
    w = clone(start)
    x,y,n,records,mass = prepare(counts)
    first,second = [[np.zeros_like(p) for p in w] for _ in range(2)]
    expected = n.sum()/len(mass)
    rng = np.random.default_rng(seed)
    nstep = 0
    states = {}
    stats = {}
    spent = clock()-t0
    setup = spent
    for ep in range(1,max(endpoints)+1):
        t = clock()
        order = rng.permutation(len(records))
        for j in range(0,len(records),BATCH):
            i = order[j:j+BATCH]
            idx = records[i]
            weights = mass[i].astype(np.float32)/np.float32(len(i)*expected)
            _,grads = run(w,x[idx],y[idx],weights)
            nstep += 1
            for p,g,m,v in zip(w,grads,first,second,strict=True):
                m *= .9
                m += .1*g
                v *= .999
                v += .001*g*g
                p -= .001*(m/(1-.9**nstep))/(np.sqrt(v/(1-.999**nstep))+1e-8)
        spent += clock()-t
        if ep in endpoints:
            require(all(np.isfinite(p).all() and p.dtype==np.float32 for p in w),"parameter")
            states[ep] = clone(w)
            stats[ep] = dict(steps=nstep,setup=setup,optimizer=spent-setup,total=spent)
    return states,stats
