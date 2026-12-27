"""Compute all fixed masks and compare the exact action lists to the prior release."""
from pathlib import Path
from time import perf_counter_ns as now
import json
import sys
import numpy as np

import sparse_score as ss
import language_route as prior

m,p,c,f = prior.m,prior.p,prior.c,prior.f
check = ss.check


def dataset(base,supp,extra,fourth):
    x,y,old,pr,tests,teachers = prior.live.setup(base,supp,extra)
    first = p.r.t.inputs(base,supp)["massive_panel"]
    q4,info = f.read_panel(first,extra,fourth)
    tests["f"] = (q4,np.repeat([j for _,j in info["selection"]],10),np.tile(np.arange(10),f.N))
    q = np.vstack([old,*[a for a,_,_ in tests.values()]])
    truth = np.concatenate([b for _,b,_ in tests.values()])
    check(len(q)==9112 and len(truth)==8640)
    return x,y,old,pr,teachers,q,truth,c.cache(old)


def model_at(data,state):
    x,y,old,pr,teachers,q,truth,cache = data
    keys = sorted(set().union(*(teachers[b] for b in (1,2,4) if b&state)))
    if not keys:
        return 2*pr,np.zeros((4096,60))
    base,(w,) = c.build(x[keys],y[keys],pr,cache,"dense","solve")
    return base,w


def run(*paths):
    data = dataset(*paths)
    q,truth = data[5:7]
    out = {}
    exact,old = {},{}
    z = ss.encode_inputs(q)
    expected = json.loads((m.HOME/"language_route.json").read_bytes())["digest"]
    n = len(truth)
    baseline = n*4*(ss.REQUEST.size+ss.REPLY.size)
    for state in range(8):
        start = now()
        pr,real = model_at(data,state)
        parent,w = ss.weights(pr,real)
        floating = m.top(p.infer(q,pr,real))
        ref = ss.scores(z,parent,w)
        oracle = ref.argmax(axis=1)
        exact[str(state)] = oracle[472:].tolist()
        old[str(state)] = floating[472:].tolist()
        pid = ss.version(parent,w,state,1,4)
        rows = {}
        for level in ss.LEVELS:
            rows[str(level)] = ss.evaluate(z,ref,parent,w,pid,state,level)
        out[str(state)] = dict(values=rows,identity=pid.hex(),old_diff=int(sum(oracle[:472]!=floating[:472])),
            new_diff=int(sum(oracle[472:]!=floating[472:])),lang=ss.label_report(oracle[472:],truth),
            ties=int(sum((ref==ref.max(axis=1,keepdims=True)).sum(axis=1)>1)),
            table=parent.size*4+w.size*4,
            endpoint_all=4*ss.META.size+parent.size*4+w.size*4)
        print("complete",state,rows["8"]["edges"],int((now()-start)/1e6),file=sys.stderr,flush=True)
    check(m.digest(old)==expected)
    return dict(states=out,actions=m.digest(exact),prior=m.digest(old),test=n,anchors=472,units=4,
                application_bytes=dict(request=ss.REQUEST.size,reply=ss.REPLY.size,full=baseline),
                no_approximate_answers=True,physical_execution=False,production=False,
                saves=all(out[str(k)]["values"]["8"]["levels_ok"] for k in range(1,8)) and
                out["7"]["values"]["8"]["with_index"]<baseline)


if __name__=="__main__":
    print(m.encode(run(*map(Path,sys.argv[1:]))).decode())
