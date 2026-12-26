"""Fix candidate combinations before measuring any of their exact terminal products."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np
from threadpoolctl import threadpool_info

from certify_math import Q,H,columns,combine,exact,integers,relative,remap
from dialogue_data import load
from dialogue_eval import rates
from dialogue_fit import digest,inputs
from prefix import HERE,require
from quadratic import N,P,RIDGE
from quant_wire import launch
from vector_review import budget,checked,design,reference
from vector_solver import prepare

PINS = ("9f6920658afcde3091aff8990ca12e29db533687c5ef5083b841f2444d6b8e1e",
        "ce1f94117bf8c73c5bf63777b373657cc5852fdcdf4aaa9bb410907f2cfab79d")
CODE = ("CERTIFY_PLAN.md","certify_math.py","certify_run.py","quant_peer.cc","quant_wire.py",
        "vector_review.py","vector_solver.py","vector_wire.py","quadratic.py","quadratic_counts.cc",
        "quadratic_eval.py","dialogue_data.py","dialogue_fit.py","dialogue_eval.py",
        "dialogue_inputs.json","compact.py","prefix.py")
PREFIX = (8,12,16,20,24,29)


def trajectories(op,pre,center,baseline):
    w = np.zeros(P)
    r = op.counts[1].copy()
    p = pre(r)
    rho = r@p
    directions,products,saved = [],[],{}
    for step in range(1,max(PREFIX)+1):
        q,aq = op.product(p,16,center)
        directions.append(q)
        products.append(aq)
        top,bot = q@r,q@aq
        require(min(top,bot,rho)>0,"step")
        alpha = top/bot
        w = w+alpha*q
        r = r-alpha*aq
        z = pre(r)
        new = r@z
        p = z+(new/rho)*q
        rho = new
        if step in PREFIX:
            saved[step] = w.copy()
    require(digest([w])[0]==baseline["digest"],"different stream")
    return np.column_stack(directions),np.column_stack(products),saved


def candidates(op,prior,times):
    start = clock()
    pre = prepare(op.counts[0],"gaussian")
    s = columns(op)
    transform = remap(s)
    times["setup"] = clock()-start
    items = []
    for center in (False,True):
        name = "center" if center else "raw"
        start = clock()
        p,ap,saved = trajectories(op,pre,center,prior["methods"][f"16_{name}_0"])
        times[name] = clock()-start
        start = clock()
        for k in PREFIX:
            for mode,operator in (("recurrence",None),("euclidean",None),("source",transform)):
                w = saved[k] if mode=="recurrence" else combine(p[:,:k],ap[:,:k],op.counts[1],operator)
                wi = np.rint(w*Q)
                maximum = sum(map(abs,integers(wi)))*(int(op.counts[0,N])+RIDGE)
                require(maximum<2**53,"exact input bound")
                cost = op.initial+k*op.charge(16)+op.charge(64)
                items.append(dict(step=k,return_type=name,mode=mode,wi=wi,bytes=cost))
        times[name+"_combine"] = clock()-start
    return items,s


def certify(op,items,s):
    for item in items:
        wi = item["wi"]
        q,aq = op.product(wi,64)
        require(np.array_equal(wi,q),"direction")
        obj,u,v,limit,coef = exact(wi,op.counts[1],aq,s)
        item.update(integer_limit=limit,identity=sha256(wi.astype("<i8").tobytes()).hexdigest(),
                    obj=str(obj),isotropic=relative(obj,u),projected=relative(obj,v),
                    witness_digest=sha256(json.dumps(coef).encode()).hexdigest(),product=aq)


def review(tr,dv,stats,items):
    a,b,opt,t = reference(tr,stats)
    z = design(dv.x)
    yhat = z@opt>=t/100
    base = float((b[N]-b@opt)/2)
    for row in items:
        wi = row.pop("wi")
        require(np.array_equal(a@wi,row.pop("product")),"final integer multiplication")
        w = wi/Q
        gap = float((w-opt)@(a@(w-opt))*.5)
        pred = z@w>=t/100
        u,v = [F(row[k]["absolute"]) for k in ("isotropic","projected")]
        require(0<=v<=u and gap<=float(v)+1e-8 and abs(base+gap-float(F(row["obj"])))<1e-7,
                "bound vs offline reference")
        row.update(relative_gap=gap/base,different=int((pred!=yhat).sum()),dev=rates(dv.y,pred))
    return dict(objective=base,threshold=t,dev=rates(dv.y,yhat))


def main(folder):
    require(all(q["num_threads"]==1 for q in threadpool_info()),"thread budget")
    docs = [checked(f"quant{i}.json",h) for i,h in enumerate(PINS,1)]
    for doc in docs:
        doc.pop("ns")
    require(docs[0]==docs[1],"repeats")
    spec = inputs()
    tr,dv = [load(folder,k,spec[k]) for k in ("train","dev")]
    times = {}
    out = dict(code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in CODE},ns=times,
               limit=budget(),pins=PINS,scales=[Q,H])
    with launch(tr,out,times) as op:
        stats = op.counts.copy()
        items,s = candidates(op,docs[0],times)
        require(len(items)==36 and all(r["bytes"]<=out["limit"] for r in items),"coverage")
        out["fixed_before_query"] = digest([r["wi"] for r in items])
        start = clock()
        certify(op,items,s)
        times["check"] = clock()-start
        require(op.step==94 and op.bytes==op.initial+58*op.charge(16)+36*op.charge(64),"traffic")
        out.update(total_bytes=op.bytes,total_rounds=op.step)
    out["reference"] = review(tr,dv,stats,items)
    out["methods"] = items
    print(json.dumps(out,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main(Path(sys.argv[1]))
