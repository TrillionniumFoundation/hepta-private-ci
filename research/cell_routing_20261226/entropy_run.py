"""Audit causal, worst-case reserved and retrospective prefixes of two serialized streams."""
from hashlib import sha256
import json
from itertools import accumulate
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np
from threadpoolctl import threadpool_info

from certify_math import Q,columns,combine,integers,remap
from certify_run import PINS,certify,review
from dialogue_data import load
from dialogue_fit import digest,inputs
from entropy_wire import serve
from prefix import HERE,require
from quadratic import N,P,RIDGE
from vector_review import budget,checked
from vector_solver import prepare

CODE = ("ENTROPY_PLAN.md","entropy_codec.py","entropy_wire.py","entropy_run.py",
        "certify_math.py","certify_run.py","quant_peer.cc","quant_wire.py",
        "vector_review.py","vector_solver.py","vector_wire.py","quadratic.py","quadratic_counts.cc",
        "quadratic_eval.py","dialogue_data.py","dialogue_fit.py","dialogue_eval.py",
        "dialogue_inputs.json","compact.py","prefix.py")
LENGTH = 64


def choose(charges,initial,maximum,final,limit):
    require(maximum>=max(charges) and min(charges)>0 and initial+final<=limit,"costs")
    used = list(accumulate(charges,initial=initial))
    possible = max(i for i,v in enumerate(used) if v+final<=limit)
    safe = 0
    while safe<len(charges) and used[safe]+maximum+final<=limit:
        safe += 1
    require(safe<=possible,"prefix")
    return dict(online=safe,offline=possible,limit=limit)


def trace(op,pre,center,ref):
    r = op.counts[1].copy()
    w = np.zeros(P)
    p = pre(r)
    rho = r@p
    pseq,aseq,stored = [],[],{}
    for step in range(1,LENGTH+1):
        q,aq = op.product(p,16,center)
        pseq.append(q)
        aseq.append(aq)
        top,bot = q@r,q@aq
        require(min(top,bot,rho)>0,"step")
        alpha = top/bot
        w = w+alpha*q
        r = r-alpha*aq
        z = pre(r)
        new = r@z
        p = z+(new/rho)*q
        rho = new
        stored[step] = w.copy()
        if step==29:
            require(digest([w])[0]==ref["digest"],"29-step regression")
    return np.column_stack(pseq),np.column_stack(aseq),stored,op.usage[-LENGTH:]


def build_rows(op,prior,out,times):
    s = columns(op)
    pre = prepare(op.counts[0],"gaussian")
    transform = remap(s)
    rows = []
    for name in ("raw","center"):
        t = clock()
        p,ap,ws,charges = trace(op,pre,name=="center",prior["methods"][f"16_{name}_0"])
        times[name] = clock()-t
        length = out["limit"]
        targets = [choose(charges,op.base,op.maximum(16),op.maximum(64),limit)
                   for limit in (length//2,3*length//4,length)]
        out["streams"][name] = dict(charges=charges,targets=targets)
        for k in sorted({item[regime] for item in targets for regime in ("online","offline")}):
            require(0<k<=LENGTH,"prefix length")
            for mode in ("recurrence","euclidean","source"):
                w = ws[k] if mode=="recurrence" else combine(p[:,:k],ap[:,:k],op.counts[1],
                                                            transform if mode=="source" else None)
                wi = np.rint(w*Q)
                upper = (int(op.counts[0,N])+RIDGE)*sum(map(abs,integers(wi)))
                require(upper<2**53,"exact terminal")
                rows.append(dict(return_type=name,step=k,mode=mode,wi=wi,
                                 prefix=op.base+sum(charges[:k])))
    return s,rows


def main(folder):
    require(all(q["num_threads"]==1 for q in threadpool_info()),"threads")
    prior = checked("quant1.json",PINS[0])
    spec = inputs()
    tr,dv = [load(folder,k,spec[k]) for k in ("train","dev")]
    times = {}
    result = dict(ns=times,code={p:sha256((HERE/p).read_bytes()).hexdigest() for p in CODE},
                  limit=budget(),streams={})
    with serve(tr,result,times) as op:
        stats = op.counts.copy()
        s,items = build_rows(op,prior,result,times)
        result["fixed_before_query"] = digest([row["wi"] for row in items])
        t = clock()
        for row in items:
            certify(op,[row],s)
            row["last"] = op.usage[-1]
            row["bytes"] = row["prefix"]+row["last"]
            for v in result["streams"][row["return_type"]]["targets"]:
                if row["step"] in (v["online"],v["offline"]):
                    require(row["bytes"]<=row["prefix"]+op.maximum(64)<=v["limit"],"budget")
        times["check"] = clock()-t
        require(op.total()==op.base+sum(op.usage) and op.step==2*LENGTH+len(items),"physical cost")
    result["reference"] = review(tr,dv,stats,items)
    result["methods"] = items
    print(json.dumps(result,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main(Path(sys.argv[1]))
